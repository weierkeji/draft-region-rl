"""Small, editable diagrams.net + SVG primitives. Coordinates in CSS px."""

import math
import xml.etree.ElementTree as X
from functools import lru_cache
from pathlib import Path

from PIL import ImageFont

OUT = Path(__file__).resolve().parents[1]
for sub in ["svg", "pages", "pdf", "png", "proof", "overview"]:
    (OUT / sub).mkdir(exist_ok=True)
# Typography and colors extracted from experiment bca6792, figures 2, 5 and 6.
INK = "#171B1F"
SLATE = "#42585D"
GRID = "#C3C4C5"
LIGHT = "#D9E3E4"
GRAY = "#8B8C8E"
BLACK = "#040404"
RED = "#A31D34"
ROSE = "#FFDAD3"
WHITE = "#FFFFFF"
NONE = "none"
PALETTE = {INK, SLATE, GRID, LIGHT, GRAY, BLACK, RED, ROSE, WHITE}
K, S, L, W, R, N = INK, SLATE, GRID, WHITE, RED, NONE
font_family = "DejaVu Sans"


@lru_cache(None)
def font(f, b):
    from subprocess import check_output

    family = font_family + (":style=Bold" if b else ":style=Book")
    path = check_output(["fc-match", "-f", "%{file}", family], text=True)
    if "DejaVuSans" not in path:
        raise RuntimeError("Install DejaVu Sans (regular and bold) before building.")
    return ImageFont.truetype(path, round(f * 4))


def tw(s, f=18, b=False):
    return font(f, b).getlength(str(s)) / 4


def num(x):
    return f"{x:.3f}".rstrip("0").rstrip(".")


def xml(obj, path):
    X.ElementTree(obj).write(path, encoding="utf-8", xml_declaration=True)


def book():
    return X.Element("mxfile", host="app.diagrams.net", compressed="false", type="device")


pages = book()
warn = []


def check(condition, *why):
    if not condition:
        warn.append((slug[:3], *why))


def vertex(x, y, w, h, style, s=""):
    node = X.SubElement(
        graph, "mxCell", id=str(len(graph)), value=str(s), vertex="1", parent="1", style=style
    )
    X.SubElement(
        node,
        "mxGeometry",
        {"as": "geometry", "x": num(x), "y": num(y), "width": num(w), "height": num(h)},
    )
    check(
        x >= -0.1 and y >= -0.1 and x + w <= width + 0.1 and y + h <= height + 0.1,
        "bounds",
        s,
        x,
        y,
        w,
        h,
    )
    return node.get("id")


def start(name, title, desc, h=408, w=760):
    global svg, graph, slug, diagram, width, height, labels, shapes, edges
    width, height, slug = w, h, name
    labels = []
    shapes = []
    edges = []
    diagram = X.SubElement(
        pages, "diagram", id=name, name=(name[:3] + "  " + title if name[:2].isdigit() else title)
    )
    g = X.SubElement(
        diagram,
        "mxGraphModel",
        page="1",
        pageWidth=str(w),
        pageHeight=str(h),
        pageScale="1",
        grid="0",
        background=W,
        math="0",
        guides="1",
        connect="1",
        arrows="1",
    )
    graph = X.SubElement(g, "root")
    X.SubElement(graph, "mxCell", id="0")
    X.SubElement(graph, "mxCell", id="1", parent="0")
    svg = X.Element(
        "svg",
        xmlns="http://www.w3.org/2000/svg",
        width=str(w),
        height=str(h),
        viewBox=f"0 0 {w} {h}",
        role="img",
    )
    X.SubElement(svg, "title").text = title
    X.SubElement(svg, "desc").text = desc
    rect(0, 0, w, h, W, N, lock=True)


def end():
    for edge, pts in edges:
        for pt, name, side in [(pts[0], "source", "exit"), (pts[-1], "target", "entry")]:
            x, y = pt
            for vx, vy, vw, vh, sid in reversed(shapes):
                u, v = (x - vx) / vw, (y - vy) / vh
                if (
                    -1e-6 <= u <= 1.000001
                    and -1e-6 <= v <= 1.000001
                    and min(abs(u), abs(v), abs(1 - u), abs(1 - v)) < 1e-6
                ):
                    edge.set(name, sid)
                    edge.set(
                        "style",
                        edge.get("style") + f"{side}X={num(u)};{side}Y={num(v)};{side}Perimeter=0;",
                    )
                    break
    single = book()
    single.append(diagram)
    single_dir = OUT / "overview" if slug == "prime-rl-overview" else OUT / "pages"
    vector_dir = OUT / "overview" if slug == "prime-rl-overview" else OUT / "svg"
    xml(single, single_dir / (slug + ".drawio"))
    xml(svg, vector_dir / (slug + ".svg"))


def rect(x, y, w, h, fill=W, stroke=S, sw=1.35, dash=False, rad=0, oval=False, lock=False):
    style = f"rounded={int(bool(rad))};absoluteArcSize=1;arcSize={2 * rad};html=0;strokeWidth={sw};fillColor={fill};strokeColor={stroke};"
    if oval:
        style += "shape=ellipse;"
    if lock:
        style += "locked=1;movable=0;resizable=0;pointerEvents=0;"
    if dash:
        style += "dashed=1;dashPattern=4 3;"
    sid = vertex(x, y, w, h, style)
    attr = {"fill": fill, "stroke": stroke, "stroke-width": str(sw)}
    if dash:
        attr["stroke-dasharray"] = f"{4 * sw} {3 * sw}"
    if oval:
        X.SubElement(
            svg,
            "ellipse",
            cx=num(x + w / 2),
            cy=num(y + h / 2),
            rx=num(w / 2),
            ry=num(h / 2),
            **attr,
        )
    else:
        X.SubElement(
            svg, "rect", x=num(x), y=num(y), width=num(w), height=num(h), rx=num(rad), **attr
        )
    if stroke != N and not dash:
        shapes.append((x, y, w, h, sid))
    return sid


def txt(x, y, s, f=18, b=False, c=K, a="m", bg=None, pad=4):
    s = str(s)
    w = tw(s, f, b)
    left = x - {"m": w / 2, "l": 0, "r": w}[a]
    if bg:
        rect(left - pad, y - 0.59 * f, w + 2 * pad, f * 1.18, bg, N)
    vertex(
        left - 1,
        y - f * 0.615,
        w + 2,
        1.23 * f,
        f"text;html=0;whiteSpace=nowrap;align=center;verticalAlign=middle;spacing=0;fontColor={c};fontFamily={font_family};fontSize={f};fontStyle={int(b)};strokeColor=none;fillColor=none;",
        s,
    )
    for ax, ay, aw, af, z in labels:
        if min(ax + aw, left + w) - max(ax, left) > 1 and abs(ay - y) < (af + f) * 0.49:
            check(False, "text overlap", z, s, round(left), y)
    labels.append((left, y, w, f, s))
    X.SubElement(
        svg,
        "text",
        {
            "x": num(x),
            "y": num(y + f * 0.36),
            "text-anchor": {"m": "middle", "r": "end", "l": "start"}[a],
            "font-family": font_family + ",sans-serif",
            "font-size": str(f),
            "font-weight": "bold" if b else "normal",
            "fill": c,
        },
    ).text = s
    return w


def box(x, y, w, h, s, fill=W, f=18, b=True, c=K, stroke=S, sw=1.4, dash=False, rad=0):
    sid = rect(x, y, w, h, fill, stroke, sw, dash, rad)
    if s != "":
        check(tw(s, f, b) <= w - 4, "tight", s, round(tw(s, f, b), 2), w)
        txt(x + w / 2, y + h / 2, s, f, b, c)
        # Keep label and box together in diagrams.net. SVG retains live text.
        label = graph[-1]
        shape = graph[-2]
        assert shape.get("id") == sid
        shape.set("value", label.get("value"))
        shape.set(
            "style",
            shape.get("style")
            + f"whiteSpace=nowrap;align=center;verticalAlign=middle;spacing=0;fontColor={c};fontFamily={font_family};fontSize={f};fontStyle={int(b)};",
        )
        graph.remove(label)
    return sid


def dot(x, y, r=3.2, fill=S, stroke=N, sw=1.2):
    rect(x - r, y - r, r * 2, r * 2, fill, stroke, sw, oval=True)


def line(pts, c=S, lw=1.55, arr=False, dash=False, tip=8):
    assert len(pts) > 1
    for x, y in pts:
        check(0 <= x <= width and 0 <= y <= height, "edge outside", x, y)
    st = f"html=0;edgeStyle=none;rounded=0;strokeColor={c};strokeWidth={lw};endArrow={'block' if arr else 'none'};endSize={tip - 2};endFill=1;dashed={int(dash)};dashPattern=4 3;"
    node = X.SubElement(
        graph, "mxCell", style=st, edge="1", value="", id=str(len(graph)), parent="1"
    )
    if arr:
        edges.append((node, pts))
    g = X.SubElement(node, "mxGeometry", {"as": "geometry", "relative": "1"})
    for (x, y), key in [(pts[0], "sourcePoint"), (pts[-1], "targetPoint")]:
        X.SubElement(g, "mxPoint", {"as": key, "x": num(x), "y": num(y)})
    if len(pts) > 2:
        mid = X.SubElement(g, "Array", {"as": "points"})
        for x, y in pts[1:-1]:
            X.SubElement(mid, "mxPoint", x=num(x), y=num(y))
    points = pts[:]
    if arr:
        x, y = pts[-1]
        u, v = pts[-2]
        d = math.hypot(x - u, y - v)
        du = (x - u) / d
        dv = (y - v) / d
        tail = (x - tip * du, y - tip * dv)
        dx = -dv * tip * 0.48
        dy = du * tip * 0.48
        points = pts[:-1] + [(x - 0.83 * tip * du, y - 0.83 * tip * dv)]
        X.SubElement(
            svg,
            "polygon",
            points=f"{x},{y} {tail[0] + dx},{tail[1] + dy} {tail[0] - dx},{tail[1] - dy}",
            fill=c,
        )
    at = {"stroke-width": num(lw), "stroke-linejoin": "round"}
    if dash:
        at["stroke-dasharray"] = f"{4 * lw} {3 * lw}"
    X.SubElement(
        svg,
        "polyline",
        points=" ".join(num(x) + "," + num(y) for x, y in points),
        fill=N,
        stroke=c,
        **at,
    )


def arrow(x, y, u, v, c=K, lw=2, dash=False, tip=8):
    line([(x, y), (u, v)], c, lw, True, dash, tip)


def rule(x, y, u, v, c=L, lw=1.2, dash=False):
    line([(x, y), (u, v)], c, lw, False, dash)


def finish():
    xml(pages, OUT / "prime-rl-methods.drawio")
    for row in warn:
        print(*row)
    print(len(pages), "pages,", len(warn), "layout warnings")
    assert not warn
