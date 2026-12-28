"""Render native SVG to vector PDF and PNG with librsvg and Cairo."""

import ctypes as ct
import os
import sys
import xml.etree.ElementTree as X
from ctypes import c_char_p as cstr
from ctypes import c_double as real
from ctypes import c_int as integer
from ctypes import c_void_p as ptr
from pathlib import Path

from pdf_export import finalize

root = Path(__file__).resolve().parents[1]


def bind(lib, name, ret, *args):
    f = getattr(lib, name)
    f.restype = ret
    f.argtypes = args
    return f


c = ct.CDLL("libcairo.so.2")
s = ct.CDLL("librsvg-2.so.2")
load = bind(s, "rsvg_handle_new_from_file", ptr, cstr, ptr)
render = bind(s, "rsvg_handle_render_cairo", integer, ptr, ptr)
unref = bind(s, "g_object_unref", None, ptr)
pdf = bind(c, "cairo_pdf_surface_create", ptr, cstr, real, real)
size = bind(c, "cairo_pdf_surface_set_size", None, ptr, real, real)
png = bind(c, "cairo_image_surface_create", ptr, integer, integer, integer)
write = bind(c, "cairo_surface_write_to_png", integer, ptr, cstr)
create = bind(c, "cairo_create", ptr, ptr)
scale = bind(c, "cairo_scale", None, ptr, real, real)
show = bind(c, "cairo_show_page", None, ptr)
release = bind(c, "cairo_destroy", None, ptr)
end = bind(c, "cairo_surface_finish", None, ptr)
close = bind(c, "cairo_surface_destroy", None, ptr)
status = bind(c, "cairo_surface_status", integer, ptr)


def dispose(surface):
    end(surface)
    assert status(surface) == 0
    close(surface)


def draw(img, surf, r):
    cr = create(surf)
    scale(cr, r, r)
    if not render(img, cr):
        raise RuntimeError("Could not render SVG")
    show(cr)
    release(cr)


def raster(img, f, w, h, r):
    surf = png(0, round(w * r), round(h * r))
    draw(img, surf, r)
    if write(surf, os.fsencode(f)) != 0:
        raise OSError(f"Could not write {f}")
    dispose(surf)


if __name__ == "__main__":
    proof = "--proof" in sys.argv
    if not proof:
        allpages = pdf(os.fsencode(root / "prime-rl-methods.pdf"), 540, 290)
    for j, g in enumerate(X.parse(root / "prime-rl-methods.drawio").getroot(), 1):
        slug = g.get("id")
        file = root / "svg" / (slug + ".svg")
        im = load(os.fsencode(file), None)
        assert im
        w, h = map(int, [g[0].get("pageWidth"), g[0].get("pageHeight")])
        raster(im, root / "proof" / f"p-{j:02}.png", w, h, 1.25)
        if not proof:
            raster(im, root / "png" / (slug + ".png"), w, h, 3)
            r = 0.75
            page = pdf(os.fsencode(root / "pdf" / (slug + ".pdf")), w * r, h * r)
            size(allpages, w * r, h * r)
            draw(im, page, r)
            draw(im, allpages, r)
            dispose(page)
            finalize(root / "pdf" / (slug + ".pdf"))
        unref(im)
    if not proof:
        dispose(allpages)
        finalize(root / "prime-rl-methods.pdf")
