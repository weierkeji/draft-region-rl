"""The standalone two-column overview combines illustrative configurations."""

import os

from dense import join, series, tag
from diagram import (
    LIGHT,
    OUT,
    ROSE,
    K,
    R,
    S,
    W,
    arrow,
    box,
    dot,
    end,
    line,
    rule,
    start,
    txt,
    warn,
)
from pdf_export import finalize
from render import dispose, draw, load, pdf, raster, unref

WIDTH, HEIGHT = 1080, 500
NAME = "prime-rl-overview"


def overview():
    start(
        NAME,
        "One policy update across four hosts",
        "Rollout workers publish sorted R3 frames. The Master only sends and "
        "receives metadata. A CP4 reader fetches two plans concurrently. "
        "The lower tree illustrates one 56 MiB chunk of the new policy.",
        HEIGHT,
        WIDTH,
    )
    # Three distinct line styles also separate the flows in grayscale.
    for x, label, color, lw, dashed in [
        (8, "R3 payload", K, 2.2, False),
        (249, "Control messages", S, 2, True),
        (520, "Policy weights", R, 3.6, False),
    ]:
        arrow(x, 17, x + 49, 17, color, lw, dashed, 10)
        txt(x + 60, 17, label, 18, True, color, "l")
    txt(1073, 17, "Policy cycle   v → v + 1", 19, True, K, "r")
    rule(7, 36, 1073, 36, K, 1.7)
    txt(123, 62, "16 prompts × 8", 19, True)
    txt(123, 87, "128 answers", 18, True, R)
    arrow(123, 100, 123, 111)
    box(479, 49, 329, 53, "", LIGHT, stroke=K)
    txt(643, 64, "Mooncake Master", 19, True)
    txt(643, 88, "Free memory and FIFO queues", 17, False, K)
    for x, edge, turn, outgoing, incoming in [
        (281, 479, 311, "Bytes", "Route"),
        (1060, 808, 1030, "Reserve", "Replica"),
    ]:
        line([(x, 143), (x, 61), (edge, 61)], S, 1.8, True, True)
        tag((x + edge) / 2, 61, outgoing, 17, S)
        line([(edge, 91), (turn, 91), (turn, 143)], S, 1.8, True, True)
        tag((turn + edge) / 2, 91, incoming, 17, S)

    for j, (x, title) in enumerate(
        [(123, "Rollout sites"), (406, "R3 writer"), (670, "Block placement"), (939, "CP4 reader")]
    ):
        tag(x, 123, str(j + 1) + "   " + title, 19, K)
    for j, (name, n, hw) in enumerate(
        [("local", 52, "H200"), ("fast", 52, "H200"), ("slow", 24, "L40S")]
    ):
        y = 143 + 78 * j
        box(44, y, 181, 66, "", W, stroke=K)
        txt(51, y + 17, name, 19, True, K, "l")
        txt(218, y + 17, f"{n} answers", 17, True, R, "r")
        txt(51, y + 46, hw, 17, False, S, "l")
        for i in range(4):
            box(110 + i * 27, y + 34, 27, 25, n // 4, LIGHT, 16)
        rule(225, y + 33, 242, y + 33, K, 2)
    join(242, 176, 332, 269, 176)
    dot(242, 254, 3.2, K)
    box(269, 143, 244, 65, "", LIGHT, stroke=K)
    txt(391, 161, "uint8  [T, 40, 8]", 19, True)
    txt(391, 188, "320 bytes per token", 18)
    arrow(391, 208, 391, 237)
    tag(391, 223, "Split by stage", 16, S)
    for i, val in enumerate(["725", "257"]):
        x = 270 + 126 * i
        series(x, 253, val, 39, 30, W)
        arrow(x + 58.5, 268, x + 58.5, 293)
        series(x, 308, "257", 39, 30, ROSE)
    tag(391, 280, "Sort IDs", 16, S)
    for x in (328.5, 454.5):
        arrow(x, 323, x, 336, K, 1.6, False, 6)
    box(269, 336, 244, 29, "Layer-major Zstd", LIGHT, 18)

    # A single block travels on exactly one path. Only peers handle data.
    rule(513, 350, 542, 350, K, 2)
    rule(542, 174, 542, 350, K, 2)
    for j, (site, transport, rate) in enumerate(
        [("local", "RDMA", "320.015"), ("fast", "TCP", "28.728")]
    ):
        y = 174 + 78 * j
        arrow(542, y, 572, y)
        box(572, y - 30, 196, 60, "", W, stroke=K)
        txt(670, y - 12, site + "  /  " + transport, 18, True)
        txt(670, y + 13, rate + " Gbit/s", 17, False, S)
        rule(768, y, 797, y, K, 2)
    arrow(542, 331, 797, 331)
    tag(670, 331, "Direct from source", 17, K)
    dot(542, 252, 3.2, K)
    dot(542, 331, 3.2, K)
    join(797, 174, 331, 832, 174)
    dot(797, 252, 3.2, K)
    txt(670, 301, "One path per block", 17, True, R)
    txt(670, 357, "Source keeps a copy", 17, False, S)

    box(832, 143, 241, 62, "", LIGHT, stroke=K)
    txt(952, 160, "Prefetch two plans", 18, True)
    txt(952, 187, "First 4 of 8 frames", 17)
    arrow(952, 205, 952, 225)
    for i in range(4):
        box(
            832 + i * 60,
            225,
            60,
            31,
            "F" + str(i),
            ROSE if i == 1 else W,
            17,
            True,
            R if i == 1 else K,
        )
    for i in range(2):
        x = 832 + 128 * i
        box(x, 286, 112, 31, "Rank " + str(i), W, 18)
        rule(x + 56, 317, x + 56, 327, K, 2)
    for x, target in [(862, 864), (912, 921), (932, 976), (982, 1016), (1042, 1050)]:
        arrow(x, 256, target, 286, R if x in (912, 932) else K, 2.1)
    rule(888, 327, 1016, 327, K, 2)
    arrow(952, 327, 952, 337, K, 1.9, False, 7)
    box(832, 337, 241, 28, "Optimizer step", K, 18, True, W, K)

    rule(44, 381, 1073, 381, K, 1.5)
    txt(51, 404, "4 TP2 replicas per site", 17, True, S, "l")
    txt(302, 404, "5   Broadcast v + 1", 19, True, K, "l")
    txt(887, 404, "CP-SAT   /   chunk 1   /   56 MiB", 17, True, R, "r")
    arrow(952, 365, 952, 435, R, 3.6, False, 10)
    box(886, 435, 132, 40, "train", K, 19, True, W, K)
    for x, y, s in [(659, 419, "fast"), (659, 460, "local"), (433, 419, "slow")]:
        box(x, y, 118, 33, s, ROSE, 18, True, R, R, 1.7)
    rule(886, 455, 831, 455, R, 3.3)
    for y in (435.5, 476.5):
        line([(831, 455), (831, y), (777, y)], R, 3.3, True, False, 10)
    dot(831, 455, 4.5, R)
    arrow(659, 435.5, 551, 435.5, R, 3.3, False, 10)
    line([(433, 435.5), (33, 435.5), (33, 332), (44, 332)], R, 2.8, True, False, 7)
    line([(605, 435.5), (605, 456), (20, 456), (20, 254), (44, 254)], R, 2.8, True)
    dot(605, 435.5, 4.3, R)
    line([(659, 476.5), (7, 476.5), (7, 176), (44, 176)], R, 2.8, True)
    tag(187, 476.5, "Load v + 1 on all 12 replicas", 17, R)
    end()


if __name__ == "__main__":
    overview()
    for issue in warn:
        print(issue)
    assert not warn
    base = OUT / "overview" / NAME
    im = load(os.fsencode(base.with_suffix(".svg")), None)
    surface = pdf(os.fsencode(base.with_suffix(".pdf")), WIDTH * 0.75, HEIGHT * 0.75)
    draw(im, surface, 0.75)
    dispose(surface)
    finalize(base.with_suffix(".pdf"))
    raster(im, base.with_suffix(".png"), WIDTH, HEIGHT, 3)
    unref(im)
