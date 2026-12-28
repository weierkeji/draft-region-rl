"""Compute the rank/frame incidence graph and all chart labels from intervals."""

import itertools

from dense import bar, hatch, head, marker, panel, split, tag
from diagram import (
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


def packed(n=4, m=8, length=128, pre=4, post=0):
    total = pre + length + post
    assert total % n == 0 and length % m == 0
    boundaries = [i * total // n - pre for i in range(n + 1)]
    cuts = [v for v in boundaries if 0 < v < length]

    def clip(v):
        return max(0, min(v, length))

    ranks = [(clip(u), clip(v)) for u, v in itertools.pairwise(boundaries)]
    frames = [(i * length // m, (i + 1) * length // m) for i in range(m)]
    own = [[j for j, (a, b) in enumerate(frames) if max(a, u) < min(b, v)] for u, v in ranks]
    hits = [sum(j in fs for fs in own) for j in range(m)]
    assert sum(hits) == m + sum(c % (length // m) != 0 for c in cuts)
    assert sum(b - a for a, b in ranks) == length
    return cuts, frames, ranks, own, hits


def cp(m):
    cuts, frames, ranks, own, hits = packed(m=m)
    width = 128 // m
    total = sum(hits) * width
    extra = total - 128
    panel(
        "04A-cp-motivation" if m == 4 else "04B-cp-design",
        "a" if m == 4 else "b",
        f"CP4 with {m} frames of {width} rows",
        f"{total} decoded  /  +{extra} rows",
        "Four tokens precede a 128-token target. Arrows connect each "
        "whole frame to each rank fetching it. Hatching is proportional "
        "to the part discarded by that rank.",
        369,
    )
    x, w = 84, 576
    fw = w / m
    for y, s in [
        (55, "Cut"),
        (86, "Rank"),
        (144, "Frame"),
        (228, "Fetch"),
        (277, "Rank"),
        (305, "Rows"),
    ]:
        head(6, y, s, "l")
    for i, (a, b) in enumerate(ranks):
        box(
            x + w * a / 128,
            70,
            w * (b - a) / 128,
            32,
            f"r{i}  [{a}, {b})",
            LIGHT if i % 2 == 0 else W,
            17,
        )
    for c in [0] + cuts + [128]:
        u = x + w * c / 128
        txt(u, 55, c, 17, True, R if c in cuts else S)
        if c in cuts:
            rule(u, 102, u, 125, R, 2.1)
            dot(u, 125, 3.5, R)
    for i, t in enumerate(hits):
        col = R if t == 2 else S
        box(x + i * fw, 125, fw, 38, f"F{i}", ROSE if t == 2 else W, 18, True, col, col)
    # The bottom row groups requests by rank. Hatching is local to each tile.
    for j, fs in enumerate(own):
        left = x + j * w / 4 + 2
        tile = (w / 4 - 4) / len(fs)
        l, r = ranks[j]
        for k, i in enumerate(fs):
            readers = [q for q, row in enumerate(own) if i in row]
            p = x + (i + 0.5) * fw + (readers.index(j) - (len(readers) - 1) / 2) * 28
            u = left + k * tile
            v = u + tile / 2
            col = R if hits[i] > 1 else S
            line([(p, 163), (p, 178), (v, 199), (v, 213)], col, 1.9, True)
            box(u, 213, tile, 29, f"F{i}", ROSE if hits[i] > 1 else W, 17, True, col, col, 1.1)
            a, b = frames[i]
            rect(u, 242, tile, 18, LIGHT, S, 1)
            for q, z in [(a, max(a, l)), (min(b, r), b)]:
                if z > q:
                    hatch(u + tile * (q - a) / width, 242, tile * (z - q) / width, 18)
        n = len(fs) * width
        txt(left + 70, 277, f"r{j}  /  {n}", 18, True)
        txt(left + 70, 305, f"{r - l} + {n - r + l}", 18, True, R)
    split(324)
    txt(6, 346, f"{sum(hits)} reads × {width}", 18, True, K, "l")
    rect(178, 336, 22, 19, LIGHT, S)
    txt(209, 346, "128 used", 17, True, S, "l")
    hatch(312, 336, 23, 19)
    txt(345, 346, f"{extra} discarded", 17, True, R, "l")
    txt(674, 346, f"{total / 128:g}× decoding", 17, True, K, "r")
    end()


def movement():
    panel(
        "04C-cp-boundaries",
        "a",
        "Move four tokens to the end",
        "11 reads either way",
        "The same 16-row frame grid serves both layouts. Moving the prefix "
        "to the end shifts each interior cut four places to the right.",
        362,
    )
    x, w = 90, 576
    for j, (pre, post) in enumerate([(4, 0), (0, 4)]):
        cuts, _, ranks, _, hits = packed(pre=pre, post=post)

        def y(v, side=j):
            return v if side == 0 else 350 - v

        head(6, y(55), ("4 before" if not j else "4 after"), "l")
        txt(
            674,
            y(55),
            "Shared   " + ", ".join(f"F{i}" for i, n in enumerate(hits) if n == 2),
            18,
            True,
            R,
            "r",
        )
        head(6, y(87), "Rank", "l")
        head(6, y(135), "Reads", "l")
        for i, (a, b) in enumerate(ranks):
            box(
                x + w * a / 128,
                y(87) - 15,
                w * (b - a) / 128,
                30,
                f"r{i}  [{a}, {b})",
                LIGHT if i % 2 == 0 else W,
                17,
            )
        for c in cuts:
            pos = x + w * c / 128
            arrow(pos, y(102), pos, y(156), R, 2)
            tag(pos, y(117), c, 17, R)
        for i, k in enumerate(hits):
            txt(x + 72 * i + 36, y(137), f"{k}×", 17, k == 2, R if k == 2 else S)
    head(6, 175, "Frame", "l")
    for i in range(8):
        box(x + 72 * i, 156, 72, 38, f"F{i}", W, 18)
        if 1 <= i <= 6:
            rect(x + 72 * i + 1, 157 if i % 2 else 188, 70, 5, R, N)
    split(317)
    txt(6, 340, "Shift by +4", 18, True, K, "l")
    for j, (a, b) in enumerate(zip(packed()[0], packed(pre=0, post=4)[0])):
        txt(183 + 109 * j, 340, f"{a} → {b}", 18, True, R)
    txt(674, 340, "+48 rows each", 18, True, K, "r")
    end()


def cp32():
    cuts, _, _, _, hits = packed(32, 64, 524288, 64)
    assert cuts[0] == 16322 and cuts[-1] == 507902 and sum(hits) == 95
    panel(
        "04D-cp-overread",
        "b",
        "CP32 with 64 frames",
        "95 reads  /  +48.44%",
        "The 31 interior cuts fall in odd frames from F1 through F61. F63 "
        "is read once. Each frame holds 8,192 rows of the target.",
        362,
    )
    txt(6, 55, "64 leading tokens + 524,288 target tokens", 17, True, K, "l")
    txt(674, 55, "8,192 rows/frame", 17, True, S, "r")
    for i, k in enumerate(hits):
        x = 8 + 41.5 * (i % 16)
        y = 74 + 44 * (i // 16)
        co = R if k == 2 else S
        rect(x, y, 41.5, 44, ROSE if k == 2 else W, co if i in (1, 61, 63) else L, 1.3)
        txt(x + 20.75, y + 12, f"F{i}", 16, False, K)
        txt(x + 20.75, y + 33, f"{k}×", 17, True, co)
    txt(6, 270, "First cut   F1 at 16,322", 17, True, R, "l")
    txt(674, 270, "Last cut   F61 at 507,902", 17, True, R, "r")
    split(289)
    txt(6, 308, "31 × 2 + 33 × 1 = 95", 18, True, K, "l")
    txt(674, 308, "778,240 decoded  /  253,952 extra", 17, True, K, "r")
    txt(6, 340, "Four documents per batch", 17, True, S, "l")
    txt(674, 340, "4 × 64 + 31 = 287 reads", 18, True, R, "r")
    end()


def grids():
    panel(
        "04E-cp-extremes",
        "c",
        "Smaller frames, fewer extra rows",
        "CP4  /  128 tokens",
        "All four layouts cross the same rank boundaries. A close-up of F1 "
        "shows why ranks 0 and 1 discard a combined 16 rows.",
        362,
    )
    for x, s in [(41, "Grid"), (490, "Reads"), (566, "Extra"), (642, "Total")]:
        head(x, 55, s)
    x, w = 81, 368
    for c in packed()[0]:
        u = x + c * w / 128
        rule(u, 67, u, 208, R, 1.8, True)
        txt(u, 55, c, 17, True, R)
    for j, m in enumerate((4, 8, 16, 32)):
        hits = packed(m=m)[4]
        y = 88 + 35 * j
        txt(41, y, ["N", "2N", "4N", "8N"][j], 18, True, R if j == 1 else K)
        for i, t in enumerate(hits):
            a = x + i * w / m
            rect(a, y - 13, w / m, 26, ROSE if t == 2 else W, S, 1)
            if m <= 8:
                txt(a + 0.5 * w / m, y, f"{t}×", 17, True, R if t == 2 else S)
            elif t == 2:
                marker(a + 0.5 * w / m, y, R, 4.5)
        total = sum(hits) * 128 // m
        for a, t in [(490, sum(hits)), (566, total - 128), (642, total)]:
            txt(a, y, t, 18, True, R if a == 566 else K)
    rect(127, 110, 46, 26, N, R, 2.5)
    split(220)
    txt(6, 240, "2N   /   F1 spans [16, 32)", 18, True, K, "l")
    txt(674, 240, "Cut 29 divides 13 + 3 rows", 17, True, R, "r")
    for i in range(2):
        y = 272 + i * 32
        head(6, y, "r" + str(i), "l")
        if not i:
            bar(52, y, 260, 26, LIGHT, "Use 13", True)
            hatch(312, y - 13, 60, 26)
        else:
            hatch(52, y - 13, 260, 26)
            bar(312, y, 60, 26, LIGHT, "3", True)
        txt(674, y, ["16 read  /  3 discarded", "16 read  /  13 discarded"][i], 17, True, S, "r")
    txt(6, 340, "Raw slices", 17, True, K, "l")
    txt(210, 340, "16 rows", 18, True)
    txt(674, 340, "Whole frames    32 rows", 17, True, R, "r")
    end()


def prefixes():
    panel(
        "04F-cp-prefixes",
        "d",
        "Prefix length changes alignment",
        "CP4  /  8 frames",
        "Dots mark interior cuts and open circles mark aligned boundaries. "
        "Only a cut strictly inside a frame adds a read. Prefixes are in tokens.",
        362,
    )
    x, fw = 222, 43
    for a, s in [(40, "Prefix"), (144, "Target cuts"), (625, "Reads")]:
        head(a, 56, s)
    for j in range(8):
        head(x + fw * (j + 0.5), 56, f"F{j}")
    for i, p in enumerate([0, 4, 16, 32, 44, 64, 96, 128]):
        cuts, _, _, _, hits = packed(pre=p)
        y = 88 + 30 * i
        txt(40, y, p, 18, True)
        txt(144, y, ", ".join(map(str, cuts)), 17)
        for j, t in enumerate(hits):
            rect(x + fw * j, y - 13, fw, 26, ROSE if t == 2 else W, L, 1.1)
        for c in cuts:
            pos = x + c * fw / 16
            if c % 16 == 0:
                dot(pos, y, 6, W, S, 2.4)
            else:
                dot(pos, y, 6, R, W, 1)
        txt(670, y, f"8 + {sum(hits) - 8} = {sum(hits)}", 17, True, R if sum(hits) > 8 else S, "r")
    split(317)
    dot(15, 340, 6, W, S, 2.4)
    txt(31, 340, "Aligned", 17, True, S, "l")
    dot(146, 340, 6, R)
    txt(161, 340, "Inside a frame", 17, True, R, "l")
    txt(674, 340, "128 target tokens   /   16 per frame", 17, True, K, "r")
    end()
