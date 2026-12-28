"""Prepare the opaque Cairo pages for use together in pdfTeX."""

from io import BytesIO
from pathlib import Path


def finalize(path):
    try:
        from pikepdf import Pdf
    except ImportError:
        print("For deterministic PDF output without page groups, install pikepdf.")
        return
    # Every diagram begins with an opaque white canvas. No transparent paint,
    # soft masks, or blending is used. Skip unfamiliar groups in future artwork.
    path = Path(path).resolve()
    with Pdf.open(BytesIO(path.read_bytes())) as doc:
        for page in doc.pages:
            group = page.obj.get("/Group")
            if (
                group is not None
                and str(group.S) == "/Transparency"
                and str(group.CS) == "/DeviceRGB"
            ):
                states = page.Resources.get("/ExtGState", {})
                if all(
                    state.get("/ca", 1) == 1
                    and state.get("/CA", 1) == 1
                    and "/SMask" not in state
                    and "/BM" not in state
                    for _, state in states.items()
                ):
                    del page.obj["/Group"]
        if "/CreationDate" in doc.docinfo:
            del doc.docinfo["/CreationDate"]
        doc.save(path, deterministic_id=True)
