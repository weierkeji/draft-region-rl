"""Matched samples and online runs have different time bases."""

from dense import bar, hatch, head, marker, pair, panel, series, split, tag
from diagram import (
    BLACK,
    GRAY,
    GRID,
    LIGHT,
    ROSE,
    K,
    L,
    N,
    R,
    S,
    W,
    arrow,
    box,
    dot,
    end,
    line,
    rect,
    rule,
    txt,
)

# Batch, raw GB, ordinary GB, sorted GB, reported saving (%), CPU seconds.
MATCHED = [
    ("B", 2.064, 2.012, 1.590, 20.95, 1.314, 4.360),
    ("C", 2.079, 2.027, 1.599, 21.11, 1.333, 4.436),
    ("D", 2.109, 2.054, 1.625, 20.92, 1.352, 4.535),
]


def codec():
    panel(
        "02A-codec-motivation",
        "a",
        "Token-major storage",
        "320 B between L0 rows",
        "The same three IDs occupy different slots. The strip below shows 40 "
        "eight-byte layers per token, with the two L0 rows highlighted.",
        361,
    )
    head(72, 55, "Top 3")
    head(187, 55, "Layer 0")
    head(319, 55, "Layer 1")
    rule(408, 43, 408, 173)
    head(537, 55, "Layer 0 comparison")
    for j, (a, b) in enumerate([("725", "864"), ("257", "648")]):
        y = 89 + j * 65
        txt(72, y, f"t{j}", 19, True)
        series(124, y, a, 42, 32, ROSE)
        series(256, y, b, 42, 32, LIGHT)
    for i in range(3):
        arrow(145 + 42 * i, 105, 145 + 42 * ((i + 2) % 3), 138, R, 2, False, 7)
    for j, (s, n) in enumerate([("Shared IDs", 3), ("Equal slots", 0)]):
        y = 90 + 52 * j
        txt(430, y, s, 18, False, K, "l")
        txt(662, y, f"{n} / 3", 20, True, R if not n else K, "r")
        for i in range(3):
            rect(431 + 76 * i, y + 16, 72, 9, R if n else W, K, 1)
    split(180)
    for j in range(2):
        x = 14 + 328 * j
        txt(x + 160, 199, f"t{j}   /   40 layers × 8 uint8 IDs", 17, True)
        for i in range(40):
            rect(x + 8 * i, 218, 8, 24, R if i == 0 else LIGHT, K if i == 0 else S, 1)
        txt(x + 4, 260, "L0", 17, True, R)
        txt(x + 316, 260, "L39", 17, False, S, "r")
    line([(18, 242), (18, 246), (346, 246), (346, 242)], R, 2)
    txt(178, 262, "320-byte stride", 17, True, R)
    txt(493, 262, "512K → 160 MiB", 17, True)
    split(282)
    txt(6, 302, "Batch C", 18, True, K, "l")
    txt(6, 334, "128 answers", 17, False, S, "l")
    for j, (label, v) in enumerate([("Raw", 2.079), ("Zstd", 2.027)]):
        y = 302 + 32 * j
        txt(221, y, label, 18, True, K, "r")
        bar(236, y, v * 143, 25, GRAY if not j else BLACK, f"{v:.3f} GB", not j)
    txt(672, 302, "−0.052 GB", 18, True, R, "r")
    txt(672, 334, "−2.50%", 18, True, R, "r")
    end()

    panel(
        "02B-codec-design",
        "b",
        "Sort IDs and transpose",
        "8 B between L0 rows",
        "Example with three experts. Sorting preserves the set, but loses slot "
        "order. In the actual top-eight trace each layer row has eight bytes. "
        "The paired markers compare bytes for identical input batches.",
        374,
    )
    for x, s in [
        (47, "Row"),
        (142, "Original"),
        (287, "Sorted"),
        (480, "[L, T, K]"),
        (617, "Frame"),
    ]:
        head(x, 54, s)
    for i, (name, val) in enumerate(
        [("t0 L0", "725"), ("t0 L1", "864"), ("t1 L0", "257"), ("t1 L1", "648")]
    ):
        y = 85 + 34 * i
        co = ROSE if i in [0, 2] else LIGHT
        txt(6, y, name, 17, True, K, "l")
        series(91, y, val, 34, 28, co)
        arrow(193, y, 236, y, K, 1.75)
        series(236, y, sorted(val), 34, 28, co)
        dy = 85 + [0, 70, 31, 101][i]
        line([(338, y), (356, y), (398, dy), (421, dy)], R if i in [0, 2] else S, 2, True)
        series(421, dy, sorted(val), 39, 29, co)
    box(561, 70, 112, 132, "", W, stroke=K)
    rule(562, 135, 672, 135, GRID, 1.25, True)
    for j in range(2):
        y = 100 + 70 * j
        arrow(538, y, 561, y, K, 1.7)
        txt(617, y - 12, f"L{j}", 18, True)
        txt(617, y + 12, "t0 → t1", 17)
    txt(6, 221, "Zstd level 1  /  16 threads", 17, True, K, "l")
    txt(674, 221, "Restore token order, keep IDs sorted", 17, True, S, "r")
    split(240)
    head(6, 260, "Batch", "l")
    head(131, 260, "Raw GB")
    dot(222, 260, 5, S)
    head(237, 260, "Zstd GB", "l")
    marker(395, 260)
    head(410, 260, "Sorted GB", "l", R)
    head(673, 260, "Saved", "r")
    for j, (batch, raw, z, s, pct, *_) in enumerate(MATCHED):
        y = 292 + 32 * j
        txt(30, y, batch, 18, True)
        txt(131, y, f"{raw:.3f}", 18)
        # Numeric axis goes from large (left) to small (right).
        a, b = [307 + 300 * (2.05 - val) for val in (z, s)]
        pair(a, b, y)
        txt(a - 14, y, f"{z:.3f}", 18, False, S, "r")
        txt(b + 14, y, f"{s:.3f}", 18, True, R, "l")
        txt(673, y, f"{pct:.2f}%", 18, True, K, "r")
    end()


def pipeline(prefetch):
    panel(
        "03B-pipeline-design" if prefetch else "03A-pipeline-motivation",
        "b" if prefetch else "a",
        "Two requests in flight" if prefetch else "Serial reads and decoding",
        "4 slots  /  3 requests" if prefetch else "6 slots  /  3 requests",
        "Equal illustrative slots for three plans. The lower section reports "
        + (
            "online wall-time intervals across eight processes."
            if prefetch
            else "summed decode and restoration time on matched inputs."
        ),
        363,
    )
    x, w = 110, 89
    for i in range(7):
        rule(x + i * w, 66, x + i * w, 180, L, 1.2, True)
        txt(x + i * w, 52, i, 17, False, S)
    head(6, 52, "Slot", "l")
    for i, lbl in enumerate(["Read", "Decode", "Ready"]):
        txt(6, 83 + i * 43, lbl, 18, True, K, "l")
    rule(x, 169, x + 6 * w, 169, S)
    for j, name in enumerate("ABC"):
        u = x + (j if prefetch else 2 * j) * w
        bar(u, 83, w, 30, [LIGHT, BLACK, R][j], name, j == 0)
        bar(u + w, 126, w, 30, [LIGHT, BLACK, R][j], name, j == 0)
        arrow(u + w - 12, 98, u + w + 11, 111, S, 1.7, False, 6)
        arrow(u + 2 * w - 13, 141, u + 2 * w, 155, S, 1.7, False, 6)
        dot(u + 2 * w, 169, 14, [LIGHT, BLACK, R][j], K, 1.1)
        txt(u + 2 * w, 169, name, 17, True, W if j else K)
        if not prefetch:
            txt(u + 0.5 * w, 126, "Wait", 17, False, S)
            txt(u + 1.5 * w, 83, "Idle", 17, False, S)
            if j != 2:
                arrow(u + 2 * w - 10, 111, u + 2 * w + 10, 98, S, 1.6, True, 6)
    if prefetch:
        rect(x + w, 64, 2 * w, 81, N, R, 1.7, True)
        tag(x + 5 * w, 83, "2 slots saved", 17, R)
        txt(x + 0.5 * w, 126, "Wait", 17, False, S)
        tag(x + 5 * w, 126, "Serial finish", 17, S)
        arrow(x + 6 * w, 125, x + 6 * w, 169, S, 1.6, True)
    split(192)
    if prefetch:
        txt(6, 212, "Online activity (s)", 18, True, K, "l")
        txt(674, 212, "Union across 8 trainer processes", 17, True, S, "r")
        for x0, s in [
            (33, "Run"),
            (108, "Read"),
            (202, "Decode"),
            (363, "Overlap"),
            (525, "Exposed"),
            (630, "Call"),
        ]:
            head(x0, 241, s)
        for j, (r, d, v, tot) in enumerate(
            [
                (0.767, 0.859, 88.28, 0.880),
                (0.783, 0.856, 90.73, 0.899),
                (0.754, 0.874, 84.93, 0.893),
            ]
        ):
            y = 273 + 34 * j
            for a, t in [(33, "BCD"[j]), (108, f"{r:.3f}"), (202, f"{d:.3f}"), (630, f"{tot:.3f}")]:
                txt(a, y, t, 18, j == 1)
            rect(264, y - 13, 198, 26, LIGHT, K, 1)
            rect(264, y - 13, 198 * v / 100, 26, BLACK, K, 1)
            txt(352, y, f"{d * v / 100:.3f}  ({v:.2f}%)", 17, True, W)
            hatch(264 + 198 * v / 100, y - 13, 198 * (1 - v / 100), 26)
            txt(525, y, f"{d * (1 - v / 100):.3f}", 18, True, R)
    else:
        txt(6, 212, "Summed decode and restore time (s)", 18, True, K, "l")
        txt(674, 212, "128 answers per batch", 17, True, S, "r")
        head(6, 241, "Batch", "l")
        head(198, 241, "Plain Zstd")
        head(452, 241, "Sorted Zstd", "m", R)
        head(673, 241, "Ratio", "r")
        for j, (batch, *_, a, b) in enumerate(MATCHED):
            y = 273 + 34 * j
            txt(34, y, batch, 18, True)
            for xx, v, color, tx in [(95, a, BLACK, 244), (292, b, R, 571)]:
                bar(xx, y, v * 47, 21, color)
                txt(tx, y, f"{v:.3f}", 18, j == 1, K, "r")
            txt(673, y, f"{b / a:.2f}×", 18, True, R, "r")
    end()
