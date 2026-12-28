"""Bidirectional transport, measured links and modeled delivery schedules."""

from dense import bar, hatch, head, marker, panel, split, tag
from diagram import (
    BLACK,
    GRAY,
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


def storage(split_blocks):
    block = 48 if split_blocks else 96
    panel(
        "05B-storage-design" if split_blocks else "05A-storage-motivation",
        "b" if split_blocks else "a",
        "Two parallel 48 MiB blocks" if split_blocks else "One 96 MiB field",
        "122 ms  /  −84.2%" if split_blocks else "770 ms via relay C",
        "The Master checks relay space and reserves the selected path. "
        "The source retains all 96 MiB. Each relay hop has 1 ms latency. "
        "Arrival times assume independent links and empty queues.",
        382,
    )
    txt(6, 55, "Writer", 18, True, K, "l")
    txt(674, 55, "Reader", 18, True, K, "r")
    box(227, 41, 226, 29, "Mooncake Master", LIGHT, 18)
    arrow(79, 55, 227, 55, S, 1.6, True)
    arrow(593, 55, 453, 55, S, 1.6, True)
    tag(152, 55, "2 × 48" if split_blocks else "1 × 96", 17, S)
    tag(522, 55, "Reserve", 17, S)
    for x, name in [(6, "Source S"), (566, "Trainer T")]:
        box(x, 113, 108, 116, "", W, stroke=K)
        txt(x + 54, 131, name, 18, True)
        if split_blocks:
            for j in range(2):
                bar(x + 6, 163 + 30 * j, 96, 27, [BLACK, R][j], "48 MiB")
        else:
            bar(x + 6, 178, 96, 56, BLACK, "96 MiB")
        txt(x + 54, 218, "Retain" if x == 6 else "Scratch", 17, False, S)
    for x, name in [(185, "Pool"), (270, "Free MiB"), (380, "MiB/s"), (476, "State")]:
        head(x, 93, name)
    for i, (pool, cap, rate) in enumerate([("A", 48, 1000), ("B", 48, 800), ("C", 96, 250)]):
        y = 125 + 43 * i
        selected = (i < 2) == split_blocks
        c = (R if i else BLACK) if selected else S
        rect(159, y - 18, 361, 36, ROSE if selected else W, c, 1.45, not selected)
        txt(185, y, pool, 19, True, c)
        txt(270, y, cap, 18, selected)
        txt(380, y, f"{rate:,}", 18, selected)
        txt(476, y, "Stage" if selected else ("Idle" if cap >= block else "No fit"), 17, True, c)
        port = 163 + 30 * i if split_blocks else 178
        if selected:
            line([(114, port), (134 + 7 * i, port), (134 + 7 * i, y), (159, y)], c, 2, True)
            line([(520, y), (546 - 7 * i, y), (546 - 7 * i, port), (566, port)], c, 2, True)
    if split_blocks:
        txt(6, 250, "A and B start together", 17, True, K, "l")
        txt(674, 250, "Direct   488 ms per 48 MiB block", 17, False, S, "r")
    else:
        txt(6, 250, "A and B each lack 48 MiB", 17, True, S, "l")
        txt(674, 250, "Direct   100 MiB/s + 8 ms", 17, False, S, "r")
    split(269)
    txt(
        6,
        288,
        "Modeled time   0–122 ms" if split_blocks else "Modeled time   0–968 ms",
        18,
        True,
        K,
        "l",
    )
    txt(674, 288, "1 ms per relay hop   /   empty queues", 17, True, S, "r")
    rows = (
        [("Via A", 49, 2), ("Via B", 61, 2)]
        if split_blocks
        else [("Direct", 968, 1), ("Via C", 385, 2)]
    )
    scale = 453 / max(d * k for _, d, k in rows)
    for j, (label, d, n) in enumerate(rows):
        y = 321 + 36 * j
        txt(6, y, label, 18, True, K, "l")
        for i in range(n):
            bar(
                100 + i * d * scale, y, d * scale, 28, [LIGHT, R if j else BLACK][i], str(d), i == 0
            )
        txt(674, y, f"{n * d} ms", 19, True, R if j else K, "r")
    end()


def route_map():
    panel(
        "06A-routing-motivation",
        "a",
        "Route cost by payload size",
        "slow → train",
        "Directed link labels are bandwidth and latency. Delivery times "
        "include two serializations for each relay route. Each bar pair is "
        "normalized to the direct time for that size.",
        361,
    )
    txt(6, 54, "Measured links", 18, True, K, "l")
    txt(674, 54, "Bandwidth (Gbit/s)  /  Delay (ms)", 17, True, S, "r")
    for x, s in [(6, "slow"), (571, "train")]:
        box(x, 120, 103, 46, s, LIGHT if x == 6 else K, 19, True, K if x == 6 else W, K)
    for i, (name, left, right) in enumerate(
        [
            ("local", "9.990 / 42.109", "320.015 / 0.033"),
            ("fast", "9.992 / 43.260", "28.728 / 0.620"),
        ]
    ):
        y = 91 + 104 * i
        a = 120 if i == 0 else 166
        c = R if i == 0 else S
        box(286, y - 18, 108, 36, name, ROSE if not i else W, 18, True, c, c, 1.7)
        line([(57, a), (57, y), (286, y)], c, 2.2, True)
        line([(394, y), (622, y), (622, a)], c, 2.2, True)
        tag(171, y, left, 17, c)
        tag(508, y, right, 17, c)
    arrow(109, 143, 571, 143, K, 1.8, True)
    tag(340, 143, "Direct   0.992 / 43.102", 18)
    split(225)
    rule(340, 237, 340, 351)
    for j, (name, d, v) in enumerate([("8 KiB", 43.168, 42.149), ("256 MiB", 2207.904, 263.816)]):
        x = 6 + 342 * j
        txt(x, 247, name, 18, True, K, "l")
        txt(x + 326, 247, f"{d / v:.2f}× faster", 18, True, R, "r")
        for i, (label, val) in enumerate([("Direct", d), ("Local", v)]):
            y = 281 + 31 * i
            txt(x, y, label, 17, True, K, "l")
            bar(x + 68, y, 116 * val / d, 20, R if i else GRAY)
            txt(x + 326, y, f"{val:,.3f} ms", 17, True, R if i else K, "r")
        rule(x + 184, 265, x + 184, 327, S, 1.2, True)
        txt(x + 163, 343, f"Save {d - v:,.3f} ms", 18, True, R)
    end()


def dijkstra():
    panel(
        "06B-routing-design",
        "b",
        "FIFO routing for 256 MiB",
        "Switch at 69.8 ms",
        "A block starts when it arrives and its link is free. Adding 100 ms "
        "to the local path makes fast the earlier route by 30.2 ms. Values "
        "on this page are rounded to tenths of a millisecond.",
        371,
    )
    txt(6, 55, "Arrival time (ms)", 18, True, K, "l")
    txt(674, 55, "Start = max(arrival, link free)", 17, True, S, "r")
    head(6, 86, "Route", "l")
    for x, s in [(178, "Hop 1"), (294, "Hop 2"), (409, "Queue"), (537, "Total"), (625, "Order")]:
        head(x, 86, s)
    for i, (name, l, r, q, place) in enumerate(
        [("local", 257.1, 6.7, 100, 2), ("fast", 258.2, 75.4, 0, 1), ("direct", 2207.9, 0, 0, 3)]
    ):
        y = 116 + 30 * i
        if i == 1:
            rect(6, y - 14, 668, 28, ROSE, N)
        txt(10, y, name, 18, True, R if i == 1 else K, "l")
        for x, v in [
            (178, f"{l:,.1f}"),
            (294, f"{r:.1f}" if r else "—"),
            (409, f"+{q}"),
            (537, f"{l + r + q:,.1f}"),
            (625, place),
        ]:
            txt(x, y, v, 18, i == 1 or x == 537, R if i == 1 else K)
    split(198)
    rule(319, 207, 319, 362)
    txt(6, 220, "100 ms queue on local", 18, True, K, "l")
    for j, (name, val) in enumerate([("local", 263.8), ("fast", 333.6)]):
        y = 259 + 41 * j
        txt(6, y, name, 17, True, K, "l")
        bar(67, y, val * 0.65, 28, R if j else BLACK, f"{val:.1f}")
        if j == 0:
            hatch(67 + val * 0.65, y - 14, 65, 28)
            tag(271, y, "+100", 16, R)
    txt(153, 339, "fast wins by 30.2 ms", 18, True, R)
    x0, y0 = 404, 318

    def pos(q):
        return x0 + 2.4 * q, y0 - 0.78 * q

    for q in [0, 69.8, 100]:
        x, y = pos(q)
        rule(x0, y, 671, y, L, 1.2, True)
        rule(x, y, x, y0, L, 1.2, True)
        txt(393, y, f"{263.8 + q:.1f}", 16, False, S, "r")
        txt(x, 336, f"{q:g}", 16, q == 69.8, R if q == 69.8 else S)
    rule(x0, y0, x0, 222, K, 1.4)
    rule(x0, y0, 671, y0, K, 1.4)
    line([pos(0), pos(110)], K, 2.4)
    rule(x0, pos(69.8)[1], 671, pos(69.8)[1], R, 2.5, True)
    marker(*pos(69.8), R, 7)
    dot(*pos(100), 4.5, K)
    tag(457, 249, "fast", 17, R)
    txt(609, 295, "local", 17, True)
    arrow(591, 284, 540, 275, S, 1.35, False, 6)
    txt(504, 212, "Arrival (ms)", 17, True, K)
    txt(497, 358, "Extra queue on local (ms)", 17, True, S)
    end()


def bottlenecks():
    panel(
        "07A-broadcast-motivation",
        "a",
        "Port and memory limits",
        "433.6 MiB per copy",
        "Direct sends serialize on one transmit port. Two concurrent chunks "
        "would exceed a 64 MiB relay budget by 48 MiB. The bottom row shows "
        "the feasible release and reuse order.",
        376,
    )
    txt(6, 55, "One transmit port", 18, True, K, "l")
    txt(674, 55, "Three sends   /   1,300.8 MiB total", 17, True, R, "r")
    box(6, 95, 91, 38, "train", K, 18, True, W, K)
    arrow(97, 114, 127, 114, K)
    box(127, 95, 62, 38, "TX", LIGHT)
    for i, name in enumerate(["local", "fast", "slow"]):
        y = 82 + 32 * i
        line([(189, 114), (214, 114), (214, y), (236, y)], S, 1.8, True)
        box(236, y - 14, 78, 28, name, W, 17)
        x = 351 + 107 * i
        txt(x + 53, 94, name, 17, True, S)
        bar(x, 129, 107, 32, [LIGHT, BLACK, R][i], "433.6", i == 0)
    dot(214, 114, 3, S)
    rule(333, 74, 333, 159)
    split(175)
    txt(6, 196, "64 MiB relay buffer", 18, True, K, "l")
    txt(674, 196, "112 MiB total   /   48 MiB over budget", 17, True, R, "r")
    for i, name in enumerate(["Hold 0", "Receive 1"]):
        y = 232 + 38 * i
        txt(6, y, name, 17, True, K, "l")
        bar(122 + 175 * i, y, 267, 29, LIGHT)
        txt(209 + 268 * i, y, "56 MiB", 17, True)
        hatch(297, y - 14.5, 92, 29)
    rect(293, 214, 100, 74, N, R, 1.5, True)
    txt(674, 233, "Conflict", 18, True, R, "r")
    arrow(577, 233, 397, 233, R, 1.45)
    split(301)
    head(6, 325, "Feasible", "l")
    bar(122, 325, 267, 30, BLACK, "Forward chunk 0")
    bar(389, 325, 284, 30, R, "Receive chunk 1")
    rule(389, 303, 389, 346, R, 1.7, True)
    txt(6, 359, "Release before reuse", 17, True, K, "l")
    txt(674, 359, "56 MiB peak   /   8 MiB free", 17, True, S, "r")
    end()


def trees():
    panel(
        "07B-broadcast-design",
        "b",
        "CP-SAT broadcast trees",
        "56 MiB per full chunk",
        "Chunk 0 reaches slow through local. Chunk 1 reaches slow through "
        "fast. The timeline shows order only. The simulated update and the "
        "three-run TCP medians have separate baselines.",
        400,
    )
    for j in range(2):
        x = 6 + j * 211
        head(x + 95, 55, "Chunk " + str(j))
        for dx, dy, nm in [
            (0, 76, "train"),
            (110, 76, "local"),
            (0, 143, "fast"),
            (110, 143, "slow"),
        ]:
            box(
                x + dx,
                dy,
                80,
                31,
                nm,
                {"train": K, "slow": ROSE}.get(nm, W),
                17,
                True,
                {"train": W, "slow": R}.get(nm, K),
                R if nm == "slow" else K,
            )
        arrow(x + 80, 91, x + 110, 91)
        if j == 0:
            arrow(x + 150, 107, x + 150, 143, R, 2.3)
            arrow(x + 110, 158, x + 80, 158)
        else:
            arrow(x + 40, 107, x + 40, 143)
            arrow(x + 80, 158, x + 110, 158, R, 2.3)
    rule(206, 44, 206, 178)
    rule(421, 44, 421, 178)
    head(554, 55, "Peak / budget (MiB)")
    for i, (name, peak, budget) in enumerate(
        [("train", 112, 128), ("local", 56, 96), ("fast", 112, 128), ("slow", 56, 64)]
    ):
        y = 86 + 26 * i
        txt(432, y, name, 17, True, K, "l")
        rect(493, y - 8, budget * 0.56, 16, W, K)
        rect(493, y - 8, peak * 0.56, 16, R if i == 3 else S, K, 1)
        txt(674, y, f"{peak} / {budget}", 17, i == 3, R if i == 3 else K, "r")
    txt(6, 199, "slow buffer", 18, True, K, "l")
    txt(674, 199, "Release and reuse at 109.327 ms", 17, True, R, "r")
    bar(6, 231, 333, 32, BLACK, "Hold 0 until fast receives it")
    bar(339, 231, 335, 32, R, "Receive 1 from fast")
    marker(339, 215, R, 5)
    split(261)
    for a, s in [(6, "433.6 MiB"), (277, "Simulation (ms)"), (555, "TCP median (s)")]:
        head(a, 282, s, "l" if a == 6 else "m")
    for i, (nm, a, b) in enumerate(
        [("Direct", 4021.173, 7.987), ("Fixed tree", 549.672, 4.132), ("CP-SAT", 451.616, 4.059)]
    ):
        y = 311 + 32 * i
        txt(6, y, nm, 18, True, R if i == 2 else K, "l")
        for x, tx, val, base in [(129, 403, a, 4021.173), (438, 674, b, 7.987)]:
            bar(x, y, 139 * val / base, 19, [GRAY, BLACK, R][i])
            txt(tx, y, f"{val:,.3f}", 18, i == 2, R if i == 2 else K, "r")
    end()
