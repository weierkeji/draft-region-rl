"""Draw the motivation figures using the paper's editable figure primitives."""

import csv
import json
import os
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parents[1] / "prime-rl-methods/prime-rl-r3-figures/src"))
sys.dont_write_bytecode = True

import diagram as d
from dense import bar, head, marker, panel, split, tag
from diagram import (
    BLACK,
    LIGHT,
    ROSE,
    K,
    L,
    R,
    S,
    W,
    arrow,
    dot,
    end,
    line,
    rect,
    rule,
    txt,
)
from pdf_export import finalize
from render import dispose, draw, load, pdf, raster, size, unref

MIB = 2**20
GIB = 2**30
HEIGHT = 388


def backlog_size(batch):
    """One full batch per allowed version of lag, excluding the batch in use."""
    # Model card and report references in the paper: qwen35a3b, qwen2026qwen35,
    # kimik3. Only routed experts need a replay ID.
    models = [
        ("Qwen3.5-35B", 40, 8, 1, LIGHT),
        ("Qwen3.5-397B", 60, 10, 2, BLACK),
        ("Kimi K3", 93 - 1, 16, 2, R),
    ]
    assert batch["tokens"] == batch["traces"] * 524288 == 2**27
    sizes = [batch["tokens"] * layers * k * width for _, layers, k, width, _ in models]
    assert sizes[0] == batch["r3_bytes"]
    d.start(
        "00-r3-backlog",
        "Raw R³ staging volume",
        "Projected routing IDs for 256 full-length traces per queued batch. "
        "The table gives the line-rate time for one batch, excluding other trace fields.",
        HEIGHT,
        680,
    )
    txt(6, 16, "Projected R³ backlog (GiB)", 21, True, K, "l")
    txt(674, 16, "256 traces × 512K tokens", 19, True, R, "r")
    rule(6, 34, 674, 34, K, 1.65)
    for x, (name, *_, color) in zip((26, 265, 532), models, strict=True):
        rect(x, 46, 24, 15, color, K, 1.2)
        txt(x + 33, 54, name, 17, True, K, "l")
    baseline = 212
    scale = 130 / 6000
    for tick in (0, 2000, 4000, 6000):
        y = baseline - tick * scale
        rule(70, y, 669, y, L, 1, True)
        txt(61, y, f"{tick:,}", 16, False, S, "r")
    line([(70, 75), (70, baseline), (669, baseline)], K, 1.3)
    for center, lag in zip((170, 370, 570), (1, 5, 15), strict=True):
        for offset, model, payload in zip((-59, 0, 59), models, sizes, strict=True):
            gib = payload * lag / GIB
            x = center + offset
            h = gib * scale
            rect(x - 22, baseline - h, 44, h, model[-1], K, 1)
            tag(x, baseline - h - 12, f"{gib:,.0f}", 16, R if model[-1] == R else K)
        txt(center, 232, f"Max staleness {lag}", 17, True)
    split(250)
    txt(6, 270, "One batch at line rate (s)", 18, True, K, "l")
    txt(674, 270, "Routing IDs only", 17, True, S, "r")
    rates = (1, 10, 30, 100)
    head(6, 297, "Model", "l")
    head(201, 297, "B/token")
    for j, rate in enumerate(rates):
        head(303 + 106 * j, 297, f"{rate} Gbps")
    for i, (model, payload) in enumerate(zip(models, sizes, strict=True)):
        y = 322 + i * 26
        c = R if model[-1] == R else K
        txt(6, y, model[0], 17, True, c, "l")
        txt(201, y, f"{payload // batch['tokens']:,}", 17, False, c)
        for j, rate in enumerate(rates):
            txt(303 + 106 * j, y, f"{8 * payload / (rate * 1e9):,.1f}", 17, True, c)
    end()


def rack(x, y, fill):
    """Three editable server trays, centered at the site's position."""
    edge = R if fill == ROSE else K
    ink = W if fill == K else edge
    for dy in (-13, 0, 13):
        rect(x - 20, y + dy - 5.5, 40, 11, fill, edge, 1.3, rad=1.5)
        dot(x - 13, y + dy, 1.9, ink)
        rule(x + 1, y + dy, x + 14, y + dy, ink, 1.7)


def disk(x, y):
    for dy in (10, 0, -10):
        rect(x - 21, y + dy - 1, 42, 10, LIGHT, S, 1.4, oval=True)
        rect(x - 21, y + dy - 6, 42, 10, LIGHT, d.N)
        for side in (x - 21, x + 21):
            rule(side, y + dy - 6, side, y + dy + 4, S, 1.4)
    rect(x - 21, y - 21, 42, 10, W, S, 1.4, oval=True)


def route(data):
    waves = data["waves"]
    stage = sum(w["stage_s"] for w in waves)
    read = sum(w["read_s"] for w in waves)
    total = stage + read
    payload = sum(w["bytes"] for w in waves) / GIB
    free = data["free_gib"]
    links = data["links_mib_s_ms"]
    panel(
        "01-write-detour",
        "a",
        "The faster write adds a hop",
        f"{total:.2f} s for 256 traces",
        "Fast can write to both destinations. A first-hop-only decision sends the "
        "batch to Slow. The trainer then reads it back over a 128 MiB/s link. "
        "Only the solid two-hop path is timed here.",
        HEIGHT,
    )
    arrow(104, 51, 136, 51, R, 2.7)
    txt(144, 51, "Write-only baseline", 17, True, K, "l")
    arrow(365, 51, 406, 51, S, 1.9, True)
    txt(415, 51, "Direct link", 17, True, S, "l")
    rack(44, 87, ROSE)
    txt(44, 52, "Slow", 20, True)
    txt(44, 120, "Staging", 17)
    rack(272, 161, LIGHT)
    txt(239, 158, "Fast", 20, True, K, "r")
    txt(239, 180, "Producer", 17, False, K, "r")
    rack(621, 122, K)
    txt(621, 61, "Trainer", 20, True)
    txt(621, 85, "Consumer", 17)
    arrow(252, 148, 64, 87, R, 3, False, 10)
    arrow(64, 74, 601, 122, R, 3, False, 10)
    bw, delay = links["fast-slow"]
    txt(98, 149, f"{bw:,} MiB/s", 18, True, R)
    txt(198, 108, f"{delay} ms", 17, False)
    bw, delay = links["slow-train"]
    txt(407, 76, f"{bw:,} MiB/s   /   {delay} ms", 18, True, R)
    bw, delay = links["fast-train"]
    arrow(292, 161, 601, 135, S, 2, True, 9)
    txt(468, 176, f"Trainer RAM   /   {bw:,} MiB/s   /   {delay} ms", 17, True, S)
    txt(6, 198, f"Slow and trainer each have {free} GiB free", 17, True, K, "l")
    txt(674, 198, f"{payload / 4:.2f} GiB per wave", 17, True, S, "r")
    split(216)
    txt(6, 237, "4 waves × 64 traces", 18, True, K, "l")
    txt(674, 237, f"{payload:.2f} GiB per hop   /   {2 * payload:.2f} GiB total", 17, True, R, "r")
    w = 668 * stage / total
    bar(6, 266, w, 26, BLACK)
    bar(6 + w, 266, 668 - w, 26, R, f"Trainer read + CRC32    {read:.2f} s   ({read / total:.1%})")
    rule(29, 279, 29, 288, K, 1.7)
    txt(6, 301, f"Write and staging   {stage:.2f} s", 17, True, K, "l")
    txt(674, 301, "Elapsed time per wave (s)", 17, True, S, "r")
    for i, wave in enumerate(waves):
        x = 6 + i * 170
        txt(x, 330, f"W{i + 1}", 17, True, S, "l")
        txt(x + 138, 330, f"{wave['stage_s'] + wave['read_s']:.2f}", 18, True, K, "r")
        if i < 3:
            rule(x + 151, 318, x + 151, 342)
    split(350)
    txt(340, 369, "Would writing to trainer RAM finish the batch sooner?", 18, True, R)
    end()


def key(x, y, label, color, diamond=False):
    rule(x, y, x + 38, y, color, 2.7)
    if diamond:
        marker(x + 19, y, color, 6)
    else:
        dot(x + 19, y, 5, color, W)
    txt(x + 48, y, label, 17, True, color, "l")


def axes(y_top, y_bottom, ticks, counts):
    x0, x1 = 56, 649

    def xy(t, n):
        return (x0 + t * (x1 - x0) / ticks[-1], y_bottom - n * (y_bottom - y_top) / counts[-1])

    for n in counts:
        _, y = xy(0, n)
        rule(x0, y, x1, y, L, 1)
        txt(x0 - 9, y, n, 16, False, S, "r")
    for t in ticks:
        x, _ = xy(t, 0)
        rule(x, y_top, x, y_bottom, L, 1, True)
        txt(x, y_bottom + 17, t, 16, False, S)
    line([(x0, y_top), (x0, y_bottom), (x1, y_bottom)], K, 1.5)
    return xy


def cdf(xy, rec, color, diamond=False, ratios=(0.75, 1)):
    # One vertical step per verified sample, preserving ties at millisecond resolution.
    pts = [xy(0, 0)]
    for n, t in enumerate(rec["ready_ms"]):
        pts.extend([xy(t / 1000, n), xy(t / 1000, n + 1)])
    pts.append(xy(rec["read_s"], len(rec["ready_ms"])))
    # diagrams.net discards consecutive subpixel segments while exporting
    # a polyline. Preserve the native staircase in SVG/PDF/PNG. In Draw.io,
    # join the actual end points of subpixel bursts, keeping idle spans.
    line(pts, color, 2.55)
    if abs(pts[1][1] - pts[2][1]) < 1:
        controls = d.graph[-1].find("mxGeometry/Array")
        keep = {0, len(pts) - 1}
        anchor = 0
        for i in range(1, len(pts)):
            if pts[i][0] - pts[i - 1][0] >= 1:
                if (
                    i - 1 != anchor
                    and abs(pts[anchor][1] - pts[i - 1][1]) < 1
                    and anchor
                    and pts[anchor][0] - pts[anchor - 1][0] < 1
                ):
                    keep.discard(anchor)
                keep.update((i - 1, i))
                anchor = i
            elif abs(pts[i][1] - pts[anchor][1]) >= 2:
                keep.add(i)
                anchor = i
        for i, point in enumerate(list(controls), 1):
            if i not in keep:
                controls.remove(point)
    for ratio in ratios:
        j = round(len(rec["ready_ms"]) * ratio)
        x, y = xy(rec["ready_ms"][j - 1] / 1000, j)
        if diamond:
            marker(x, y, color, 6)
        else:
            dot(x, y, 5.5, color, W, 1.2)


def backlog(rows):
    panel(
        "02-queue-depth",
        "b",
        "The next batch spans two sites",
        f"{rows[0]['local_slots']} local slots",
        "Local memory can hold three batches. With placement proportional to site "
        "capacity, 102 or 128 of the next 256 samples reside on Slow. Each step "
        "marks a verified sample in that batch.",
        HEIGHT,
    )
    txt(6, 54, "Capacity-based placement", 18, True, K, "l")
    txt(
        674,
        54,
        f"{rows[0]['local_gib']:.1f} GiB local   /   256 traces per batch",
        17,
        True,
        S,
        "r",
    )
    for x, s in [(6, "Batches"), (164, "Queue (GiB)"), (381, "Next batch"), (672, "Read + verify")]:
        head(x, 88, s, "l" if x == 6 else ("r" if x == 672 else "m"))
    for i, r in enumerate(rows):
        y = 120 + 38 * i
        txt(43, y, r["batches"], 19, True)
        txt(164, y, f"{r['queue_gib']:.2f}", 18)
        near = 256 - r["slow"]
        w = near / 256 * 276
        bar(246, y, w, 29, LIGHT, f"{near} local", True)
        bar(246 + w, y, 276 - w, 29, R, f"{r['slow']} slow")
        txt(670, y, f"{r['read_s']:.2f} s", 19, True, R if i else K, "r")
    split(185)
    txt(6, 205, "Verified samples", 18, True, K, "l")
    key(326, 205, "5 batches", K)
    key(513, 205, "6 batches", R, True)
    xy = axes(232, 331, [0, 30, 60, 90, 120, 150, 180], [0, 64, 128, 192, 256])
    for i, r in enumerate(rows):
        color = R if i else K
        cdf(xy, r, color, bool(i))
        x, y = xy(r["last_local_s"], 256 - r["slow"])
        if i:
            marker(x, y, color, 5.5)
        else:
            dot(x, y, 5, color, W)
        tag(209 + i * 286, 306, f"{256 - r['slow']} local by {r['last_local_s']:.2f} s", 17, color)
    txt(340, 373, "Elapsed time since the next batch read began (s)", 17, True, S)
    end()


def memory(r):
    read = r["read_s"]
    bw, ms = r["slow_mib_s_ms"]
    panel(
        "03-remote-readback",
        "c",
        "Readback over a slow link",
        f"{read:.2f} s for 256 traces",
        "The trainer is the only site with access to GPFS in this schematic. "
        "The measured path reads all traces from Slow RAM and verifies CRC32. "
        "The timer excludes persistence and all GPFS operations.",
        HEIGHT,
    )
    txt(6, 54, f"256 traces   /   {r['bytes'] / GIB:.2f} GiB", 18, True, K, "l")
    txt(674, 54, "Local memory full", 18, True, R, "r")
    rack(99, 149, LIGHT)
    txt(44, 139, "Slow", 20, True)
    txt(44, 161, "RAM", 17)
    rack(501, 93, K)
    txt(533, 83, "Trainer", 20, True, K, "l")
    txt(533, 105, "Consumer", 17, False, K, "l")
    arrow(119, 136, 481, 93, R, 3, False, 10)
    txt(277, 84, f"Link cap   {bw} MiB/s   /   {ms} ms", 18, True, R)
    txt(298, 146, f"Read + CRC32   {r['bytes'] / MIB / read:.2f} MiB/s", 17, True)
    rule(493, 111.5, 472, 153, S, 1.8, True)
    disk(469, 174)
    txt(498, 160, "Trainer-only GPFS", 17, True, K, "l")
    txt(498, 182, "256 saved objects", 17, False, S, "l")
    split(204)
    txt(6, 224, "Traces verified", 18, True, K, "l")
    txt(674, 224, f"First trace after {r['ready_ms'][0] / 1000:.2f} s", 17, True, S, "r")
    xy = axes(248, 332, [0, 60, 120, 180, 240, 300, 360], [0, 64, 128, 192, 256])
    cdf(xy, r, R, True, (0.25, 0.5, 0.75, 1))
    for n in (64, 128, 192, 256):
        t = r["ready_ms"][n - 1] / 1000
        x, y = xy(t, n)
        tag(x - 51, y + (-16 if n <= 192 else 31), f"{t:.2f} s", 16, K)
    txt(340, 373, "Elapsed time since remote read began (s)", 17, True, S)
    end()


def space(data):
    rows = data["cases"]
    extra = rows[0]["slow_bytes"] / MIB / 256
    links = data["links_mib_s_ms"]
    panel(
        "05-stranded-space",
        "d",
        "Fragmented free space",
        f"{160 + extra:.2f} MiB per trace",
        "Slow holds each original trace. Local and Fast have per-trace quotas. "
        "Each baseline leaves 16 MiB in both pools and reads the tail from Slow. "
        "The table shows the faster measured assignment in each pair, averaged "
        "over 256 traces. Local and the trainer share a host.",
        HEIGHT,
    )
    rack(44, 129, ROSE)
    txt(44, 73, "Slow", 20, True)
    txt(44, 95, "Source", 17)
    txt(6, 165, f"{data['slow_free_bytes'] / GIB:.2f} GiB free", 16, True, S, "l")
    rack(279, 65, LIGHT)
    txt(310, 56, "Fast", 20, True, K, "l")
    rack(616, 103, K)
    txt(616, 62, "Trainer", 20, True)
    rack(421, 172, LIGHT)
    txt(450, 177, "Local", 19, True, K, "l")
    for src, dst, link, x, y in [
        ((64, 116), (259, 65), "slow-fast", 156, 51),
        ((299, 78), (596, 90), "fast-train", 470, 59),
        ((64, 142), (401, 172), "slow-local", 264, 179),
        ((441, 159), (596, 116), "local-train", 601, 152),
        ((64, 129), (596, 103), "slow-train", 298, 117),
    ]:
        direct = link == "slow-train"
        bw, ms = links[link]
        color = R if direct else S
        arrow(*src, *dst, color, 2.8 if direct else 1.9, False, 9)
        if link == "local-train":
            txt(x, y, f"{bw:,} MiB/s", 16, True, color)
            txt(x, y + 24, f"{ms} ms", 16, True, color)
        else:
            tag(x, y, f"{bw:,} MiB/s · {ms} ms", 16, color)
    split(196)
    txt(6, 216, f"Baseline    16 MiB free per pool < {extra:.2f} MiB tail", 17, True, K, "l")
    txt(674, 216, f"{rows[0]['slow_bytes'] / GIB:.2f} GiB from Slow", 17, True, R, "r")
    split(235)
    txt(6, 256, "Best in each pair   /   MiB per trace", 18, True, K, "l")
    for x, label, color in [(439, "Read", LIGHT), (563, "Free", ROSE)]:
        rect(x, 247, 23, 18, color, K, 1)
        txt(x + 31, 256, label, 17, True, S, "l")
    for x, label in [
        (65, "Local + Fast"),
        (175, "Tail site"),
        (306, "Local"),
        (478, "Fast"),
        (629, "Slow"),
    ]:
        head(x, 284, label)
    for i, row in enumerate(rows):
        y = 318 + 42 * i
        a, b = row["capacity_mib"]
        txt(65, y, f"{a} + {b}", 18, True)
        txt(175, y, row["tail_site"].title(), 18, True, R)
        local, fast, slow = [v / MIB / 256 for v in row["best_read_bytes"]]
        for x, read, cap in [(228, local, a), (404, fast, b)]:
            bar(x, y, 86, 30, LIGHT, f"{read:.2f}", True)
            bar(x + 86, y, 72, 30, ROSE, f"{cap - read:.2f}", True)
        txt(629, y, f"{slow:.2f}", 18, True, R if slow else K)
    end()


def compression():
    """Compare byte order at each fixed Zstd level on identical R³ inputs."""
    with (ROOT / "data/same-input.csv").open() as f:
        trials = list(csv.DictReader(f))
    batches = {}
    for row in trials:
        assert row["workers"] == "16" and row["answers"] == "128"
        raw = int(row["raw_B"])
        batch = batches.setdefault(row["group"], {"raw": raw})
        assert batch["raw"] == raw and raw % 320 == 0
        key = (int(row["level"]), row["compression"])
        assert key not in batch
        batch[key] = int(row["wire_bytes"])
    assert len(trials) == 12 and sorted(batches) == ["B", "C", "D"]
    totals = {key: sum(b[key] for b in batches.values()) for key in batches["B"]}
    raw = totals["raw"]
    tokens = raw // 320
    codecs = ("zstd", "zstd_layer_sorted")
    panel(
        "08-r3-compression",
        "a",
        "R³ compression by layout",
        "3 × 128 responses",
        "The same 384 Qwen3.6 responses are encoded at Zstd levels 1 and 9. "
        "Bar lengths give aggregate decimal GB. Ratios divide raw by encoded bytes. "
        "Each batch compares the original and reordered layouts at the same level.",
        HEIGHT,
    )
    txt(6, 55, "Qwen3.6-35B-A3B", 18, True, K, "l")
    for x, color, label in [(314, BLACK, "Original"), (500, R, "Reordered")]:
        rect(x, 47, 25, 16, color, K, 1)
        txt(x + 34, 55, label, 17, True, color, "l")
    head(6, 84, "Zstd", "l")
    head(272, 84, "Total size (GB)")
    head(521, 84, "B/token")
    head(632, 84, "Ratio")
    for y, label in [(111, "Raw"), (157, "Level 1"), (220, "Level 9")]:
        txt(6, y, label, 18, True, K, "l")
    for y, key, fill in [
        (111, "raw", LIGHT),
        (143, (1, codecs[0]), BLACK),
        (171, (1, codecs[1]), R),
        (206, (9, codecs[0]), BLACK),
        (234, (9, codecs[1]), R),
    ]:
        size = totals[key]
        color = R if fill == R else K
        bar(96, y, 352 * size / raw, 24, fill, f"{size / 1e9:.3f}", fill == LIGHT)
        txt(521, y, f"{size / tokens:.1f}", 17, False, color)
        txt(632, y, f"{raw / size:.2f}×", 18, True, color)
    split(256)
    head(6, 275, "Batch", "l")
    head(121, 275, "Raw GB")
    for x, level in [(175, 1), (432, 9)]:
        head(x + 78, 275, f"Level {level} (GB)")
        head(x + 208, 275, "Saved")
    for i, (group, batch) in enumerate(sorted(batches.items())):
        y = 305 + i * 32
        txt(32, y, group, 18, True)
        txt(121, y, f"{batch['raw'] / 1e9:.3f}", 17)
        for x, level in [(175, 1), (432, 9)]:
            original, reordered = [batch[level, codec] for codec in codecs]
            txt(x + 78, y, f"{original / 1e9:.3f} → {reordered / 1e9:.3f}", 17)
            txt(x + 208, y, f"{1 - reordered / original:.2%}", 17, True, R)
    end()


def cp_reads(rows, batch):
    """Show token ownership after decode separately from encoded read volume."""
    runs = {(row["cp"], row["codec"]): row for row in rows}
    raw, raw32 = runs[4, "raw"], runs[32, "raw"]
    z4, z32 = runs[4, "zstd"], runs[32, "zstd"]
    assert raw["read_bytes"] == raw32["read_bytes"] == batch["r3_bytes"]
    assert z4["stored_bytes"] == z32["stored_bytes"]
    panel(
        "09-cp-reads",
        "b",
        "Whole-sample reads",
        f"{z32['read_bytes'] / GIB:.2f} GiB at CP32",
        "Four ranks read the same Zstd frame independently. Each keeps two of "
        "eight token ranges after decoding. Measured reads across all ranks "
        "include both local and remote storage for 512 synthetic samples.",
        HEIGHT,
    )
    txt(6, 55, "One sample at CP4", 18, True, K, "l")
    for x, fill, label in [(280, BLACK, "Used rows"), (465, ROSE, "Discarded rows")]:
        rect(x, 47, 24, 16, fill, K, 1)
        txt(x + 33, 55, label, 17, True, K, "l")
    rect(6, 83, 117, 102, LIGHT, K, 1.4)
    txt(64, 107, "1 Zstd", 18, True)
    txt(64, 131, "frame", 18, True)
    txt(64, 161, "B bytes", 17, True, S)
    for rank in range(4):
        y = 83 + 34 * rank
        arrow(123, 116 + rank * 12, 197, y, R, 2.3, False, 8)
        txt(241, y, f"Rank {rank}", 17, True)
        for j in range(8):
            used = j in (rank, 7 - rank)
            bar(289 + 48 * j, y, 48, 26, BLACK if used else ROSE, str(j), not used)
    txt(6, 218, "4 reads × B bytes", 18, True, R, "l")
    txt(674, 218, "Each rank keeps 2 of 8 token ranges", 17, True, S, "r")
    split(237)
    txt(6, 257, f"{batch['traces']} synthetic samples", 18, True, K, "l")
    txt(674, 257, "Aggregate reads across ranks", 17, True, S, "r")
    head(6, 284, "Format", "l")
    head(193, 284, "Stored (GiB)")
    head(386, 284, "Read (GiB)")
    head(537, 284, "vs. stored")
    head(636, 284, "vs. raw")
    for i, (label, row) in enumerate([("Raw CP4/32", raw), ("Zstd CP4", z4), ("Zstd CP32", z32)]):
        y = 311 + 30 * i
        stored, read = row["stored_bytes"], row["read_bytes"]
        color = K if i == 0 else R
        txt(6, y, label, 17, True, K, "l")
        txt(193, y, f"{stored / GIB:.2f}", 17)
        bar(271, y, 125 * read / z32["read_bytes"], 21, BLACK if i == 0 else R)
        txt(477, y, f"{read / GIB:.2f}", 17, True, color, "r")
        txt(537, y, f"{read / stored:.0f}×", 17, True, color)
        txt(636, y, f"{read / raw['read_bytes']:.2f}×", 17, True, color)
    end()


def export():
    d.OUT = ROOT
    for folder in ["svg", "pages", "png", "pdf"]:
        (ROOT / folder).mkdir(exist_ok=True)
    data = json.loads((ROOT / "observations.json").read_text())
    backlog_size(data["batches"][0])
    route(data["route"])
    backlog(data["queue"])
    memory(data["memory"])
    space(data["space"])
    compression()
    cp_reads(data["cp_reads"], data["batches"][1])
    if d.warn:
        for issue in d.warn:
            print(issue)
        raise RuntimeError("Layout warnings")
    d.xml(d.pages, ROOT / "motivation.drawio")
    bundle = ROOT / "motivation.pdf"
    doc = pdf(os.fsencode(bundle), 510, HEIGHT * 0.75)
    for page in d.pages:
        stem = page.get("id")
        path = ROOT / "svg" / (stem + ".svg")
        svg = ET.parse(path).getroot()
        w, h = [int(svg.get(t)) for t in ("width", "height")]
        assert (w, h) == (680, HEIGHT)
        im = load(os.fsencode(path), None)
        assert im
        raster(im, ROOT / "png" / (stem + ".png"), w, h, 3)
        single = ROOT / "pdf" / (stem + ".pdf")
        sheet = pdf(os.fsencode(single), w * 0.75, h * 0.75)
        draw(im, sheet, 0.75)
        dispose(sheet)
        finalize(single)
        size(doc, w * 0.75, h * 0.75)
        draw(im, doc, 0.75)
        unref(im)
    dispose(doc)
    finalize(bundle)
    print(f"{len(d.pages)} motivation figures exported with no layout warnings.")


if __name__ == "__main__":
    export()
