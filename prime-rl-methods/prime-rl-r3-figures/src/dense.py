"""Common paper-width layouts. The two-column overview uses a larger canvas."""

from diagram import (
    GRAY,
    LIGHT,
    ROSE,
    K,
    R,
    S,
    W,
    X,
    arrow,
    box,
    dot,
    rect,
    rule,
    start,
    txt,
    vertex,
)

WIDTH = 680


def panel(name, letter, title, result, desc, h=364):
    start(name, title, desc, h, WIDTH)
    txt(6, 16, f"({letter}) {title}", 21, True, K, "l")
    txt(674, 16, result, 19, True, R, "r")
    rule(6, 34, 674, 34, K, 1.65)


def split(y):
    rule(6, y, 674, y, S, 1.25)


def head(x, y, name, align="m", color=S):
    txt(x, y, name, 17, True, color, align)


def tag(x, y, s, f=17, c=K, b=True):
    txt(x, y, s, f, b, c, "m", W, 4)


def hatch(x, y, w, h, fill=ROSE, color=R, pitch=9):
    """Editable clipped diagonals, including on the smallest discarded slices."""
    rect(x, y, w, h, fill, color, 1)
    for offset in range(4, int(w + h), pitch):
        rule(
            x + max(0, offset - h),
            y + min(h, offset),
            x + min(w, offset),
            y + max(0, offset - w),
            color,
            1.25,
        )


def marker(x, y, color=R, r=6):
    # A filled diamond in both SVG and diagrams.net.
    import diagram as d

    vertex(x - r, y - r, 2 * r, 2 * r, f"shape=rhombus;fillColor={color};strokeColor=none;")
    X.SubElement(
        d.svg, "polygon", points=f"{x},{y - r} {x + r},{y} {x},{y + r} {x - r},{y}", fill=color
    )


def pair(x1, x2, y):
    rule(x1, y, x2, y, GRAY, 1.7)
    dot(x1, y, 5.5, S, W, 1)
    marker(x2, y, R, 6.5)


def bar(x, y, w, h, color, label="", light=False):
    assert w > 0
    box(x, y - h / 2, w, h, label, color, 17, True, K if light else W, K, 1.1)


def join(x, y1, y2, target, mid, color=K):
    rule(x, y1, x, y2, color, 2)
    dot(x, mid, 3.2, color)
    arrow(x, mid, target, mid, color)


def series(x, y, values, cell=32, h=30, fill=LIGHT):
    for j, v in enumerate(values):
        box(x + j * cell, y - h / 2, cell, h, v, fill, 18, True, K, S, 1.15)
