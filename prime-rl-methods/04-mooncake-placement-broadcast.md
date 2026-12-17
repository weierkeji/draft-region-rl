# 04 · Topology-aware storage and memory-constrained weight distribution

[Site planning](01-rollout-trainer-site-planning.md) · [R3 compression and overlap](02-r3-zstd-reorder-pipeline.md) · [CP chunking](03-cp-zigzag-chunking.md) · **Storage and broadcast**

[Draw.io](prime-rl-r3-figures/prime-rl-methods.drawio) · [PDF](prime-rl-r3-figures/prime-rl-methods.pdf)

The same host memory can serve several competing purposes. A rollout machine may keep a host KV cache, spill buffers, model weights, version deltas and completed samples waiting for a trainer. A trainer can hold CPU optimizer state, parameter shards, offloaded forward activations, gradients, prefetched batches and checkpoint buffers. Which components are resident depends on the offload configuration. A relay also needs registered memory until its downstream consumer finishes.

The storage problem has three decisions. **Placement** asks which copies fit. **Routing** asks which feasible path delivers a given block earliest. **Broadcast scheduling** asks how several blocks can reach all consumers without conflicting on ports or exceeding each rank's temporary space.

## Method 1 · Split a field before choosing its staging pools

### Why whole-object placement misses nearby capacity

[![One 96 MiB allocation](prime-rl-r3-figures/svg/05A-storage-motivation.svg)](prime-rl-r3-figures/pages/05A-storage-motivation.drawio)

A simple placement policy filters for pools large enough to hold the object, then prefers a nearby one. A 96 MiB field cannot fit in either of two nearby pools with 48 MiB free each. A more distant 96 MiB pool is feasible. If the writer creates two independent 48 MiB blocks, both nearby pools become usable.

The example below exercises [Placement.dispatch and _write](https://github.com/SchumiDing/prime-rl-sii/blob/aa0687d27d4e50ab45baf5e36feca011b4cf2b51/src/prime_rl/transports/r3p2p/placement.py#L23-L70) with an empty queue for each alternative. The source S has 96 MiB available. Each relay path has two equal links with 1 ms delay per hop. A serves 1,000 MiB/s, B serves 800 MiB/s and C serves 250 MiB/s. The direct S → T link offers 100 MiB/s with 8 ms delay.

| Writer input | Selected staging | Charged to S / A / B / C | Predicted final arrival |
|---|---|---|---:|
| One 96 MiB block | S → C → T | 96 / 0 / 0 / 96 MiB | 770 ms |
| Two 48 MiB blocks | S → A → T and S → B → T | 96 / 48 / 48 / 0 MiB | max(98, 122) = 122 ms |

The code selected these paths. Times are calculations under the independent-link model, excluding control overhead and any wait before the trainer pulls the last hop. The example illustrates feasible placement, not a measured 6.3× training speedup. The writer supplies split boundaries. The Master considers existing blocks sequentially and does not search all possible ways to split an object.

### How the job accounts for memory

[![Two 48 MiB allocations](prime-rl-r3-figures/svg/05B-storage-design.svg)](prime-rl-r3-figures/pages/05B-storage-design.drawio)

Start from the host's usable RAM, subtract the peak concurrent non-pool workload and leave safety margin for registration caches, transient copies, allocator fragmentation and control processes. Give each process its own budget. Use a site ceiling when processes on the same host share a physical limit.

```text
pool free = configured capacity − active charges in that pool
site free = optional site limit − active charges across enrolled pools
usable    = min(pool free, site free)    when a site limit is set
```

[The custom Mooncake Master](https://github.com/SchumiDing/prime-rl-sii/blob/aa0687d27d4e50ab45baf5e36feca011b4cf2b51/3rdparty/mooncake/README.md) embeds the controller in the non-HA C++ master. It coordinates registered Transfer Engine pools through a separate authenticated control port. Bulk transfers go directly between peers. The regular Store allocator remains separate. The controller accounts for enrolled payloads, with no sampling of OS free RAM.

| Stage | Action and lifetime |
|---|---|
| Register | [new_pool](https://github.com/SchumiDing/prime-rl-sii/blob/aa0687d27d4e50ab45baf5e36feca011b4cf2b51/src/prime_rl/transports/r3p2p/runtime.py#L33-L52) converts `capacity_mib` to bytes. The Master accepts `site_bytes` in bytes. Rank-level weight budgets use `capacity − occupied`. |
| Plan a write | The writer submits the actual encoded lengths and target sites for one field. The Master charges the source, excludes relays without enough space, and charges every intermediate on the chosen path. The future consumer pays for scratch at read time. |
| Stage and publish | [Publisher.publish](https://github.com/SchumiDing/prime-rl-sii/blob/aa0687d27d4e50ab45baf5e36feca011b4cf2b51/src/prime_rl/transports/r3p2p/transport.py#L354-L410) groups blocks by equal path. Intermediate pools pull from the previous hop. The resulting manifest records original and placed regions. A direct route leaves the bytes at the source. |
| Consume | [Pool.read](https://github.com/SchumiDing/prime-rl-sii/blob/aa0687d27d4e50ab45baf5e36feca011b4cf2b51/src/prime_rl/transports/r3p2p/transport.py#L251-L267) offers eligible originals and final staged copies. The Master reserves receive space and chooses one directly readable replica per range. Successful completion releases scratch. |
| Release | After consumers finish, the delete path releases relay buffers, source registration and write ticket. Idle caches and preallocated slabs can still occupy physical memory. |

**The source retains the entire published field.** Splitting across A and B solves a relay constraint. It cannot admit a 96 MiB field into a 48 MiB source pool. Preallocating the source reserves the full slab physically. Avoid counting the same memory twice when budgeting reserved slabs and their live contents.

[Placement.dispatch](https://github.com/SchumiDing/prime-rl-sii/blob/aa0687d27d4e50ab45baf5e36feca011b4cf2b51/src/prime_rl/transports/r3p2p/placement.py#L112-L146) locks a planning transaction and rolls back its byte charges and virtual queues on a planning error. A later transport failure can leave an ambiguous outstanding remote read. Reusing that memory on a timer would be unsafe. Leases have no automatic expiry. A stale Master epoch is rejected. See [deployment and failure boundaries](https://github.com/SchumiDing/prime-rl-sii/blob/aa0687d27d4e50ab45baf5e36feca011b4cf2b51/dev/setup/qwen36-r3-rdma/master/README.md#limits).

## Method 2 · Choose a point-to-point path with FIFO Dijkstra

### Why latency or distance alone is insufficient

[![Direct and relay link rates](prime-rl-r3-figures/svg/06A-routing-motivation.svg)](prime-rl-r3-figures/pages/06A-routing-motivation.drawio)

A small message may prefer a direct edge. A large tensor can benefit from two wide links even when they add a hop. Queue reservations can reverse the ranking again. A fast path through a full relay cannot stage the next block. The cost therefore depends on block size, routing direction, current reservations and eligibility.

### Earliest arrival for one block

[![Earliest route for 256 MiB](prime-rl-r3-figures/svg/06B-routing-design.svg)](prime-rl-r3-figures/pages/06B-routing-design.drawio)

[Router._tree](https://github.com/SchumiDing/prime-rl-sii/blob/aa0687d27d4e50ab45baf5e36feca011b4cf2b51/src/prime_rl/transports/r3p2p/routing.py#L28-L105) operates on a directed graph. For an edge u → v and an encoded block of b bytes, all times below are seconds.

```text
start    = max(arrival[u], available[u,v])
free     = start + queue_ms/1000 + b/(mib_s × 2²⁰)
ETA[v]   = free + latency_ms/1000
```

1. Exclude intermediates with insufficient capacity. Start the source at the current monotonic time. A write treats the final trainer as a future reader.
2. Pop the earliest arrival from the heap. A later arrival cannot overtake an earlier one on the same FIFO link. Settle each node once and extend paths along eligible outgoing links.
3. Keep the predecessors used by requested destinations. For one target, `Router.plan` returns its path. For several targets, `Router.broadcast` retains a tree and uses a shared prefix once.
4. Update each selected edge's `available` to its serialization finish. Propagation affects arrival at the next node. The virtual queue estimates contention and does not poll the network.

In the 256 MiB example, the local relay takes 263.8 ms and the fast relay takes 333.6 ms. Adding a hypothetical 100 ms queue delay on the local path raises its estimate to 363.8 ms. The next block then goes through the fast relay.

Without a Master, the writer's router shares predictions only within that router. With a Master, participating writers share predictions and capacity accounting. At actual read time [Placement._read](https://github.com/SchumiDing/prime-rl-sii/blob/aa0687d27d4e50ab45baf5e36feca011b4cf2b51/src/prime_rl/transports/r3p2p/placement.py#L71-L91) compares the last staged copy and the original using local or direct edges. It does not start another multi-hop search for each read.

**Online weight mode.** [Placement._broadcast](https://github.com/SchumiDing/prime-rl-sii/blob/aa0687d27d4e50ab45baf5e36feca011b4cf2b51/src/prime_rl/transports/r3p2p/placement.py#L92-L110) restricts the graph to established channels. It can shrink the reusable block to the smallest available participant budget. One tree is chosen for the version. This is an earliest-arrival solution for a single buffer with independent links. Shared transmit ports and overlapping lifetimes across chunks require a different model.

## Method 3 · Solve the broadcast trees and schedule jointly with CP-SAT

### Why a shortest-path tree can miss the best schedule

[![Direct fan-out on one port](prime-rl-r3-figures/svg/07A-broadcast-motivation.svg)](prime-rl-r3-figures/pages/07A-broadcast-motivation.drawio)

Suppose train sends one chunk to local while fast needs another. Two outgoing edges may both look idle in the graph, yet compete for the same transmit port. A relay may need to hold chunk 0 for a downstream reader while accepting chunk 1. A one-buffer relay must finish forwarding before receiving the next chunk. Choosing the fastest tree for each chunk in isolation ignores both constraints.

### The optimization problem

[![Two CP-SAT broadcast trees](prime-rl-r3-figures/svg/07B-broadcast-design.svg)](prime-rl-r3-figures/pages/07B-broadcast-design.drawio)

[weight_broadcast.solve](https://github.com/SchumiDing/prime-rl-sii/blob/aa0687d27d4e50ab45baf5e36feca011b4cf2b51/dev/setup/qwen36-r3-rdma/weight_broadcast.py#L75-L182) uses OR-Tools CP-SAT offline. It chooses a directed tree **for each chunk** and schedules all chunks together. Dijkstra supplies a feasibility check and a lower bound. Its edges are not fixed as the answer.

| Decision or constraint | Model |
|---|---|
| Choose parents | For chunk i, a Boolean selects each candidate edge. Each active non-source node has exactly one incoming edge. Every target must be active. |
| Enforce causality | The source materializes a slice before sending. A relay must receive the entire chunk before forwarding it. Positive durations prevent cycles. |
| Reserve ports | An optional interval occupies the sender's TX and the receiver's RX for queue delay, propagation and serialization, rounded up to microseconds. Each rank has one TX and one RX. Same-direction intervals cannot overlap. |
| Reserve memory | The source holds a chunk from first send to last completion. A receiving rank holds it from receive start until its last dependent send finishes. The cumulative bytes of overlapping lifetimes must fit `capacity − occupied`. |
| Minimize completion | Minimize the latest completion time across all required deliveries. Compare candidate chunk sizes with a shorter final chunk. Inspect solver status, lower bound and optimality gap. |

The [limited-memory solution](https://github.com/SchumiDing/prime-rl-sii/blob/aa0687d27d4e50ab45baf5e36feca011b4cf2b51/dev/setup/qwen36-r3-rdma/weight-results.json) illustrates why the parent choices matter. Chunk 0 goes from train to local, then slow, then fast. For chunk 1, train sends to fast and local, while fast forwards to slow. The same three targets receive both chunks. The first chunk finishes at 109.327 ms, exactly when fast starts forwarding chunk 1 to slow.

[verify](https://github.com/SchumiDing/prime-rl-sii/blob/aa0687d27d4e50ab45baf5e36feca011b4cf2b51/dev/setup/qwen36-r3-rdma/weight_broadcast.py#L34-L72) independently replays dependencies, port occupancy, peak memory and delivery. The example searches 56, 64, 80, 96, 128, 192 and 256 MiB. A zero gap certifies the modeled schedule for a candidate. It does not cover other chunk sizes, retries, software overhead or an unmodeled shared switch.

### Execute a plan and verify the weight version

Choose either `master` for the online tree or an exported `plan` in `PRL_WEIGHT_CONFIG`. [ArtifactPeer](https://github.com/SchumiDing/prime-rl-sii/blob/aa0687d27d4e50ab45baf5e36feca011b4cf2b51/src/prime_rl/transports/r3p2p/artifacts.py#L205-L269) rejects both together. With neither, [schedule](https://github.com/SchumiDing/prime-rl-sii/blob/aa0687d27d4e50ab45baf5e36feca011b4cf2b51/src/prime_rl/transports/r3p2p/artifacts.py#L96-L146) builds a tree per buffer. For a solved plan, the runtime reuses the schedule over payload windows and shortens the final window.

[The executor](https://github.com/SchumiDing/prime-rl-sii/blob/aa0687d27d4e50ab45baf5e36feca011b4cf2b51/src/prime_rl/transports/r3p2p/artifacts.py#L270-L327) advances on real read completions and acknowledgments. Planned times establish event order. A relay keeps a registered block until its last downstream acknowledgment. Each recipient checks the file inventory and digest before commit. The staging budget excludes persistent storage for the inactive model.

### Evidence against direct and fixed-tree P2P

The [433.6 MiB synthetic update](https://github.com/SchumiDing/prime-rl-sii/blob/aa0687d27d4e50ab45baf5e36feca011b4cf2b51/dev/setup/qwen36-r3-rdma/MOONCAKE.md#sparse-weight-broadcast-simulation) has three rollout targets. Direct fan-out sends all copies from train. The fixed binomial tree sends train → local, train → fast and local → slow. Both baselines can optimize chunk size and order within those edges.

| Free MiB, train / local / fast / slow | Direct ms | Fixed tree ms | CP-SAT ms | Chosen MiB | Peak MiB in the same rank order |
|---|---:|---:|---:|---:|---|
| 256 / 256 / 256 / 256 | 3,950.420 | 538.919 | 379.719 | 56 | 168 / 168 / 209.6 / 168 |
| 128 / 96 / 128 / 64 | 4,021.173 | 549.672 | 451.616 | 56 | 112 / 56 / 112 / 56 |
| 64 / 64 / 64 / 64 | 4,021.173 | 549.672 | 498.163 | 64 | 64 / 64 / 64 / 64 |

The middle simulation gives an 8.90× speedup over direct and 1.22× over the fixed tree. In the [four-host Mooncake TCP test](https://github.com/SchumiDing/prime-rl-sii/blob/aa0687d27d4e50ab45baf5e36feca011b4cf2b51/dev/setup/qwen36-r3-rdma/MOONCAKE.md#four-host-cpu-integration), median publication-to-acknowledgment times for three updates were 7.987 s direct, 4.132 s fixed tree, 4.245 s online per-block tree and 4.059 s scheduled trees. The scheduled median was 1.97× faster than direct. The small difference from the fixed tree fell within overlapping observations. Real timing includes file I/O, checksums, software delays and a simulated acknowledgment delay. These costs are outside the simulator's wire-time objective.
