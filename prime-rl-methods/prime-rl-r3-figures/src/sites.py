"""The L40S site map and the separate H200 layout comparison."""

from dense import head, panel, split, tag
from diagram import GRAY, LIGHT, K, N, R, S, W, arrow, box, end, line, rect, txt


def architecture():
    panel(
        "01A-sites-motivation",
        "a",
        "R3 routes across four hosts",
        "12 × TP2  /  128 answers",
        "Solid arrows show initial staging. The dashed direct edge is a baseline. "
        "The table gives the rates for the opposite policy transfers in Gbit/s.",
        397,
    )
    # Keep the same horizontal direction on all paths, even the direct baseline.
    for x, y, name, hw in [
        (6, 121, "slow", "8 L40S"),
        (274, 47, "local", "8 H200"),
        (274, 186, "fast", "8 H200"),
        (545, 121, "train", "8 H200"),
    ]:
        box(x, y, 129, 57, "", LIGHT if name != "train" else K, stroke=K)
        txt(x + 64.5, y + 16, name, 20, True, W if name == "train" else K)
        txt(x + 64.5, y + 40, hw, 17, False, W if name == "train" else K)
    for i, (y, rate, vol, link, up) in enumerate(
        [
            (76, "9.990", "204.92", "RDMA", "320.015"),
            (215, "9.992", "141.36", "8 TCP links", "28.728"),
        ]
    ):
        edge = 121 if i == 0 else 178
        line([(70, edge), (70, y), (274, y)], R, 2.5, True)
        line([(403, y), (609, y), (609, edge)], K, 2.2, True)
        txt(172, y - 15, vol + " MiB", 18, True, R)
        txt(172, y + 15, rate + " Gbit/s", 17)
        txt(506, y - 15, link, 18, True)
        txt(506, y + 15, up + " Gbit/s", 17)
    arrow(338, 186, 338, 104, R, 2.5)
    txt(325, 137, "393.29 MiB", 18, True, R, "r")
    txt(325, 161, "32.449 Gbit/s", 17, False, K, "r")
    txt(351, 137, "fast → local", 17, True, S, "l")
    txt(351, 161, "staging", 17, False, S, "l")
    line([(29, 178), (29, 263), (649, 263), (649, 178)], S, 1.8, True, True)
    tag(338, 263, "Direct HTTP baseline   0.992 Gbit/s", 17, S)
    split(284)
    head(6, 304, "Policy v + 1", "l")
    head(335, 304, "Gbit/s", "r")
    head(673, 304, "Role at destination", "r")
    for j, (src, dst, bw, role) in enumerate(
        [
            ("train", "local", "280.016", "4 × TP2  /  RDMA"),
            ("train", "fast", "33.002", "4 × TP2  /  TCP"),
            ("local", "slow", "9.991", "4 × TP2  /  HTTP"),
        ]
    ):
        y = 330 + 26 * j
        txt(6, y, src, 18, False, K, "l")
        arrow(68, y, 112, y, K, 1.65)
        txt(126, y, dst, 18, False, K, "l")
        txt(335, y, bw, 18, True, K, "r")
        txt(673, y, role, 18, False, K, "r")
    end()


def allocation():
    panel(
        "01B-sites-design",
        "b",
        "Work per replica",
        "16 prompts × 8 answers",
        "Each TP2 replica on local and fast handles 13 answers. The four slow "
        "replicas handle six each. The lower chart compares separate H200 runs.",
        388,
    )
    head(6, 56, "Site", "l")
    head(226, 56, "4 TP2 replicas")
    head(407, 56, "Total")
    head(507, 56, "Share")
    box(572, 75, 102, 98, "", K)
    for i, s in enumerate(["Train", "CP4", "EP8"]):
        txt(623, 95 + 28 * i, s, 18, True, W)
    for j, (name, n) in enumerate([("local", 52), ("fast", 52), ("slow", 24)]):
        y = 88 + 36 * j
        txt(6, y, name, 19, True, K, "l")
        for i in range(4):
            x = 93 + i * 68
            box(x, y - 14, 63, 28, "", W, stroke=S, sw=1.1)
            rect(x + 1, y - 13, 61 * n / 52, 26, LIGHT, N)
            txt(x + 31.5, y, n // 4, 18, True)
        txt(407, y, n, 19, True)
        txt(507, y, f"{n / 128:.1%}", 18)
        arrow(550, y, 572, y, K, 1.6, False, 7)
    line([(623, 173), (623, 197), (33, 197), (33, 175)], R, 1.9, True, True)
    tag(327, 197, "Load v + 1 on all 12 replicas", 17, R)
    split(217)
    txt(6, 237, "H200 study", 19, True, K, "l")
    txt(674, 237, "12 vs. 8 TP2    +5.14% total   /   −29.9% per GPU", 17, True, R, "r")
    for x, s in [
        (6, "Layout"),
        (163, "Quotas"),
        (313, "GPUs"),
        (422, "Tokens/s"),
        (600, "Per GPU"),
    ]:
        head(x, 265, s, "l" if x < 200 else "m")
    for i, (name, q, n, v, g) in enumerate(
        [
            ("8 × TP2", "64 / 64 / 0", 16, 7413.1, 463.3),
            ("12 × TP2", "52 / 52 / 24", 24, 7794.5, 324.8),
            ("8 TP2 + 2 TP4", "56 / 56 / 16", 24, 7519.9, 313.3),
        ]
    ):
        y = 296 + 35 * i
        txt(6, y, name, 17, i == 1, K, "l")
        txt(163, y, q, 17, False, K, "l")
        txt(313, y, n, 18)
        for x, val, top, win in [(353, v, 8000, 1), (521, g, 500, 0)]:
            rect(x, y - 9, 64 * val / top, 18, R if win == i else GRAY, K, 1)
            txt(x + 152, y, f"{val:,.1f}", 18, win == i, R if win == i else K, "r")
    end()
