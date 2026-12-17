# 03 · CP chunking for rank-local reads and per-document Zigzag

[Site planning](01-rollout-trainer-site-planning.md) · [R3 compression and overlap](02-r3-zstd-reorder-pipeline.md) · **CP chunking** · [Storage and broadcast](04-mooncake-placement-broadcast.md)

[Draw.io](prime-rl-r3-figures/prime-rl-methods.drawio) · [PDF](prime-rl-r3-figures/prime-rl-methods.pdf)

**Write storage boundaries now. Decide rank ownership when reading.** A rollout writer can estimate the context parallelism degree without knowing the eventual rank placement, micro-batch composition or consumer order. For per-document Zigzag, 2N is the smallest uniform grid that aligns all 2N equal consumer intervals. When boundaries shift, it also gives a useful bound on duplicate whole-frame reads.

Assume one pipeline stage, N ≥ 2 consumer ranks and a document length divisible by 2N for the aligned case. B is the size of one complete copy of that stage's routes. With compression, B is the sum of encoded frame sizes for the chosen grid.

## Why the read path matters

[![Four shared frames for CP4](prime-rl-r3-figures/svg/04A-cp-motivation.svg)](prime-rl-r3-figures/pages/04A-cp-motivation.drawio)

| Path | Storage payload read | Extra work in the training group |
|---|---:|---|
| Each rank fetches the whole document | N × B | Each rank processes bytes it will discard. One Zstd frame per document produces this pattern for Zigzag. |
| Rank 0 reads and scatters | B | The leader handles the whole buffer, then sends roughly (N−1)/N of the decoded tensor to peers. |
| Each rank reads its own intersections | Ideally B | A compressed frame shared by different ranks can be fetched more than once. |

Storage reads and group redistribution have different costs. Scatter can use NVLink, the network or both. When the input is compressed, the redistribution typically moves decoded bytes. Rank-zero scatter does **not** imply N copies from storage. The [leader2N benchmark](https://github.com/SchumiDing/prime-rl-sii/blob/aa0687d27d4e50ab45baf5e36feca011b4cf2b51/dev/setup/qwen36-r3-rdma/training/replay.py#L188-L216) explicitly calls `dist.scatter`. The P2P path lets every rank call `Reader.packed` and retains a collective lifetime barrier before release.

## Worked example with four CP ranks

[![Eight independent frames for CP4](prime-rl-r3-figures/svg/04B-cp-design.svg)](prime-rl-r3-figures/pages/04B-cp-design.drawio)

For a document of 128 tokens and N=4, each of the eight logical segments contains 16 tokens. Rank r takes segments r and 2N−1−r in that order.

```text
Segment           0   1   2   3   4   5   6   7
Consumer rank     0   1   2   3   3   2   1   0
N frames         [  A  ] [  B  ] [  C  ] [  D  ]
2N frames        [0] [1] [2] [3] [4] [5] [6] [7]
```

Rank 0 needs only `[0,16)` and `[112,128)`. With four frames, it must fetch A and D in full. Rank 1 needs both of those frames as well. Ranks 2 and 3 both need B and C. With eight frames, rank 0 takes only 0 and 7, and rank 1 takes 1 and 6.

| Grid | Rows per frame | Total logical frame reads | Rows decoded | Relative to one copy |
|---|---:|---:|---:|---:|
| One frame | 128 | 4 | 512 | 4× |
| N = 4 | 32 | 8 | 256 | 2× |
| 2N = 8 | 16 | 8 | 128 | 1× |
| 3N = 12 | 10 or 11 | 16 | 172 | 1.34× |
| 4N = 16 | 8 | 16 | 128 | 1× |

The N and 2N variants both issue eight logical frame reads. Halving the frame size eliminates the duplicate rows. One batch READ can carry multiple regions. Count actual encoded bytes separately from logical reads and network calls.

## Why at least two frames have one reader

[![Six rank changes can split at most six of eight frames. Rank 3 reads both sides of the center from F3.](prime-rl-r3-figures/svg/04C-cp-boundaries.svg)](prime-rl-r3-figures/pages/04C-cp-boundaries.drawio)

**Count rank changes.** In one per-document Zigzag pass, the ranks run from 0 up to N−1 and back to 0. There are 2N−1 interior segment boundaries. The two middle segments both belong to rank N−1. That leaves **2N−2 changes of rank**. Each change can fall inside at most one storage frame. A change exactly on a frame edge shares neither neighbor.

If all 2N nonempty frames are touched, at least **2N − (2N−2) = 2** have only one reader. With A active frames and C changes of rank, the general lower bound is `max(0, A − C)`. It assumes a contiguous consumed range, one owner per token, and one read plan per rank. If several changes land in the same frame, fewer frames are shared.

**The middle frame.** The writer stores 128 tokens in eight 16-token frames. The trainer consumes the first 120, so each Zigzag segment has 15 tokens. Rank 3 owns both [45, 60) and [60, 75). The turn at 60 cuts F3 into [48, 60) and [60, 64). Rank 3 fetches F3 once, decompresses it once and takes both slices. F7 also has one reader, rank 0, which needs only [112, 120). The other six frames each have two readers. A frame spanning the turn stays private whenever it fits within those two middle segments. A wider frame can reach a different rank as well.

**Why 2N.** On an ideal equal-width grid, the first rank change at 1/(2N) of a full document can align only when the frame count is a multiple of 2N. Thus 2N is the smallest uniform grid for complete alignment. A weaker goal of guaranteeing just one private frame under full coverage needs only 2N−1 frames by the counting argument. On an N-frame grid with even N, every aligned frame spans two ranks. With odd N the middle frame covers both segments of the same rank.

## What two readers transfer

[![Both ranks fetch F1. Smaller nested frames reduce duplicate rows at the same cut.](prime-rl-r3-figures/svg/04D-cp-overread.svg)](prime-rl-r3-figures/pages/04D-cp-overread.drawio)

The boundary at token 30 splits F1 [16, 32). Rank 1 needs 14 rows and rank 2 needs two. Each fetches the entire Zstd frame. They decode 32 rows for 16 useful rows, an extra 16. At 4N the shared frame is [24, 32), and at 8N it is [28, 32). A raw reader can request exactly its own bytes on either side.

| Grid for the same 120 tokens | Active frames | Frame fetches | Duplicate rows | Unused tail rows | Total decoded rows |
|---|---:|---:|---:|---:|---:|
| N | 4 | 10 | 192 | 8 | 320 |
| 2N | 8 | 14 | 96 | 8 | 224 |
| 3N | 12 | 18 | 65 | 8 | 193 |
| 4N | 15 | 21 | 48 | 0 | 168 |
| 8N | 30 | 36 | 24 | 0 | 144 |
| 16N | 60 | 64 | 8 | 0 | 128 |

For each active frame j, let bⱼ be its compressed byte size and Uⱼ the set of distinct ranks fetching it. Within one request, the reader deduplicates by document, stage and chunk. These formulas count logical payload before transport overhead, retries or caching.

```text
bytes read       = Σ bⱼ × |Uⱼ|
duplicate bytes  = Σ bⱼ × (|Uⱼ| − 1)
decoded rows     = useful rows + unused tail rows in one copy + duplicate rows
```

Splitting each existing frame into smaller frames can only reduce or preserve duplicate **rows** for fixed ownership. Each child has a subset of its parent's readers. Encoded bytes can still rise with frame overhead or weaker compression. Moving from 2N to 3N shifts the cuts and can introduce new overlaps even for a previously aligned document. For M fully consumed equal-byte frames with total size B, each rank change adds at most one fetch, so volume is at most `B × (1 + C/M)`.

## Edge cases and all valid CP4 prefixes

[![A frame can have zero through four distinct readers in CP4.](prime-rl-r3-figures/svg/04E-cp-extremes.svg)](prime-rl-r3-figures/pages/04E-cp-extremes.drawio)

[![All sixteen positive prefix lengths accepted for 128 stored tokens with CP4 Zigzag, with fetch counts per frame.](prime-rl-r3-figures/svg/04F-cp-prefixes.svg)](prime-rl-r3-figures/pages/04F-cp-prefixes.drawio)

Each cell counts fetches of one stored frame across the four ranks. A dash means the frame is untouched. **Sum** counts logical fetches. Multiply it by 16 for total rows decoded. The table covers every positive multiple of eight through 128 with no padding.

| Case | Consequence |
|---|---|
| Full alignment, L = 128 | Eight private frames. A rank change at a frame edge adds no read. |
| Maximum sharing with all frames active, L = 120 | Six shared frames, two private. The lower bound is tight. |
| One inactive frame, L = 112 | Only F3 is private. F7 is unused. |
| Multiple changes in one frame, L = 104 | F4 touches ranks 3, 2 and 1. A shared frame can cost three fetches. |
| No private active frame, L = 96 | All six active frames have two readers. The turn at 48 is on a frame edge. |
| Turn inside a shared frame, L = 56 | F1 spans [16, 32). Rank 3 owns [21, 35), so rank 2 also needs F1. |
| All ranks share each active frame, L = 32 | Both active frames are fetched four times each. |
| Entire request fits in one frame, L = 16 or 8 | Four fetches. Even though each rank takes two slices, it fetches the frame once. At L = 8 only half the frame is useful. |
| Different document lengths | With independent full reads and the same CP degree, each document aligns separately. Mixing lengths alone does not move its boundaries. |
| Different writer and reader CP degrees | Use the reader's N for the turn count and the actual active frame count for A. With one rank, C = 0. |
| Very short samples or rounded cuts | Empty chunks are skipped. Count real nonempty frames. Zigzag requires a positive consumed length divisible by 2N and zero padding. |
| Packed order, repeated padding or overlapping requests | Determine the actual rank sets from the mapped intervals. Repeated tokens can have several owners. Separate calls can fetch a frame again. |

**CPU check.** For each of the 16 lengths and six grids above, four calls to `Reader.packed` used real Zstd frames and an in-memory pool. All 384 outputs matched the expected token order and all 128 cells of the 2N matrix matched the recorded frame requests. A separate enumeration of 10,796 layouts used N from 1 to 8, stored lengths through 128 and every valid positive prefix. All satisfied the active-frame bound. These checks measure read plans and correctness. The network timings below come from a separate experiment.

## From a sample to a rank-local tensor

1. **Select the stage.** [Writer._put_routes](https://github.com/SchumiDing/prime-rl-sii/blob/aa0687d27d4e50ab45baf5e36feca011b4cf2b51/src/prime_rl/transports/r3p2p/runtime.py#L156-L165) reads the shape and dtype from `RoutedExperts`. The configured `stages` give each pipeline parallel (PP) stage its ordered list of routing layers.
2. **Cut each sample independently.** [cuts and Layout.chunks](https://github.com/SchumiDing/prime-rl-sii/blob/aa0687d27d4e50ab45baf5e36feca011b4cf2b51/src/prime_rl/transports/r3p2p/layout.py#L10-L69) set `M = cp × chunks_per_cp` and boundary i to `floor(i × T / M)`. Empty intervals are skipped. The multiplier defaults to 2. The byte stride is `stage layer count × top_k × item size`. A chunk is an address range or an independent compressed frame. There is no file per chunk.
3. **Resolve ownership at read time.** [Reader.packed](https://github.com/SchumiDing/prime-rl-sii/blob/aa0687d27d4e50ab45baf5e36feca011b4cf2b51/src/prime_rl/transports/r3p2p/runtime.py#L453-L558) uses actual CP and PP ranks, document lengths and consumer order. [Layout.spans](https://github.com/SchumiDing/prime-rl-sii/blob/aa0687d27d4e50ab45baf5e36feca011b4cf2b51/src/prime_rl/transports/r3p2p/layout.py#L86-L98) gives byte offsets and lengths. Raw reads use exact subranges. Zstd reads whole frames, keyed by `(document, stage, chunk)`, and slices after decoding. Different ranks do not share a decoded-frame cache.
4. **Match the model's token order.** The default `order="packed"` divides the concatenated batch into contiguous equal slices and maps padding back to repeated leading tokens. The optional `order="zigzag"` requires no extra padding and each length divisible by 2N. Changing only the reader cannot change the attention operator's ordering.

For example, pack documents of lengths 128 and 64 with CP4. Every rank gets 48 tokens. In packed order rank 2 receives `[96,128)` from document one and `[0,16)` from document two. In per-document Zigzag it gets `[32,48)` and `[80,96)` from the first, then `[16,24)` and `[40,48)` from the second. The shape agrees but the rows differ. Unequal lengths alone do not break per-document alignment.

## How far to split

[The variable-length CPU experiment](https://github.com/SchumiDing/prime-rl-sii/blob/aa0687d27d4e50ab45baf5e36feca011b4cf2b51/dev/setup/qwen36-r3-rdma/MOONCAKE.md#variable-length-cpu-results) used 512 synthetic documents of 256–512 Ki tokens, packed four at a time into 128 micro-batches. CP32 spanned four trainer hosts. These measurements use ordinary Zstd. The final column includes the randomized 150 s publication window followed by one packed read.

| Frames per stage per document | Stored GiB | Zigzag GiB read | Zigzag s | Packed s | Metadata MiB | Publish + packed s |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 16.70 | 534.31 | 214.63 | 77.44 | 0.14 | — |
| 2N = 64 | 16.71 | 16.71 | 27.14 | 25.18 | 4.24 | 177.68 |
| 3N = 96 | 16.72 | 22.29 | 28.00 | 24.91 | 6.32 | 177.79 |
| 4N = 128 | 16.73 | 16.73 | 25.62 | 24.68 | 8.40 | 177.63 |
| 8N = 256 | 16.76 | 16.76 | 27.01 | 24.81 | 16.72 | 177.46 |
| 16N = 512 | 18.67 | 18.67 | 32.09 | 26.97 | 33.22 | 180.12 |

Going from one frame to 2N cut Zigzag traffic by about 32× and read time by 7.9×. Moving from 2N to 4N saved only 0.05 s on publication plus a packed read in these single trials. At 16N, more descriptors and lower compression efficiency increased cost. **Start with 2N and test 4N if packed boundaries frequently cross frames.**

Raw subrange reads have a different trade-off. One raw range and 2N raw ranges both transferred 60.49 GiB for CP32 Zigzag, taking 27.13 and 33.13 s respectively. Extra boundaries can still help placement. The synthetic expert IDs follow a compressible pattern. See the [uncut control](https://github.com/SchumiDing/prime-rl-sii/blob/aa0687d27d4e50ab45baf5e36feca011b4cf2b51/dev/setup/qwen36-r3-rdma/MOONCAKE.md#one-range-per-sample) and [per-frame results](https://github.com/SchumiDing/prime-rl-sii/blob/aa0687d27d4e50ab45baf5e36feca011b4cf2b51/dev/setup/qwen36-r3-rdma/MOONCAKE.md#measured-zstd-cost-and-distribution) before extrapolating to real traces.
