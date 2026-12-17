# 03 · Why start with 2N chunks for N context-parallel ranks?

[Site planning](01-rollout-trainer-site-planning.md) · [R3 compression and overlap](02-r3-zstd-reorder-pipeline.md) · **CP chunking** · [Storage and broadcast](04-mooncake-placement-broadcast.md)

[Draw.io](prime-rl-r3-figures/prime-rl-methods.drawio) · [PDF](prime-rl-r3-figures/prime-rl-methods.pdf)

**N is the context-parallel degree.** A packed sequence is divided into N contiguous rank intervals with N−1 internal boundaries. Rollout splits each document independently into 2N chunks per pipeline stage. With CP32, a 64-chunk document can have **31 chunks read twice and 33 read once, for 95 whole-frame reads**. This is the worst case when all 31 boundaries cut distinct frames inside that document.

The figures count Zstd frame requests across ranks. A frame is a separately compressed storage chunk. A rank fetches each frame it touches once per plan. Multiple frame requests can travel in one network operation.

## Why N chunks leave little protection against misalignment

[![CP4 with four frames. Three different rank boundaries cut F0, F1 and F2, giving seven reads.](prime-rl-r3-figures/svg/04A-cp-motivation.svg)](prime-rl-r3-figures/pages/04A-cp-motivation.drawio)

The writer knows the document length and the configured CP degree. It does not know where the document will land in a future packed micro-batch. A preceding document moves the rank boundaries relative to the stored frames.

Take a 128-token target document with four tokens before it. The packed length is 132, so each of the four ranks owns 33 tokens. Subtracting the four leading tokens puts the three internal cuts at **29, 62 and 95** inside the target. All counts below exclude the leading document.

With N = 4 frames, the writer cuts at 32, 64 and 96. Each consumer boundary lands inside a different frame. F0, F1 and F2 are fetched twice, F3 once. The readers decode `(3 × 2 + 1) × 32 = 224` rows for 128 useful rows. In the analogous CP32 case, **31 of 32 frames** are shared. Almost every frame is read twice.

## Why the minimum recommended split is 2N

[![The same CP4 cuts with eight frames. Only F1, F3 and F5 are shared.](prime-rl-r3-figures/svg/04B-cp-design.svg)](prime-rl-r3-figures/pages/04B-cp-design.drawio)

Keep the rank boundaries fixed and halve the frame width. The three cuts now hit F1, F3 and F5. The other five frames each have a single reader. The number of fetches increases from 7 to 11, but the duplicate rows fall from 96 to 48.

| CP4 layout | Twice | Once | Frame reads | Rows per frame | Duplicate rows | Total decoded rows |
|---|---:|---:|---:|---:|---:|---:|
| N = 4 | 3 | 1 | 7 | 32 | 96 | 224 |
| **2N = 8** | **3** | **5** | **11** | **16** | **48** | **176** |
| 4N = 16 | 3 | 13 | 19 | 8 | 24 | 152 |
| 8N = 32 | 3 | 29 | 35 | 4 | 12 | 140 |

**The counting argument.** Assume a full document, one pass, no repeated padding, and one contiguous interval per CP rank. A rank boundary inside a frame adds one reader to that frame. A boundary on a frame edge adds none. Let M be the number of nonempty frames and C the number of rank boundaries strictly inside frames of this document.

```text
C ≤ N − 1
whole-frame reads  = M + C
single-reader frames ≥ M − C
```

For **M = 2N**, at most N−1 frames are shared and at least N+1 have one reader. With equal-size frames, the worst-case read factor is `(3N−1)/(2N) = 1.5 − 1/(2N)`. For M = N the corresponding factor is `2 − 1/N`.

The writer offers **integer multiples of N** through `chunks_per_cp`. Among these choices, 2N is the smallest grid that guarantees fewer than half the frames are shared under the assumptions above. Exact alignment can make even N frames sufficient for a particular batch. Finer grids trade smaller duplicate regions for more requests and metadata.

## Where the alternating pattern comes from

[![Left and right offsets for CP4 with eight fixed frames. The shared frames move from F1, F3, F5 to F2, F4, F6.](prime-rl-r3-figures/svg/04C-cp-boundaries.svg)](prime-rl-r3-figures/pages/04C-cp-boundaries.drawio)

With two frames per rank on average, a small offset often places a cut in every other frame. Moving the four extra tokens from before the target to after it changes which frames are shared.

| Position of the extra tokens | Cuts within the target | F0 through F7 | Total |
|---|---|---|---:|
| Before | 29, 62, 95 | `1 2 1 2 1 2 1 1` | 11 |
| After | 33, 66, 99 | `1 1 2 1 2 1 2 1` | 11 |

There are only three internal cuts. The document ends do not join two ranks. Extending the alternation through all eight frames would count a fourth cut that does not exist.

## CP32 worked example · 31 × 2 + 33 = 95

[![CP32 with all 64 frames. F1, F3 through F61 are read twice. All 33 remaining frames are read once.](prime-rl-r3-figures/svg/04D-cp-overread.svg)](prime-rl-r3-figures/pages/04D-cp-overread.drawio)

Put 64 tokens before a 524,288-token document. With N = 32, each rank owns `(524,288 + 64) / 32 = 16,386` tokens. Each of the 64 target frames holds 8,192 rows. Rank boundary i is at `16,386i − 64` in target coordinates, for i from 1 to 31.

- The first cut at 16,322 falls inside F1. The last at 507,902 falls inside F61.
- The 31 odd frames from F1 through F61 have two readers. The 32 even frames and F63 have one each.
- The target costs **95 frame reads** and **778,240 decoded rows**. The extra 253,952 rows amount to 48.44% of one copy. Actual network bytes depend on the compressed sizes of the shared frames.

| CP32 layout | Twice | Once | Frame reads | Decoded rows | Relative to one copy |
|---|---:|---:|---:|---:|---:|
| N = 32 | 31 | 1 | 63 | 1,032,192 | 1.96875× |
| **2N = 64** | **31** | **33** | **95** | **778,240** | **1.484375×** |

## How much does a crossed frame cost?

[![The same three CP4 boundaries duplicate fewer rows as the writer splits the document more finely.](prime-rl-r3-figures/svg/04E-cp-extremes.svg)](prime-rl-r3-figures/pages/04E-cp-extremes.drawio)

At 2N in the CP4 example, F1 spans [16, 32). Rank 0 needs 13 rows before token 29. Rank 1 needs the remaining three. Each downloads and decompresses the whole frame. Together they decode 32 rows and use 16. A raw reader can fetch precisely the two disjoint subranges.

For each active frame j, let bⱼ be its encoded size and uⱼ the number of distinct ranks requesting it. The logical storage payload, before retries, protocol overhead and placement traffic, is

```text
frame reads     = Σ uⱼ
bytes requested = Σ bⱼ × uⱼ
duplicate bytes = Σ bⱼ × (uⱼ − 1)
```

Splitting a frame into smaller children cannot increase duplicate rows for a fixed partition. Each child's readers are a subset of its parent's readers. Compression efficiency may fall and descriptor costs may rise. The 95/64 factor applies exactly to equal-width decoded rows and to bytes only when encoded frames have equal sizes.

## Boundary cases

[![Packed CP4 with different leading token counts. The table lists every frame's reader count and the total.](prime-rl-r3-figures/svg/04F-cp-prefixes.svg)](prime-rl-r3-figures/pages/04F-cp-prefixes.drawio)

| Situation | How to count |
|---|---|
| All cuts aligned | Each frame is read once. CP32 with 64 frames takes 64 reads. |
| Some cuts aligned or outside this document | Count only cuts strictly inside its frames. At CP4 with 32 leading tokens, the cut at 48 lands on a frame edge. Only two frames are shared. |
| Every cut inside a different frame | The maximum is N−1 shared frames. At CP32 with 64 frames, the total reaches 95. |
| Several cuts in one coarse frame | A frame containing q internal cuts has q+1 readers. The one-frame baseline can have N readers. |
| Multiple documents per batch | The N−1 cuts belong to the entire packed sequence. Across all documents, each cut can affect at most one frame. |
| Partial reads or short documents | Count only touched nonempty frames. A partial final frame can contain unused rows even with one reader. |
| Repeated padding, overlapping requests or a different token order | Rebuild the reader sets from the actual token ranges. The one-contiguous-interval assumption may no longer hold. |

## How the training path selects the rows

1. **Select the stage.** [Writer._put_routes](https://github.com/SchumiDing/prime-rl-sii/blob/aa0687d27d4e50ab45baf5e36feca011b4cf2b51/src/prime_rl/transports/r3p2p/runtime.py#L156-L165) reads the shape and dtype from `RoutedExperts`. The configured `stages` give each pipeline parallel (PP) stage its ordered list of routing layers.
2. **Cut each sample independently.** [cuts and Layout.chunks](https://github.com/SchumiDing/prime-rl-sii/blob/aa0687d27d4e50ab45baf5e36feca011b4cf2b51/src/prime_rl/transports/r3p2p/layout.py#L10-L69) set `M = cp × chunks_per_cp` and boundary i to `floor(i × T / M)`. Empty intervals are skipped. The multiplier defaults to 2. The byte stride is `stage layer count × top_k × item size`. A chunk is an address range or an independent compressed frame. There is no file per chunk.
3. **Resolve ownership at read time.** [Reader.packed](https://github.com/SchumiDing/prime-rl-sii/blob/aa0687d27d4e50ab45baf5e36feca011b4cf2b51/src/prime_rl/transports/r3p2p/runtime.py#L453-L558) uses actual CP and PP ranks, document lengths and consumer order. [Layout.spans](https://github.com/SchumiDing/prime-rl-sii/blob/aa0687d27d4e50ab45baf5e36feca011b4cf2b51/src/prime_rl/transports/r3p2p/layout.py#L86-L98) gives byte offsets and lengths. Raw reads use exact subranges. Zstd reads whole frames, keyed by `(document, stage, chunk)`, and slices after decoding. Different ranks do not share a decoded-frame cache.
4. **Map the packed sequence back to documents.** The [training integration](https://github.com/SchumiDing/prime-rl-sii/blob/aa0687d27d4e50ab45baf5e36feca011b4cf2b51/dev/setup/qwen36-r3-rdma/patches/mooncake-r3.patch#L34-L40) uses the reader's default `order="packed"`. It [passes the actual lengths and padding](https://github.com/SchumiDing/prime-rl-sii/blob/aa0687d27d4e50ab45baf5e36feca011b4cf2b51/dev/setup/qwen36-r3-rdma/patches/mooncake-r3.patch#L292-L295) to the reader. [packed_ranges](https://github.com/SchumiDing/prime-rl-sii/blob/aa0687d27d4e50ab45baf5e36feca011b4cf2b51/src/prime_rl/transports/r3p2p/layout.py#L24-L41) intersects one contiguous interval per rank with the documents. The separate per-document Zigzag option assigns two intervals per rank and is outside this analysis.

A leader-based implementation can also read one copy and [scatter decoded rows](https://github.com/SchumiDing/prime-rl-sii/blob/aa0687d27d4e50ab45baf5e36feca011b4cf2b51/dev/setup/qwen36-r3-rdma/training/replay.py#L203-L216). It adds redistribution inside the training group. The direct reader instead requests the frames it needs from storage. Its duplicate payload depends on frame boundaries. These are different communication costs.

**Figure verification.** The six diagrams use the default packed reader and one pipeline stage. Across 96 rank calls, `Reader.packed` returned the expected token order and requested the frame counts shown. The test used real Zstd frames in an in-memory pool. It validates requests and output rows, without timing a network.

## What the four-host CP32 experiment measured

The [packed CPU experiment](https://github.com/SchumiDing/prime-rl-sii/blob/aa0687d27d4e50ab45baf5e36feca011b4cf2b51/dev/setup/qwen36-r3-rdma/MOONCAKE.md#measured-zstd-cost-and-distribution) used 512 synthetic documents of 256–512 Ki tokens, four per micro-batch. The 31 interior boundaries are shared across **all four** documents in each batch. At 2N, the [recorded counts](https://github.com/SchumiDing/prime-rl-sii/blob/aa0687d27d4e50ab45baf5e36feca011b4cf2b51/dev/setup/qwen36-r3-rdma/zstd-results.json) are

```text
frames per batch       = 4 × 64 = 256
reads per batch        = 31 × 2 + 225 × 1 = 287
reads over 128 batches = 128 × 287 = 36,736
shared frames          = 128 × 31 = 3,968
```

The single-document example spends all 31 boundaries on one document. In the measured workload, one batch has 256 frames. Applying 95 reads to each of the four documents would count the same boundary budget four times.

| Frames per document | Stored GiB | Packed read GiB | Metadata MiB | Last publish s | Read s | Publish + read s |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 16.70 | 150.00 | 0.14 | 152.02 | 77.44 | 229.46 |
| **2N = 64** | **16.71** | **18.80** | **4.24** | **152.49** | **25.18** | **177.68** |
| 3N = 96 | 16.72 | 18.11 | 6.32 | 152.88 | 24.91 | 177.79 |
| 4N = 128 | 16.73 | 17.77 | 8.40 | 152.95 | 24.68 | 177.63 |
| 8N = 256 | 16.76 | 17.28 | 16.72 | 152.65 | 24.81 | 177.46 |
| 16N = 512 | 18.67 | 18.96 | 33.22 | 153.15 | 26.97 | 180.12 |

The last column adds the time to the last publication, including the randomized 150-second arrival schedule, and one packed read. Totals use unrounded [single-frame](https://github.com/SchumiDing/prime-rl-sii/blob/aa0687d27d4e50ab45baf5e36feca011b4cf2b51/dev/setup/qwen36-r3-rdma/uncut-results.json) and [chunked](https://github.com/SchumiDing/prime-rl-sii/blob/aa0687d27d4e50ab45baf5e36feca011b4cf2b51/dev/setup/qwen36-r3-rdma/zstd-results.json) measurements. Read time includes decompression, assembly, other HTTP columns and hash checks. These are replay timings, excluding model training.

**Start with 2N for compressed replay.** Against the one-frame run, packed payload fell from 150.00 to 18.80 GiB and publication plus one read fell from 229.46 to 177.68 seconds. At 4N, metadata nearly doubled for a 0.05-second change in the total. Each configuration ran once, and some hosts changed before the [one-frame control](https://github.com/SchumiDing/prime-rl-sii/blob/aa0687d27d4e50ab45baf5e36feca011b4cf2b51/dev/setup/qwen36-r3-rdma/MOONCAKE.md#one-range-per-sample). The small differences among 2N, 4N and 8N do not establish a stable timing winner. The synthetic expert IDs compress readily. Real traces may have a different size distribution.
