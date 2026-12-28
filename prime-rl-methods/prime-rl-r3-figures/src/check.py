"""Verify the editable and rendered files, documentation links and three ZIPs."""

import re
import zipfile
from collections import Counter
from pathlib import Path
from subprocess import check_output
from xml.etree import ElementTree as E

from PIL import Image

from diagram import PALETTE, font_family
from packed import packed

root = Path(__file__).resolve().parents[1]
docs = [
    "01-rollout-trainer-site-planning.md",
    "02-r3-zstd-reorder-pipeline.md",
    "03-cp-zigzag-chunking.md",
    "04-mooncake-placement-broadcast.md",
]
order = [
    "01A",
    "01B",
    "02A",
    "02B",
    "03A",
    "03B",
    "04A",
    "04B",
    "04C",
    "04D",
    "04E",
    "04F",
    "05A",
    "05B",
    "06A",
    "06B",
    "07A",
    "07B",
]


def links(p):
    return [u for u in re.findall(r"\]\(([^)]+)\)", p.read_text()) if not u.startswith("https:")]


def colors(p):
    return set(re.findall("#[0-9a-fA-F]{6}", p.read_text()))


def checkpdf(f, n):
    info = check_output(["pdfinfo", f], text=True)
    assert int(re.search(r"Pages:\s+(\d+)", info)[1]) == n
    assert len(check_output(["pdfimages", "-list", f], text=True).strip().splitlines()) == 2, f
    fonts = check_output(["pdffonts", f], text=True).splitlines()[2:]
    assert fonts and all("DejaVuSans" in row and "yes yes yes" in row for row in fonts), f
    text = check_output(["pdftotext", f, "-"], text=True)
    assert len(text) > 50 and "\ufffd" not in text
    return text.strip().split("\f")


def validate(diag, drawio, svg, png, pdf):
    assert E.tostring(E.parse(drawio).getroot()[0]) == E.tostring(diag)
    cells = diag.findall(".//mxCell")
    ids = {c.get("id") for c in cells}
    assert len(ids) == len(cells)
    for cell in cells:
        assert all(cell.get(name, "0") in ids for name in ["source", "target", "parent"])
        assert "image=" not in cell.get("style", "")
    tree = E.parse(svg).getroot()
    assert tree.tag.endswith("svg") and not tree.findall(".//{*}image")
    assert colors(svg) <= PALETTE and colors(drawio) <= PALETTE
    labels = tree.findall(".//{*}text")
    assert Counter(c.get("value") for c in cells if c.get("value")) == Counter(
        t.text for t in labels
    )
    assert all(
        t.get("font-family").startswith(font_family) and float(t.get("font-size")) >= 16
        for t in labels
    )
    w, h = [int(tree.get(k)) for k in ("width", "height")]
    assert [w, h] == [int(diag[0].get(k)) for k in ("pageWidth", "pageHeight")]
    with Image.open(png) as im:
        assert im.size == (w * 3, h * 3)
        im.verify()
    return len(cells) - 2, checkpdf(pdf, 1)[0]


def archive(name, files):
    dest = root / name
    temp = dest.with_suffix(".zip.tmp")
    with zipfile.ZipFile(temp, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as out:
        for entry, path in files.items():
            out.write(path, entry)
    with zipfile.ZipFile(temp) as verify:
        assert verify.testzip() is None
        assert set(verify.namelist()) == set(files)
        for entry, path in files.items():
            assert verify.read(entry) == path.read_bytes()
    temp.replace(dest)
    print(f"{name} verified ({len(files)} entries)")


def main():
    combined = root / "prime-rl-methods.drawio"
    assert colors(combined) == PALETTE
    book = E.parse(combined).getroot()
    assert [page.get("id")[:3] for page in book] == order
    pages = checkpdf(combined.with_suffix(".pdf"), len(order))
    assert len(pages) == len(order)
    items = [combined, combined.with_suffix(".pdf"), root / "README.md"]
    total = 0
    pngs = {"prime-rl-overview.png": root / "overview/prime-rl-overview.png"}
    proofs = {}
    for i, page in enumerate(book, 1):
        stem = page.get("id")
        files = [
            root / f / (stem + "." + e)
            for f, e in [("pages", "drawio"), ("svg", "svg"), ("png", "png"), ("pdf", "pdf")]
        ]
        count, text = validate(page, *files)
        assert text.strip() == pages[i - 1].strip(), stem
        total += count
        if i in [7, 8]:
            requests = [
                c
                for c in page.findall(".//mxCell[@edge][@source][@target]")
                if "endArrow=block" in c.get("style")
            ]
            assert len(requests) == [7, 11][i - 7]
        if i == 10:
            hits = [
                c.get("value") for c in page.findall(".//mxCell") if c.get("value") in ("1×", "2×")
            ]
            assert len(hits) == 64 and hits.count("2×") == 31
        pngs[files[2].name] = files[2]
        proof = f"proof/p-{i:02}.png"
        proofs[proof] = root / proof
        with Image.open(proofs[proof]) as im:
            assert im.size == tuple(
                round(1.25 * int(page[0].get(attr))) for attr in ("pageWidth", "pageHeight")
            )
            im.verify()
        items += files
    for m, expected in [(4, 224), (8, 176), (16, 152), (32, 140)]:
        cuts, _, _, _, hits = packed(m=m)
        assert cuts == [29, 62, 95] and sum(hits) * 128 // m == expected
    assert [sum(packed(pre=p)[-1]) for p in [0, 4, 16, 32, 44, 64, 96, 128]] == [
        8,
        11,
        11,
        10,
        10,
        8,
        9,
        8,
    ]
    over = [
        root / "overview" / ("prime-rl-overview." + ext) for ext in ["drawio", "svg", "png", "pdf"]
    ]
    count, _ = validate(E.parse(over[0]).getroot()[0], *over)
    items += over + sorted(root.glob("src/*.py")) + [root / "src/build.sh"]
    for name in links(root / "README.md"):
        assert (root / name).exists(), name
    # The shared figure directory sits next to the paper checkout. In the
    # repository and extracted ZIP the Markdown sources are one level up.
    candidates = [root.parent, root.parent / "draft-region-rl/prime-rl-methods"]
    parent = next((d for d in candidates if all((d / n).is_file() for n in docs)), None)
    if parent is None:
        raise FileNotFoundError(f"Cannot locate the four method notes in {candidates}")
    package = {n: parent / n for n in docs}
    package.update(
        {"prime-rl-r3-figures/" + item.relative_to(root).as_posix(): item for item in items}
    )
    targets = set()
    for name, n in zip(docs, [2, 4, 6, 6]):
        ref = links(parent / name)
        assert sum(x.endswith(".svg") for x in ref) == n
        targets.update(ref)
    assert len(targets) == 42 and targets <= package.keys()
    print(f"18 pages + overview, {total + count} editable elements, {len(targets)} verified links")
    archive("prime-rl-methods.zip", package)
    archive("prime-rl-r3-png.zip", pngs)
    archive("prime-rl-r3-all-png.zip", {**pngs, **proofs})


if __name__ == "__main__":
    main()
