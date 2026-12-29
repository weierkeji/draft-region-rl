"""Draw the motivation figures using the paper's editable figure primitives."""

import csv
import json
import os
import sys
from math import log10
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parents[1] / "prime-rl-methods/prime-rl-r3-figures/src"))
sys.dont_write_bytecode = True

import diagram as d
from dense import bar, head, marker, tag
from diagram import (
    LIGHT,
    K,
    L,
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

# Use green for the primary data, red for costly transfers and yellow for highlights.
TEAL = "#3D7580"
GREEN = "#3B795F"
RED = "#994449"
YELLOW = "#E8CE84"


def backlog_size(batch):
    """Read both the queue cost and the one-batch time from the same model."""
    # Routed layers, choices per token and bytes per expert ID from the model reports.
    models = [
        ("Qwen3.5-35B", 40, 8, 1, GREEN),
        ("Qwen3.5-397B", 60, 10, 2, YELLOW),
        ("Kimi K3", 93 - 1, 16, 2, RED),
    ]
    assert batch["tokens"] == batch["traces"] * 524288 == 2**27
    sizes = [batch["tokens"] * layers * k * width for _, layers, k, width, _ in models]
    assert sizes[0] == batch["r3_bytes"]
    d.start(
        "00-r3-backlog",
        "Projected R³ backlog",
        "For each model the bars give raw routing IDs for staleness limits of "
        "1, 5 and 15. The points show ideal one-batch transfer time on a log "
        "scale. Each batch contains 256 full-length traces of 512K tokens.",
        HEIGHT,
        680,
    )
    head(6, 15, "R³ (GiB)", "l")
    head(181, 15, "Max staleness")
    head(327, 15, "256 × 512K")
    head(438, 15, "Gbps")
    head(674, 15, "One batch (s, log)", "r")
    left, right = 189, 469
    rates = (1, 10, 30, 100)
    for i, (model, payload) in enumerate(zip(models, sizes, strict=True)):
        name, layers, k, width, fill = model
        color = K if fill == YELLOW else fill
        y = 92 + 121 * i
        txt(327, y - 25, name, 18, True, color)
        txt(327, y + 1, f"{layers} × {k} × {width} B", 16, False, S)
        txt(327, y + 27, f"{layers * k * width:,} B/token", 17, True, color)
        rule(left, y - 47, left, y + 47, S, 1.35)
        for lag, dy in zip((1, 5, 15), (-34, 0, 34), strict=True):
            gib = payload * lag / GIB
            w = 181 * gib / (15 * sizes[-1] / GIB)
            rect(left - w, y + dy - 12.5, w, 25, fill, K if fill == YELLOW else d.N, 1)
            if w > 66:
                txt(left - w + 8, y + dy, f"{gib:,.0f}", 17, True, K if fill == YELLOW else W, "l")
            else:
                txt(left - w - 7, y + dy, f"{gib:,.0f}", 17, True, color, "r")
            txt(211, y + dy, lag, 17, True, K)
        pts = []
        for j, rate in enumerate(rates):
            t = payload * 8 / (rate * 1e9)
            cy = y - 39 + j * 26
            x = right + 34 * log10(t)
            txt(453, cy, rate, 16, True, S, "r")
            txt(x + 10, cy, f"{t:,.1f}", 17, True, color, "l")
            pts.append((x, cy))
        line(pts, color, 2.1)
        for x, cy in pts:
            dot(x, cy, 5, fill, color, 1.25)
    end()


def rack(x, y, fill):
    """Three editable server trays, centered at the site's position."""
    edge = K
    ink = W if fill in (TEAL, GREEN, K) else edge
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
    """Attach the measured cost of each hop to that edge of the site triangle."""
    waves = data["waves"]
    stage = sum(w["stage_s"] for w in waves)
    read = sum(w["read_s"] for w in waves)
    total = stage + read
    payload = sum(w["bytes"] for w in waves) / GIB
    free = data["free_gib"]
    links = data["links_mib_s_ms"]
    d.start(
        "01-write-detour",
        "Write detour",
        "Fast writes to Slow, which has a faster incoming link. The long read "
        "to the trainer accounts for 92% of elapsed time. The dashed direct "
        "link is available but unused. Only the two-hop path is timed.",
        HEIGHT,
        680,
    )
    # Fast–Slow is the shortest link. Slow is furthest from the trainer.
    rack(51, 89, YELLOW)
    rack(258, 304, GREEN)
    rack(622, 149, K)
    arrow(238, 291, 71, 102, GREEN, 3.1, False, 11)
    arrow(71, 76, 602, 136, RED, 4.1, False, 13)
    arrow(278, 304, 602, 162, TEAL, 2.25, True, 11)
    txt(51, 21, "Slow", 21, True)
    txt(6, 47, f"{free} GiB free", 17, True, S, "l")
    txt(622, 83, "Trainer", 21, True)
    txt(674, 108, f"{free} GiB free", 17, True, S, "r")
    txt(258, 344, "Fast", 21, True)
    txt(258, 369, "Producer", 17, True, S)
    # Both labels on the slow link refer to the read stage.
    bw, delay = links["slow-train"]
    txt(370, 25, f"Read + CRC32   {read:.2f} s  ({read / total:.1%})", 20, True, RED)
    txt(370, 56, f"{payload:.2f} GiB  ·  {bw} MiB/s  ·  {delay} ms", 18, True, K)
    bw, delay = links["fast-slow"]
    txt(6, 219, "Write + stage", 18, True, K, "l")
    txt(6, 253, f"{stage:.2f} s", 21, True, GREEN, "l")
    txt(6, 282, f"{bw:,} MiB/s · {delay} ms", 17, True, K, "l")
    txt(6, 309, f"{payload:.2f} GiB", 17, True, S, "l")
    bw, delay = links["fast-train"]
    txt(552, 258, "Direct to trainer RAM", 18, True, TEAL)
    txt(552, 286, f"{bw:,} MiB/s · {delay} ms", 17, True, S)
    txt(327, 168, "Via Slow", 18, True, S)
    txt(327, 198, f"{total:.2f} s", 26, True, RED)
    txt(327, 227, f"{2 * payload:.2f} GiB", 18, True)
    txt(330, 337, f"{len(waves)} waves × 64 traces", 18, True, K, "l")
    txt(330, 365, f"{payload / len(waves):.2f} GiB per wave", 17, True, S, "l")
    end()


def axes(left, top, right, bottom, ticks, grid=(64, 128, 192, 256)):
    """Shared axes for measured read progress. Labels follow observations."""

    def xy(t, n):
        return left + t * (right - left) / ticks[-1], bottom - n * (bottom - top) / 256

    for n in (0, 64, 128, 192, 256):
        _, y = xy(0, n)
        rule(left - 5, y, left, y, S, 1.4)
        if n in grid:
            rule(left, y, right, y, L, 0.75, True)
        txt(left - 10, y, n, 16, False, S, "r")
    for t in ticks:
        x, y = xy(t, 0)
        rule(x, y, x, y + 5, S, 1.3)
        txt(x, y + 18, t, 16, False, S)
    line([(left, top), (left, bottom), (right, bottom)], K, 1.6)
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
    d.start(
        "02-queue-depth",
        "Time to verify the next batch",
        "Every step is a verified sample. With five batches queued, 154 are "
        "local and 102 reside on Slow. With six queued, 128 reside at each site. "
        "The intervals from the last local verification to completion are marked.",
        HEIGHT,
        680,
    )
    txt(6, 14, "Verified traces", 18, True, K, "l")
    txt(
        674,
        14,
        f"Local RAM   {rows[0]['local_gib']:.1f} GiB · {rows[0]['local_slots']} slots",
        17,
        True,
        S,
        "r",
    )
    xy = axes(49, 63, 654, 328, [0, 30, 60, 90, 120, 150, 180], (128, 192, 256))
    txt(351, 374, "Time to read the next batch (s)", 17, True, S)
    for i, r in enumerate(rows):
        color = RED if i else GREEN
        count = len(r["ready_ms"]) - r["slow"]
        cdf(xy, r, color, bool(i), (1,))
        x, y = xy(r["last_local_s"], count)
        u, v = xy(r["read_s"], 256)
        if i:
            line([(x, y), (x + 22, y + 28), (x + 39, y + 28)], color, 1.55)
            marker(x, y, color, 8)
            marker(x, y, YELLOW, 5.5)
            txt(x + 46, y + 28, f"{count} local in {r['last_local_s']:.2f} s", 17, True, K, "l")
            line([(u, v + 8), (u, v + 47), (u - 16, v + 47)], color, 1.6)
            txt(u - 22, v + 47, f"{r['read_s']:.2f} s", 18, True, color, "r")
        else:
            line([(x, y), (x, y - 69), (x + 15, y - 69)], color, 1.55)
            dot(x, y, 5.5, YELLOW, color, 1.75)
            txt(x + 22, y - 69, f"{count} local in {r['last_local_s']:.2f} s", 17, True, K, "l")
            txt(u, v - 20, f"{r['read_s']:.2f} s", 18, True, color)
        # Place the queue and its remote share at a measured point on the curve.
        j = 216 if i else 208
        x, y = xy(r["ready_ms"][j - 1] / 1000, j)
        tx, ty = (396, 185) if i else (241, 54)
        line([(x, y), (x, ty + (-16 if i else 17))], color, 1.55)
        if i:
            marker(x, y, color, 5.5)
        else:
            dot(x, y, 5, color, W)
        tag(tx, ty, f"{r['batches']} batches · {r['queue_gib']:.2f} GiB", 18, color)
        # Drop lines tie each measured waiting span to the completion time.
        by = 300 if i else 259
        rule(u, v + 6 if not i else v + 57, u, by + 4, color, 1, True)
        left = xy(r["last_local_s"], count)[0]
        rule(left, by - 5, left, by + 5, color, 1.6)
        arrow(left, by, u, by, color, 1.5, False, 8)
        wait = r["read_s"] - r["last_local_s"]
        tag(
            (left + u) / 2,
            by,
            f"{r['slow']} on Slow    +{wait:.2f} s   ({wait / r['read_s']:.1%})",
            17,
            color,
        )
    end()


def memory(r):
    read = r["read_s"]
    bw, ms = r["slow_mib_s_ms"]
    n = len(r["ready_ms"])
    d.start(
        "03-remote-readback",
        "Remote readback from Slow RAM",
        "The staircase follows the measured read from Slow RAM to the trainer. "
        "Each step marks one CRC32 verification. Only the trainer has access "
        "to the illustrated GPFS copy. GPFS operations are outside this timer.",
        HEIGHT,
        680,
    )
    txt(6, 14, "Verified traces", 18, True, K, "l")
    xy = axes(48, 72, 628, 328, [0, 60, 120, 180, 240, 300, 360])
    txt(340, 374, "Remote read and CRC32 verification (s)", 17, True, S)
    cdf(xy, r, GREEN, True, (1 / n, 0.25, 0.5, 0.75, 1))
    rack(100, 199, YELLOW)
    txt(131, 186, "Slow RAM", 19, True, K, "l")
    txt(131, 213, f"{r['bytes'] / GIB:.2f} GiB", 17, True, S, "l")
    x, y = xy(r["ready_ms"][0] / 1000, 1)
    line([(100, 218), (x, 260), (x, y - 7)], S, 1.6, True)
    txt(174, 313, f"1st · {r['ready_ms'][0] / 1000:.2f} s", 16, True, GREEN)
    txt(88, 52, f"Link cap   {bw} MiB/s · {ms} ms", 18, True, RED, "l")
    txt(88, 97, f"{r['bytes'] / MIB / read:.2f} MiB/s", 22, True, GREEN, "l")
    txt(88, 121, "Measured read rate", 16, True, S, "l")
    # The rack terminates the observed trace. Only this rack has a disk link.
    u, v = xy(read, n)
    rack(u, 25, K)
    rule(u, 44, u, v - 5, GREEN, 2)
    txt(u - 34, 14, "Trainer · RAM full", 19, True, K, "r")
    txt(u - 34, 42, f"{read:.2f} s", 20, True, RED, "r")
    line([(u + 20, 25), (665, 25), (665, 286), (621, 286)], S, 1.65, False, True)
    disk(600, 286)
    txt(564, 283, "Trainer-only GPFS", 18, True, GREEN, "r")
    txt(564, 307, f"{n} saved objects", 17, False, S, "r")
    for count in (64, 128, 192):
        t = r["ready_ms"][count - 1] / 1000
        x, y = xy(t, count)
        tag(x + 54, y + 22, f"{t:.2f} s", 17, GREEN)
    end()


def space(data):
    """Two quota pairs on the actual memory pools and the baseline on its link."""
    rows = data["cases"]
    extra = rows[0]["slow_bytes"] / MIB / 256
    gaps = {
        cap - used
        for case in rows
        for cap, used in zip(case["capacity_mib"], case["resident_mib"], strict=True)
    }
    (gap,) = gaps
    assert gap < extra and all(row["slow_bytes"] == rows[0]["slow_bytes"] for row in rows)
    links = data["links_mib_s_ms"]
    d.start(
        "05-stranded-space",
        "Fragmented free space",
        "Slow supplies the original traces. The central path is the baseline. "
        "The bars at Fast and Local show the faster measured placement in each "
        "pair. Their first rows belong together, as do their second rows. "
        "Yellow marks the tail, green the routing IDs and white the remaining quota.",
        HEIGHT,
        680,
    )
    rack(45, 192, YELLOW)
    rack(247, 94, GREEN)
    rack(403, 290, TEAL)
    rack(624, 180, K)
    txt(45, 154, "Slow", 20, True)
    txt(278, 92, "Fast", 20, True, K, "l")
    txt(372, 293, "Local", 20, True, K, "r")
    txt(628, 142, "Trainer", 20, True)
    txt(6, 235, f"{data['slow_free_bytes'] / GIB:.2f} GiB free", 16, True, K, "l")
    for src, dst, key, x, y in [
        ((65, 179), (227, 107), "slow-fast", 108, 85),
        ((267, 107), (604, 167), "fast-train", 483, 97),
        ((65, 205), (383, 277), "slow-local", 206, 277),
        ((423, 277), (604, 193), "local-train", 581, 268),
    ]:
        bw, delay = links[key]
        arrow(*src, *dst, S, 2, False, 9)
        txt(x, y, f"{bw:,} MiB/s", 17, True, S)
        txt(x, y + 22, f"{delay} ms", 16, False, S)
    bw, delay = links["slow-train"]
    arrow(65, 192, 604, 180, RED, 3, False, 10)
    label = f"Baseline   {bw:,} MiB/s · {delay} ms"
    tag(333, 187, label, 17, RED)
    txt(321, 155, f"{gap:g} MiB free < {extra:.2f} MiB tail", 18, True)
    txt(333, 217, f"{rows[0]['slow_bytes'] / GIB:.2f} GiB from Slow", 18, True, RED)
    # Both pools use one length scale. The tail is part of the read.
    for site, x, y in [("Fast", 151, 17), ("Local", 151, 337)]:
        index = int(site == "Fast")
        for i, row in enumerate(rows):
            cap = row["capacity_mib"][index]
            used = row["best_read_bytes"][index] / MIB / 256
            tail = extra if row["tail_site"] == site.lower() else 0
            r3 = used - tail
            scale = 3.65
            cy = y + 34 * i
            txt(x - 10, cy, f"{cap} MiB", 17, True, K, "r")
            bar(x, cy, scale * r3, 27, GREEN, f"{r3:g} MiB R³")
            if tail:
                bar(x + scale * r3, cy, scale * tail, 27, YELLOW, f"{tail:.2f}", True)
            bar(x + scale * used, cy, scale * (cap - used), 27, W)
            txt(x + scale * cap + 10, cy, f"{cap - used:.2f} free", 17, True, GREEN, "l")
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
    d.start(
        "08-r3-compression",
        "R³ compression by layout",
        "Each bar stacks the same Qwen3.6 batches B, C and D. Each segment "
        "shows GB for 128 responses. Yellow marks the bytes saved within "
        "one Zstd level. Labels at the ends give totals and compression ratios.",
        HEIGHT,
        680,
    )
    left, width = 110, 377
    scale = width / raw
    txt(6, 15, "Qwen3.6-35B-A3B", 18, True, K, "l")
    txt(674, 15, "3 batches × 128 responses", 17, True, S, "r")
    for y, key, color in [
        (66, "raw", LIGHT),
        (144, (1, codecs[0]), RED),
        (208, (1, codecs[1]), GREEN),
        (289, (9, codecs[0]), RED),
        (353, (9, codecs[1]), GREEN),
    ]:
        is_raw = key == "raw"
        ink = K if is_raw else color
        if is_raw:
            txt(6, y, "Raw IDs", 18, True, K, "l")
        else:
            txt(6, y - 11, f"Zstd {key[0]}", 17, True, ink, "l")
            txt(6, y + 11, "Original" if key[1] == codecs[0] else "Reordered", 16, False, ink, "l")
        x = left
        for group in sorted(batches):
            batch = batches[group]
            value = batch[key]
            width_g = value * scale
            fg = K if is_raw else W
            rect(x, y - 24, width_g, 48, color, K if is_raw else W, 1.3)
            label = f"{value / 1e9:.3f}"
            txt(x + width_g / 2, y, label, 17, True, fg)
            x += width_g
        tot = totals[key]
        if not is_raw and key[1] == codecs[1]:
            original = totals[key[0], codecs[0]]
            saving = (original - tot) * scale
            rect(x, y - 24, saving, 48, YELLOW, W, 1.3)
            txt(x + saving / 2, y, f"−{1 - tot / original:.1%}", 16, True)
            x += saving
        ratio = "" if is_raw else f"  ·  {raw / tot:.2f}×"
        txt(x + 10, y - 11, f"{tot / 1e9:.3f} GB{ratio}", 17, True, ink, "l")
        txt(x + 10, y + 12, f"{tot / tokens:.1f} B/token", 16, False, S, "l")
    end()


def cp_reads(rows, batch):
    """Every painted row is one independent reader of the same sample."""
    runs = {(r["cp"], r["codec"]): r for r in rows}
    raw, other = runs[4, "raw"], runs[32, "raw"]
    z4, z32 = runs[4, "zstd"], runs[32, "zstd"]
    assert raw["read_bytes"] == other["read_bytes"] == batch["r3_bytes"]
    assert z4["stored_bytes"] == z32["stored_bytes"]
    d.start(
        "09-cp-reads",
        "Whole-sample reads",
        "Branches follow raw range reads or one Zstd frame per sample. Every row "
        "is one rank, with two dark token ranges kept after decoding. Each of "
        "512 samples is read in full four or 32 times. Totals count all ranks.",
        HEIGHT,
        680,
    )
    txt(78, 15, "Raw R³", 18, True)
    txt(78, 41, f"{raw['stored_bytes'] / GIB:.2f} GiB", 19, True)
    arrow(148, 33, 535, 33, K, 2.35, False, 9)
    txt(342, 13, f"{batch['traces']} samples · CP4 or CP32", 17, True)
    txt(342, 49, "Only the assigned ranges", 16, True, S)
    txt(607, 15, f"{raw['read_bytes'] / GIB:.2f} GiB", 19, True)
    txt(607, 41, "1× raw", 17, True, S)
    arrow(78, 58, 78, 147, S, 2.1, False, 9)
    tag(78, 100, f"Zstd  {raw['stored_bytes'] / z4['stored_bytes']:.2f}×", 17, S)
    txt(78, 169, f"{z4['stored_bytes'] / GIB:.2f} GiB", 19, True, GREEN)
    txt(78, 196, "1 frame per", 17, True, S)
    txt(78, 218, "sample", 17, True, S)
    for index, (label, color) in enumerate([("Kept", GREEN), ("Discarded", YELLOW)]):
        y = 315 + index * 31
        rect(7, y - 9, 23, 18, color, K, 1)
        txt(39, y, label, 16, True, K, "l")
    for r, y0 in [(z4, 104), (z32, 265)]:
        cp = r["cp"]
        x0, width, height = 235, 260, 114
        pitch = height / cp
        cell = width / (2 * cp)
        mid = y0 + height / 2
        arrow(146, 184 if cp == 4 else 209, 187, mid, GREEN, 2.1, False, 8)
        txt(226, y0 - 18, "Rank", 16, True, S, "r")
        txt(365, y0 - 18, f"CP{cp}   ·   2 of {2 * cp} ranges", 17, True)
        for rank in range(cp):
            y = y0 + (rank + 0.5) * pitch
            if cp == 4 or rank in (0, 15, 31):
                txt(x0 - 9, y, rank, 16, True, K, "r")
            if cp == 4:
                for part in range(2 * cp):
                    keep = part in (rank, 2 * cp - 1 - rank)
                    bar(
                        x0 + cell * part,
                        y,
                        cell,
                        pitch - 4,
                        GREEN if keep else YELLOW,
                        str(part),
                        not keep,
                    )
            else:
                top = y0 + pitch * rank
                rect(x0, top, width, pitch - 0.55, YELLOW, d.N)
                rect(x0 + cell * rank, top, cell, pitch, GREEN, d.N)
                rect(x0 + width - cell * (rank + 1), top, cell, pitch, GREEN, d.N)
        if cp == 32:
            rect(x0, y0, width, height, d.N, S, 1)
        line([(501, y0 + 2), (508, y0 + 2), (508, y0 + height - 2), (501, y0 + height - 2)], S, 1.4)
        arrow(508, mid, 536, mid, RED, 2.2)
        txt(607, mid - 26, f"{cp}× stored", 17, True, S)
        txt(607, mid, f"{r['read_bytes'] / GIB:.2f} GiB", 19, True, RED)
        txt(607, mid + 26, f"{r['read_bytes'] / raw['read_bytes']:.2f}× raw", 17, True)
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
