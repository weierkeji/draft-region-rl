# 01 · Planning rollout and trainer placement across sites

**Site planning** · [R3 compression and overlap](02-r3-zstd-reorder-pipeline.md) · [CP chunking](03-cp-zigzag-chunking.md) · [Storage and broadcast](04-mooncake-placement-broadcast.md)

[Draw.io](prime-rl-r3-figures/prime-rl-methods.drawio) · [PDF](prime-rl-r3-figures/prime-rl-methods.pdf)

Keep tightly coupled training ranks on fast interconnects. Add a remote rollout pool when its extra generation capacity outweighs the time spent returning traces and loading the next policy. The useful unit of work is a complete policy cycle, measured in output tokens per second.

A **site** is a routing and capacity domain. Two jobs in the same building can have different network paths. Deployment selects the sites, GPU groups and request quotas. The runtime takes that deployment as input and chooses paths for encoded blocks. The public experiments compare candidate deployments. The Master does not provision GPUs or choose tensor parallelism (TP).

## Why the two directions need different plans

[![Rollout link rates toward the trainer](prime-rl-r3-figures/svg/01A-sites-motivation.svg)](prime-rl-r3-figures/pages/01A-sites-motivation.drawio)

Each rollout produces distinct samples. Trainer ranks consume different slices of each sample, so moving different blocks through different sites can help. After the optimizer step, every rollout site needs the **same** weight version. Once one site has a block, it can forward that block to another site. Reusing a copy saves trainer egress.

[The 12×TP2 experiment](https://github.com/weierkeji/prime-rl-sii/blob/9863fb15596cd53fd98e8d123bcbd3ada756ae66/dev/setup/qwen36-r3-rdma/12tp2-topology/README.md) used Qwen3.6-35B-A3B, 16 ArXivMath prompts and 8 answers per prompt. A single step produced 128 answers.

| Site | Hardware and role | Answers | Main path to train |
|---|---|---:|---|
| train | 8 H200s for training, CP4 and EP8 | — | Training collectives stay in the training group |
| local | 8 H200s, four TP2 engines | 52 | Mooncake RDMA in the same job |
| fast | 8 H200s, four TP2 engines | 52 | Eight Mooncake TCP engines in a separate job |
| slow | 8 L40S GPUs, four TP2 engines | 24 | HTTP relays across workspaces |

The three H200 hosts were in the same facility. Each direction between slow and train used one CPU relay instance. Each direction between slow and either local or fast used four, for 18 instances in total. PR #3 published the measurements. The full experimental HTTP bridge and its controller were specific to that deployment.

## How to size a deployment and split the work

[![128 answers across three sites](prime-rl-r3-figures/svg/01B-sites-design.svg)](prime-rl-r3-figures/pages/01B-sites-design.drawio)

The following procedure is a planning recommendation. The measured runs used fixed quotas.

1. **Filter candidate layouts.** Check model weights, KV capacity, context length, host staging buffers and the number of TP replicas that fit. Keep each TP group within a fast interconnect domain where possible.
2. **Measure each candidate with representative prompts.** For site i, estimate aggregate throughput vᵢ in output tokens/s, mean answer length lᵢ and fixed startup or queue overhead hᵢ in seconds. Start with quotas proportional to vᵢ/lᵢ.
3. **Estimate a common finish time.** For a proposed deadline t, site i can handle approximately `max(0, floor((t − hᵢ) × vᵢ / lᵢ))` answers. Binary search for the smallest t where the sum reaches the batch size. Remove excess slots and preserve any required prompt grouping. Use measured tail lengths to test the resulting quotas.
4. **Measure the whole cycle.** Record last generation, last publication, trainer data waits, optimization, version transfer and last engine ready. A site that finishes generation early can still delay the job while it loads weights. Adjust its quota or route and measure again.

[The nine-layout H200 study](https://github.com/weierkeji/prime-rl-sii/blob/775f6b79bd9b133a129f5db27dde62a4d8282d33/dev/setup/qwen36-r3-rdma/arxivmath-h200-nine/README.md) kept eight training GPUs fixed. In this study slow used H200s limited to 66 of 132 visible SMs with an 80 GiB memory budget. The L40S experiment above used a different hardware setup.

| Rollout layout | Answers local / fast / slow | GPUs | Cycle tokens/s | Tokens/s per rollout GPU |
|---|---|---:|---:|---:|
| 8×TP2 | 64 / 64 / 0 | 16 | 7,413.1 | 463.3 |
| 12×TP2 | 52 / 52 / 24 | 24 | 7,794.5 | 324.8 |
| 8×TP2 + 2×TP4 | 56 / 56 / 16 | 24 | 7,519.9 | 313.3 |

Adding the constrained site increased aggregate throughput by 5.14% in the TP2 comparison. The 16-GPU layout delivered more tokens per physical rollout GPU. The latter metric counts GPUs equally regardless of SM limits or rental price. Each layout contributed two complete cycle windows. For reproduction, divide total output tokens in steps 2 and 3 by their summed synchronization-to-synchronization durations in the [step records](https://github.com/weierkeji/prime-rl-sii/blob/775f6b79bd9b133a129f5db27dde62a4d8282d33/dev/setup/qwen36-r3-rdma/arxivmath-h200-nine/steps.csv).

## From a site map to a route

Measure both directions of every usable link. The [12 directed measurements](https://github.com/weierkeji/prime-rl-sii/blob/9863fb15596cd53fd98e8d123bcbd3ada756ae66/dev/setup/qwen36-r3-rdma/12tp2-topology/bandwidth.csv) use large transfers for effective bandwidth and 8 KiB request time as a delay proxy. Convert decimal Gbit/s to the router's MiB/s with `Gbit/s × 10⁹ / (8 × 2²⁰)`. Avoid charging the same software delay twice.

[Link.finish](https://github.com/SchumiDing/prime-rl-sii/blob/aa0687d27d4e50ab45baf5e36feca011b4cf2b51/src/prime_rl/transports/r3p2p/routing.py#L28-L32) accounts for when a block arrives, when the edge becomes available, serialization and propagation. For a 256 MiB block, the slow → train link measured 0.992 Gbit/s and 43.102 ms. The two links via local measured 9.990 Gbit/s at 42.109 ms and 320.015 Gbit/s at 0.033 ms.

| Encoded size | Direct prediction | Via local | Time saved |
|---|---:|---:|---:|
| 8 KiB | 43.168 ms | 42.149 ms | 1.019 ms |
| 256 MiB | 2,207.904 ms | 263.816 ms | 1,944.088 ms |

These are outputs of `Router.plan` on the three-edge subgraph with empty queues and sufficient relay space. One extra handshake can erase the small-block advantage. Compression and chunking change the block size passed to this calculation.

## Map the decision to code

| Decision | Configuration and implementation |
|---|---|
| Which transport can a reader use? | [Pool.read_into](https://github.com/SchumiDing/prime-rl-sii/blob/aa0687d27d4e50ab45baf5e36feca011b4cf2b51/src/prime_rl/transports/r3p2p/transport.py#L222-L250) looks up the source in `peer_protocols`, then falls back to `protocol`. Both endpoints must expose the selected transport. |
| Where do routing layers go? | [Writer._put_routes](https://github.com/SchumiDing/prime-rl-sii/blob/aa0687d27d4e50ab45baf5e36feca011b4cf2b51/src/prime_rl/transports/r3p2p/runtime.py#L156-L165) pairs `stages` with a list of `target` sites or reuses a single target. |
| Where do other fields go? | [Writer.put](https://github.com/SchumiDing/prime-rl-sii/blob/aa0687d27d4e50ab45baf5e36feca011b4cf2b51/src/prime_rl/transports/r3p2p/runtime.py#L195-L241) uses `field_targets` for sampler support, encoder states and candidate logits. The final stage target is the default. |
| Who shares capacity and queue estimates? | [Master configuration](https://github.com/SchumiDing/prime-rl-sii/blob/aa0687d27d4e50ab45baf5e36feca011b4cf2b51/dev/setup/qwen36-r3-rdma/master/README.md) sets the graph and site limits in `MC_R3_CONFIG`. Participants join the same controller through `PRL_R3_CONFIG`. |
| How are weights sent back? | [ArtifactPeer](https://github.com/SchumiDing/prime-rl-sii/blob/aa0687d27d4e50ab45baf5e36feca011b4cf2b51/src/prime_rl/transports/r3p2p/artifacts.py#L205-L269) uses `PRL_WEIGHT_CONFIG`. [Part 04](04-mooncake-placement-broadcast.md) distinguishes an online tree from a precomputed schedule. |

## What changed on the measured links

On the [same 32 GPUs](https://github.com/weierkeji/prime-rl-sii/blob/9863fb15596cd53fd98e8d123bcbd3ada756ae66/dev/setup/qwen36-r3-rdma/12tp2-topology/results.csv), direct routing ran first, followed by topology-aware routing. Slow sent 204.92 MiB of R3 to local and 141.36 MiB to fast for staging. In the other direction, local forwarded the new weights to slow.

| Time boundary | Direct | Topology-aware |
|---|---:|---:|
| R3 transfer activity | 7.560 s | 4.792 s |
| Top-p transfer activity | 1.641 s | 1.849 s |
| Union of R3 and top-p transfer intervals | 8.514 s | 6.143 s |
| Delta transfer window | 23.209 s | 15.599 s |
| Weight export to all engines ready | 170.829 s | 162.474 s |

Trace transfer activity fell 27.85%. Export to readiness fell 4.89%. The windows overlap other work and cannot be added. Slow produced only about 2.2 MiB of compressed top-p across 24 answers. Relay and acknowledgment overhead raised its transfer time. This single-step comparison supports checking routes separately for large and small fields.
