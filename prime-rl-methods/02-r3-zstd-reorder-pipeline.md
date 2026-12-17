# 02 · Compressing R3 by reordering expert IDs and overlapping Zstd decompression with transfer

[Site planning](01-rollout-trainer-site-planning.md) · **R3 compression and overlap** · [CP chunking](03-cp-zigzag-chunking.md) · [Storage and broadcast](04-mooncake-placement-broadcast.md)

[Draw.io](prime-rl-r3-figures/prime-rl-methods.drawio) · [PDF](prime-rl-r3-figures/prime-rl-methods.pdf)

R3 records the experts selected at each mixture-of-experts layer for each token. With Qwen3.6-35B-A3B, `uint8[T, 40, 8]` costs 320 bytes per token. A 524,288-token document carries 160 MiB of routing data. Two independent choices affect the time to consume it. The byte layout determines what Zstd can compress. The read schedule determines how much decoding delays the trainer.

**Version boundary.** [PR #2](https://github.com/SchumiDing/prime-rl-sii/blob/aa0687d27d4e50ab45baf5e36feca011b4cf2b51/src/prime_rl/transports/r3p2p/runtime.py#L125-L165) supports raw and ordinary Zstd frames. [PR #4](https://github.com/weierkeji/prime-rl-sii/blob/666a5ed9346e3e06340a9c6f5174ed94ba0dc4db/src/prime_rl/transports/r3p2p/runtime.py#L127-L180) adds `zstd_layer_sorted`. Upgrade readers and sample restoration processes before publishing the new format.

## Method 1 · Put similar routing rows next to each other

### Why the original layout hides repeated choices

[![Token-major expert IDs](prime-rl-r3-figures/svg/02A-codec-motivation.svg)](prime-rl-r3-figures/pages/02A-codec-motivation.drawio)

Two neighboring tokens may choose the same experts in different orders, for example `[7,2,5]` and `[2,5,7]`. A byte matcher sees two sequences. In the original layout, successive rows for one layer are 320 bytes apart. Sorting within a row makes identical choices byte-identical. Storing neighboring tokens for the same layer consecutively puts those patterns within easy reach of the compressor.

### How a frame is encoded and restored

[![Sorted IDs in layer-major order](prime-rl-r3-figures/svg/02B-codec-design.svg)](prime-rl-r3-figures/pages/02B-codec-design.drawio)

1. [Layout.chunks and pack_layer_sorted](https://github.com/weierkeji/prime-rl-sii/blob/666a5ed9346e3e06340a9c6f5174ed94ba0dc4db/src/prime_rl/transports/r3p2p/layout.py#L96-L149) select the pipeline stage's layers, then cut along the token axis. Each chunk is independently decodable.
2. [The sorting kernel](https://github.com/weierkeji/prime-rl-sii/blob/666a5ed9346e3e06340a9c6f5174ed94ba0dc4db/src/prime_rl/transports/r3p2p/layout.py#L9-L43) sorts only the top-k IDs for each token and layer. It uses a fixed compare-exchange network for k=8 and NumPy sorting for other widths. It leaves the source untouched and writes contiguous `[stage layers, frame tokens, k]` rows.
3. [FrameCompressor](https://github.com/weierkeji/prime-rl-sii/blob/666a5ed9346e3e06340a9c6f5174ed94ba0dc4db/src/prime_rl/transports/r3p2p/runtime.py#L58-L107) groups adjacent frames into bounded tasks. Each thread reuses a native Zstd context at level 1 with checksums enabled. `FLUSH_FRAME` ends each frame. The writer concatenates the results in logical order and sends the encoded lengths to placement.
4. [Reader.packed](https://github.com/weierkeji/prime-rl-sii/blob/666a5ed9346e3e06340a9c6f5174ed94ba0dc4db/src/prime_rl/transports/r3p2p/runtime.py#L502-L584) deduplicates frame keys within one rank's read, fetches each required frame, checks decompressed length and checksum, then calls `unpack_layer_frame` to restore token-major offsets. It slices and assembles the rank's rows in consumer order.

**The transpose is reversible. The original expert slot order is lost.** The row `[7,2,5]` comes back as `[2,5,7]` with all IDs and multiplicities preserved. [The MoE layer](https://github.com/weierkeji/prime-rl-sii/blob/666a5ed9346e3e06340a9c6f5174ed94ba0dc4db/src/prime_rl/trainer/models/layers/moe.py#L200-L225) gathers current scores by expert ID. If another tensor holds slot-specific weights, a downstream operation truncates by slot, or the run requires bitwise reproducibility, keep ordinary Zstd or raw bytes. A different reduction order can affect floating-point results.

Merge the following fields into the PR #4 publisher configuration referenced by `PRL_R3_CONFIG`. Keep site, target and capacity settings from the deployment. CP4 with four chunks per CP yields 16 frames per stage.

```json
{
  "compression": "zstd_layer_sorted",
  "support_compression": "zstd",
  "zstd_workers": 16,
  "cp": 4,
  "chunks_per_cp": 4
}
```

Only R3 uses expert sorting. Top-p IDs, probabilities and candidate logits need their original correspondence. Other traces follow the ordinary codec path. The worker budget belongs to each Writer. One worker runs inline by default. Account for all writers on a host before adopting the measured setting of 16.

### Same-input compression results

[Three sets of 128 real answers](https://github.com/weierkeji/prime-rl-sii/blob/666a5ed9346e3e06340a9c6f5174ed94ba0dc4db/dev/setup/qwen36-r3-rdma/12tp2-r3-compression/same-input.csv) were encoded with identical raw bytes, Zstd level 1 and 16 threads. Sizes use decimal GB. Savings are relative to ordinary Zstd.

| Input | Raw GB | Zstd GB | Sorted GB | Fewer bytes | Summed decode seconds, ordinary → sorted |
|---|---:|---:|---:|---:|---:|
| B | 2.064 | 2.012 | 1.590 | 20.95% | 1.314 → 4.360 |
| C | 2.079 | 2.027 | 1.599 | 21.11% | 1.333 → 4.436 |
| D | 2.109 | 2.054 | 1.625 | 20.92% | 1.352 → 4.535 |

For C, 0.428 GB fewer bytes would save about 3.42 s on an ideal serial 1 Gbit/s link or 10.7 ms at 320 Gbit/s. Each link in a deployment sees only part of the data. Both sorting and transposition changed together, so these numbers cannot isolate their contributions. The last column sums work over answers. Wall time depends on how that work overlaps.

## Method 2 · Overlap Zstd decompression with P2P reads

### Why total CPU work can overstate the delay

[![Sequential P2P read and Zstd decompression](prime-rl-r3-figures/svg/03A-pipeline-motivation.svg)](prime-rl-r3-figures/pages/03A-pipeline-motivation.drawio)

A rank needs a complete compressed frame before it can restore its rows. Serial reads put the full decode cost on the critical path. Independent micro-batches and ranks can overlap. While one worker decompresses the Zstd frames for A and restores token order, another fetches B. The remaining questions are whether a training rank waits for its next input and whether prefetch fits the receive pool.

### Where overlap occurs

[![Overlapping P2P reads and Zstd decompression](prime-rl-r3-figures/svg/03B-pipeline-design.svg)](prime-rl-r3-figures/pages/03B-pipeline-design.drawio)

- **Publication.** Sorting and compression reuse a bounded worker pool. The publisher waits for a field's encoded frames before publishing it. Different requests can proceed concurrently. The optional [isolated publisher](https://github.com/weierkeji/prime-rl-sii/blob/666a5ed9346e3e06340a9c6f5174ed94ba0dc4db/src/prime_rl/transports/r3p2p/isolated.py) hands samples to a child process through memfd and a Unix socket. Budget shared-memory handoff separately.
- **Prefetch.** [The trainer integration](https://github.com/SchumiDing/prime-rl-sii/blob/aa0687d27d4e50ab45baf5e36feca011b4cf2b51/dev/setup/qwen36-r3-rdma/patches/mooncake-r3.patch#L265-L311) submits up to `reader.inflight` independent plans, two by default, and consumes them in plan order. [The replay benchmark](https://github.com/SchumiDing/prime-rl-sii/blob/aa0687d27d4e50ab45baf5e36feca011b4cf2b51/dev/setup/qwen36-r3-rdma/training/replay.py#L178-L209) also prefetches with two worker threads. Encoder threads and outstanding read plans are separate controls.
- **Inside one request.** [Pool.read_into](https://github.com/SchumiDing/prime-rl-sii/blob/aa0687d27d4e50ab45baf5e36feca011b4cf2b51/src/prime_rl/transports/r3p2p/transport.py#L222-L250) performs synchronous batch reads. [Reader.packed](https://github.com/weierkeji/prime-rl-sii/blob/666a5ed9346e3e06340a9c6f5174ed94ba0dc4db/src/prime_rl/transports/r3p2p/runtime.py#L559-L579) receives the requested buffer before decoding its frames in a loop. The measured overlap spans requests and processes. Intra-request streaming would require smaller asynchronous batches, completion events and buffer lifetime tracking.

Let R be the union of read intervals across all trainer processes and D the union of intervals spent on Zstd decompression and layout restoration on the same time base. Compute `overlap = duration(R ∩ D) / duration(D)`. Counting concurrent seconds once prevents double counting.

| Online run | Read activity | Decode and restore | Decode overlapped by reads | Read calls including decode |
|---|---:|---:|---:|---:|
| B | 0.767 s | 0.859 s | 88.28% | 0.880 s |
| C | 0.783 s | 0.856 s | 90.73% | 0.899 s |
| D | 0.754 s | 0.874 s | 84.93% | 0.893 s |

[Online measurements](https://github.com/weierkeji/prime-rl-sii/blob/666a5ed9346e3e06340a9c6f5174ed94ba0dc4db/dev/setup/qwen36-r3-rdma/12tp2-r3-compression/README.md) span eight trainer processes. In C, about 0.777 of 0.856 decode seconds coincided with reads. About 0.079 s of decode fell outside them. Complete read calls include other work as well. Subtracting the first column from the last would miss the overlapped portion. A high global overlap can coexist with a wait on the slowest rank.

### Deployment decision

Check identical real inputs first. Compare ordinary decoding with the original array and sorted decoding with `np.sort(routes, axis=-1)`. Then hold concurrency and CPU allocation fixed while measuring last publication, trainer stalls and full policy-cycle throughput. Prefer a trial of sorted frames on a constrained link with spare CPU. Reduce prefetch depth if concurrent receive buffers exhaust the pool.

The online groups also differed in placement controller or publication process, and generated answers varied. The experiments support about 21% fewer encoded bytes on matched inputs and substantial decode overlap. They do not establish a 21% training speedup.
