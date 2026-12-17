#!/usr/bin/env python3
"""A test sheet for a printed product: its layout, cloned, with a check page and a greyscale page after its own pages, measured in
the exported PDF.

Needs: QGIS's Python (PyQGIS); `testsheet.py` run with another Python runs itself again with QGIS's. Optional tools (E5), each
check that needs one is skipped and named in testsheet.md as `not checked: <what> (<tool> missing)`, never silently:
mutool (the widths in the PDF), gs and pdftoppm (the greys a printer makes), pdffonts (embedded fonts).

    testsheet.py PROJECT.qgz --layout NAME --tokens tokens.json --out testsheet.pdf

Writes testsheet.pdf and, beside it, testsheet.md: the product, the date, the commit (when the project folder is a git
repository) and one line per check, `ok`, `FAIL` or `not checked`. Exit 0, also with a FAIL (the product is not
touched, the lines say what is off); 1 when the sheet cannot be made; 3 without QGIS. The project file is only read.

    import testsheet
    report = testsheet.build(project, "Sheet", T, "export/testsheet.pdf", commit="a1b2c3d")   # → the path of testsheet.md
    testsheet.summary(report, "export/testsheet.pdf")   # the lines to print: what was written, the counts, each FAIL and not checked
    report.failed, report.not_checked, report.checked, report.pages                            # lists and two counts
    testsheet.pdf_path_widths("testsheet.pdf", 2)     # the horizontal extent in pt of every path of a page (mutool trace)

The pages of testsheet.pdf, all of the size of the product's first page; N is the number of pages of the product's layout
(read from the layout: 1 for a sheet, 2 for a town plan of a map and an index page):

    1 … N  the product, as it is (theme print, unprinted paper stays unprinted)
    N + 1  the check page: the note (product, date, commit), a control bar of 50 mm with a millimetre scale, a line of 40 mm
           for each step of size.stroke.* with its label, a field for each palette colour with its name and Rec. 709 luma
    N + 2  the main map again (it is on page 1), in the theme greyscale

What is measured is the PDF, not the layout: the bar's path must be 141.73 pt (50 mm) wide, give or take 0.1 pt, each line must
be drawn with the width of its token give or take 0.02 mm, and the page sizes must be the layout's give or take 1 pt (R10: QGIS 4.4
writes the MediaBox in whole points). It also scales the whole drawing with the page (A4 landscape by -0.05 %, A6 portrait by -0.2 %):
the bar and the lines are measured against nominal x page scale (R20), and the scale is a line of the report. With gs the PDF is converted to DeviceGray the way an office printer does it and the
palette fields, rasterised with pdftoppm, must come out as the token's luma give or take 0.04 (gs weighs the channels as Rec. 601,
the tokens' luma as Rec. 709: on the mini palette they differ by up to 0.032). With pdffonts every product page
has no embedded font (text as outlines). The clone lives in the project only while this runs.

For a Ruby reader: `class Report(str)` is a String that carries attributes (like the `Entry(tuple)` of layout_kit); a
NamedTuple is a Struct; `for x in xs:` is `xs.each`; `with … as f:` is a block that closes the file; `re.search(...)` is `=~`;
a generator `(x for x in xs if …)` is a lazy `xs.lazy.select`; `sys.exit(n)` is `exit n`.
"""
import argparse
import datetime
import math
import os
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from collections.abc import Iterable
from typing import NamedTuple

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import qgis_run  # noqa: E402  (stdlib only)

if __name__ == "__main__":                       # first, before the imports below: numpy and PyQGIS may not be in this Python
    sys.stdout.reconfigure(encoding="utf-8")
    _code = qgis_run.rerun_with_qgis(__file__, sys.argv[1:])
    if _code is not None:
        sys.exit(_code)

import colorspace  # noqa: E402
import layout_kit  # noqa: E402
import qgis_project  # noqa: E402
import tokens_io  # noqa: E402

PT_PER_MM = 72 / 25.4
BAR_MM = 50                       # the control bar
BAR_HEIGHT_MM = 2
BAR_TOLERANCE_PT = 0.1
STROKE_MM = 40                    # the length of each line sample
STROKE_TOLERANCE_MM = 0.02
PAGE_TOLERANCE_PT = 1.0           # R10: the MediaBox is in whole points
GREY_TOLERANCE = 0.04             # gs weighs R, G, B by 0.30, 0.59, 0.11, the tokens' luma by 0.2126, 0.7152, 0.0722: up to 0.03 apart on a muted palette
TICK_MM = 0.15                    # the stroke of the millimetre scale
FIELD_MM = 10                     # a palette field
GAP_MM = 3
MARGIN_MM = 10
GREY_DPI = 100                    # the palette fields are rasterised at this
STEP_PREFIX = "size.stroke."
TEST_LAYOUT = "{} test sheet"


# ---------------------------------------------------------------- what a PDF says (mutool, gs, pdffonts)

class Path(NamedTuple):
    extent: float              # the horizontal extent of the path on the page, in pt
    line: float | None         # the width the path is stroked with, in pt (None: filled only)


def trace_paths(pdf: str, page: int) -> list:
    """The filled and stroked paths of page `page` (1 is the first) of `pdf` as Path, through `mutool trace`: each path's
    extent and line width after its transformation. RuntimeError when mutool is missing or cannot read the file."""
    mutool = qgis_run.tool("mutool")
    if mutool is None:
        raise RuntimeError("mutool missing")
    done = subprocess.run([mutool, "trace", pdf, str(page)], capture_output=True)
    if done.returncode != 0:
        raise RuntimeError(f"mutool trace {pdf}: {done.stderr.decode('utf-8', 'replace').strip()}")
    try:
        paths = list(ET.fromstring(done.stdout).iter())
    except ET.ParseError as error:
        raise RuntimeError(f"mutool trace {pdf}: {error}") from None
    found = []
    for element in paths:
        if element.tag not in ("fill_path", "stroke_path", "fill_stroke_path"):
            continue
        a, b, c, d, e, f = (float(v) for v in (element.get("transform") or "1 0 0 1 0 0").replace(",", " ").split())
        xs = [a * float(p.get(x)) + c * float(p.get(y)) + e for p in element for x, y in (("x", "y"), ("x1", "y1"), ("x2", "y2"), ("x3", "y3"))
              if p.get(x) is not None and p.get(y) is not None]
        if not xs:
            continue
        line = element.get("linewidth")
        found.append(Path(max(xs) - min(xs), float(line) * math.sqrt(abs(a * d - b * c)) if line else None))
    return found


def pdf_path_widths(pdf: str, page: int) -> list:
    """The horizontal extent in pt of every path of page `page` (1 is the first) of `pdf`: what a control bar is measured by."""
    return [path.extent for path in trace_paths(pdf, page)]


def printer_grey(pdf: str, out_pdf: str) -> str:
    """`pdf` converted to DeviceGray by Ghostscript, the way a printer driver does it, written to `out_pdf` → `out_pdf`.
    RuntimeError when gs is missing or fails."""
    gs = qgis_run.tool("gs")
    if gs is None:
        raise RuntimeError("gs missing")
    done = subprocess.run([gs, "-q", "-dNOPAUSE", "-dBATCH", "-dSAFER", "-sDEVICE=pdfwrite", "-sColorConversionStrategy=Gray",
                           "-dProcessColorModel=/DeviceGray", "-dUseFastColor=true", f"-sOutputFile={out_pdf}", pdf], capture_output=True)
    if done.returncode != 0:
        raise RuntimeError(f"gs: {done.stderr.decode('utf-8', 'replace').strip() or done.stdout.decode('utf-8', 'replace').strip()}")
    return out_pdf


def read_pgm(data: bytes) -> tuple:
    """(width, height, pixels) of a binary greyscale image (P5, 8 bit), as pdftoppm -gray writes it; ValueError otherwise."""
    found = re.match(rb"P5\s+(?:#[^\n]*\n\s*)*(\d+)\s+(\d+)\s+255\s", data)
    if found is None:
        raise ValueError("not a 8 bit PGM image")
    width, height = int(found.group(1)), int(found.group(2))
    return width, height, data[found.end():]


class Grey(NamedTuple):
    name: str
    token: float               # the Rec. 709 luma of the token
    printer: float             # the grey the printer makes of it, 0 to 1
    ok: bool


def grey_check(grey_pdf: str, fields: list, page: int, tolerance: float = GREY_TOLERANCE) -> list:
    """Rasterise page `page` (1 is the first) of the DeviceGray `grey_pdf` with pdftoppm and compare the centre of each field
    with its token. `fields` is [(name, '#rrggbb', x_mm, y_mm, size_mm)] of the field boxes on the page. RuntimeError when
    pdftoppm is missing or fails."""
    pdftoppm = qgis_run.tool("pdftoppm")
    if pdftoppm is None:
        raise RuntimeError("pdftoppm missing")
    with tempfile.TemporaryDirectory(prefix="kanevas-grey-") as tmp:
        base = os.path.join(tmp, "page")
        done = subprocess.run([pdftoppm, "-gray", "-r", str(GREY_DPI), "-f", str(page), "-l", str(page), "-singlefile", grey_pdf, base],
                              capture_output=True)
        if done.returncode != 0:
            raise RuntimeError(f"pdftoppm: {done.stderr.decode('utf-8', 'replace').strip()}")
        try:
            with open(base + ".pgm", "rb") as f:
                width, height, pixels = read_pgm(f.read())
        except (OSError, ValueError) as error:
            raise RuntimeError(f"pdftoppm: {error}") from None
    found = []
    for name, hex_colour, x, y, size in fields:
        column, row = (round((v + size / 2) / 25.4 * GREY_DPI) for v in (x, y))
        value = pixels[min(row, height - 1) * width + min(column, width - 1)] / 255
        token = colorspace.luma(hex_colour)
        found.append(Grey(name, token, value, abs(value - token) <= tolerance))
    return found


def embedded_fonts(pdf: str, page: int) -> list:
    """The names of the fonts page `page` of `pdf` uses, through pdffonts. RuntimeError when pdffonts is missing or fails."""
    pdffonts = qgis_run.tool("pdffonts")
    if pdffonts is None:
        raise RuntimeError("pdffonts missing")
    done = subprocess.run([pdffonts, "-f", str(page), "-l", str(page), pdf], capture_output=True)
    if done.returncode != 0:
        raise RuntimeError(f"pdffonts: {done.stderr.decode('utf-8', 'replace').strip()}")
    lines = done.stdout.decode("utf-8", "replace").splitlines()[2:]         # the two header lines
    return [line.split()[0] for line in lines if line.strip()]


# ---------------------------------------------------------------- the pages

def git_commit(folder: str) -> str | None:
    """`git rev-parse --short HEAD` of `folder`, or None: it is no git repository, has no commit, or git is not installed."""
    try:
        done = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=folder, capture_output=True)
    except OSError:
        return None
    return done.stdout.decode("utf-8", "replace").strip() or None if done.returncode == 0 else None


def stroke_steps(T: tokens_io.Tokens) -> tuple:
    """([(token path, width in mm)] of size.stroke.*, [token paths that are no width in mm]), in the order of the file."""
    steps, skipped = [], []
    for path, token in T.design("number").items():
        if path.startswith(STEP_PREFIX):
            if tokens_io.ext(token).get("unit", "mm") == "mm" and tokens_io.is_number(token["$value"]):
                steps.append((path, float(token["$value"])))
            else:
                skipped.append(path)
    return steps, skipped


def palette_colours(T: tokens_io.Tokens) -> list:
    """[(name, '#rrggbb')] of the palette, in the order of the file."""
    return [(path[len("palette."):], T.resolve(path)[1]) for path in T.of_type("palette.", "color")]


def page_top(layout, page: int) -> float:
    """The y of page `page` (0 is the first) in layout coordinates, mm."""
    return layout.pageCollection().page(page).y()


def add_ticks(layout, top: float, fmt, ink: str, x: float, y: float) -> None:
    """The millimetre scale under a bar of BAR_MM that starts at (x, y) on a page whose top is at `top`: a tick for each mm,
    longer at each 5 and each 10, and the number at each 10."""
    from qgis.core import QgsLayoutItemPolyline
    from qgis.PyQt.QtCore import QPointF
    from qgis.PyQt.QtGui import QPolygonF
    for mm in range(BAR_MM + 1):
        length = 3.0 if mm % 10 == 0 else 2.0 if mm % 5 == 0 else 1.0
        tick = QgsLayoutItemPolyline(QPolygonF([QPointF(x + mm, top + y), QPointF(x + mm, top + y + length)]), layout)
        tick.setSymbol(layout_kit.stroke(ink, None, TICK_MM))
        tick.setId(f"scale tick {mm}")
        layout.addLayoutItem(tick)
        if mm % 10 == 0:
            number = layout_kit.text_item(layout, str(mm), fmt)
            number.setId(f"scale number {mm}")
            layout_kit.place(number, x + mm - layout_kit.item_mm(number)[0] / 2, top + y + 3.5)
            layout.addLayoutItem(number)


def add_check_page(layout, T: tokens_io.Tokens, product: str, date: str, commit: str | None, page: int) -> dict:
    """Fill page `page` (0 is the first) of the layout: the note, the control bar with its scale, a line sample for each step of
    size.stroke.*, a field for each palette colour with its name and luma. → {"steps": [(path, mm)], "skipped": [path],
    "fields": [(name, hex, x_mm, y_mm, size_mm)] on the page}. RuntimeError when it does not fit the page."""
    from qgis.core import QgsLayoutItemPolyline, QgsLayoutItemShape
    from qgis.PyQt.QtCore import QPointF
    from qgis.PyQt.QtGui import QPolygonF
    top = page_top(layout, page)
    width, height = layout_kit.page_mm(layout)
    fmt = layout_kit.furniture_format(T, layout.project(), "legend")
    ink = T.resolve("role.text.primary")[1] if "role.text.primary" in T.flat else "#000000"
    steps, skipped = stroke_steps(T)
    colours = palette_colours(T)

    def label(item_id: str, text: str, x: float, y: float):
        item = layout_kit.text_item(layout, text, fmt)
        item.setId(item_id)
        layout_kit.place(item, x, top + y)
        layout.addLayoutItem(item)
        return item

    note = "\n".join([f"Test sheet: {product}", f"Date: {date}", *([f"Commit: {commit}"] if commit else [])])
    y = MARGIN_MM + layout_kit.item_mm(label("test sheet note", note, MARGIN_MM, MARGIN_MM))[1] + GAP_MM

    bar = QgsLayoutItemShape(layout)                                          # the control bar: a filled path of exactly 50 mm
    bar.setShapeType(QgsLayoutItemShape.Shape.Rectangle)
    bar.setSymbol(qgis_project.fill_symbol(ink))
    bar.setId("control bar")
    layout.addLayoutItem(bar)
    layout_kit.place(bar, MARGIN_MM, top + y, BAR_MM, BAR_HEIGHT_MM)
    add_ticks(layout, top, fmt, ink, MARGIN_MM, y + BAR_HEIGHT_MM)
    label("control bar label", f"{BAR_MM} mm", MARGIN_MM + BAR_MM + GAP_MM, y)
    y += BAR_HEIGHT_MM + 3.5 + layout_kit.item_mm(layout.itemById("scale number 0"))[1] + GAP_MM

    for path, mm in steps:                                                    # a line of STROKE_MM for each step
        sample = QgsLayoutItemPolyline(QPolygonF([QPointF(MARGIN_MM, top + y), QPointF(MARGIN_MM + STROKE_MM, top + y)]), layout)
        sample.setSymbol(layout_kit.stroke(ink, None, mm))
        sample.setId(f"stroke {path}")
        layout.addLayoutItem(sample)
        text = label(f"stroke label {path}", f"{path} {mm:g} mm", MARGIN_MM + STROKE_MM + GAP_MM, y)
        y += max(mm, layout_kit.item_mm(text)[1]) + GAP_MM / 2
    y += GAP_MM / 2

    fields, x, row_height = [], MARGIN_MM, 0.0
    texts = [layout_kit.text_item(layout, f"{name}\n{colorspace.luma(colour):.2f}", fmt) for name, colour in colours]
    pitch = max([FIELD_MM, *(layout_kit.item_mm(text)[0] for text in texts)]) + GAP_MM
    for (name, colour), text in zip(colours, texts):                          # the palette: a field, its name and luma
        if x + FIELD_MM > width - MARGIN_MM + layout_kit.FIT_MM:
            x, y, row_height = MARGIN_MM, y + row_height + GAP_MM, 0.0
        field = QgsLayoutItemShape(layout)
        field.setShapeType(QgsLayoutItemShape.Shape.Rectangle)
        field.setSymbol(qgis_project.fill_symbol(colour))
        field.setId(f"palette field {name}")
        layout.addLayoutItem(field)
        layout_kit.place(field, x, top + y, FIELD_MM, FIELD_MM)
        text.setId(f"palette label {name}")
        layout_kit.place(text, x, top + y + FIELD_MM + 1)
        layout.addLayoutItem(text)
        fields.append((name, colour, x, y, FIELD_MM))
        row_height = FIELD_MM + 1 + layout_kit.item_mm(text)[1]
        x += pitch
    y += row_height
    if y > height - MARGIN_MM + layout_kit.FIT_MM:
        raise RuntimeError(f"the test sheet does not fit the page: the check page needs {y + MARGIN_MM:.0f} mm of {height:g} mm")
    return {"steps": steps, "skipped": skipped, "fields": fields}


def add_greyscale_page(layout, page: int) -> None:
    """Page `page` (0 is the first): the main map of the layout (on page 1) again, at its place, scale and extent, in the map
    theme greyscale. RuntimeError when the layout has no main map."""
    main = layout.itemById("main map")
    if main is None:
        raise RuntimeError("the layout has no main map")
    position, size = main.positionWithUnits(), main.sizeWithUnits()
    layout_kit.map_item(layout, "main map greyscale", (position.x(), page_top(layout, page) + position.y(), size.width(), size.height()),
                        main.extent(), main.scale(), main.layers(), theme="greyscale")


def add_test_pages(project, layout_name: str, T: tokens_io.Tokens, commit: str | None = None, today: str | None = None) -> tuple:
    """Clone the layout `layout_name` as "<layout_name> test sheet" into the project and append the check page and the
    greyscale page after its pages → (the clone, what add_check_page placed, with "check_page": the number of the check page
    in the PDF, 1 for the first, and "pages": the pages of the test sheet). A clone of the same name is replaced. An atlas is
    switched off in the clone, and its product page is sheet 1 as the PDF prints it: the map on sheet 1 and every label frozen
    into the text it reads there (the page number "1 / n", a neighbour page). RuntimeError when there is no such layout, or the
    pages do not fit."""
    qgis_run.start()
    from qgis.core import QgsLayoutItemLabel
    layout = qgis_run.layout_named(project, layout_name)
    manager = project.layoutManager()
    old = manager.layoutByName(TEST_LAYOUT.format(layout_name))
    if old is not None:
        manager.removeLayout(old)
    clone = layout.clone()
    clone.setName(TEST_LAYOUT.format(layout_name))
    atlas = clone.atlas()
    if atlas.enabled() and atlas.updateFeatures() > 0 and atlas.beginRender():
        atlas.seekTo(0)                                  # sheet 1, wherever an export left the atlas of the layout
        for item in clone.items():                       # its labels as sheet 1 prints them: the atlas is gone below
            if isinstance(item, QgsLayoutItemLabel):
                item.setText(item.currentText())
        atlas.endRender()                                # the map stays on sheet 1
    atlas.setEnabled(False)
    main = clone.itemById("main map")
    if main is not None:
        main.setAtlasDriven(False)
    manager.addLayout(clone)
    try:
        product_pages = clone.pageCollection().pageCount()
        layout_kit.add_page(clone)
        layout_kit.add_page(clone)
        placed = add_check_page(clone, T, layout_name, today or datetime.date.today().isoformat(), commit, product_pages)
        add_greyscale_page(clone, product_pages + 1)
        placed.update(check_page=product_pages + 1, pages=product_pages + 2)
    except Exception:
        manager.removeLayout(clone)
        raise
    return clone, placed


# ---------------------------------------------------------------- the report

class Report(str):
    """The path of testsheet.md; `checked` is the number of checks that ran, `failed` and `not_checked` the lines of those that
    failed or did not run (`FAIL: …`, `not checked: … (<tool> missing)`), `pages` the pages of testsheet.pdf."""
    checked: int
    pages: int
    failed: list
    not_checked: list


def page_scale(pdf_size: tuple, layout_size_pt: tuple) -> float:
    """What QGIS did to the drawing when it wrote the page in whole points (R20): the PDF page over the layout's page, in the
    dimension that is the more cut down (the smaller ratio). 1 is none; A4 landscape is 0.99954, A6 portrait 0.9979."""
    return min(pdf_size[0] / layout_size_pt[0], pdf_size[1] / layout_size_pt[1])


def measure(pdf: str, product: str, sizes_mm: tuple, placed: dict, T: tokens_io.Tokens) -> tuple:
    """Measure the exported test sheet → (ok lines, FAIL lines, not checked lines, notes). `placed` is what add_test_pages placed:
    the check page and the number of pages are read from it. RuntimeError when the PDF's pages are not the layout's (as many as
    placed["pages"], each of the page size give or take PAGE_TOLERANCE_PT).

    QGIS writes the page in whole points and scales the whole drawing with it (page_scale). The bar and the lines are measured
    against their nominal size times that scale, with the tolerances of the brief, so what is tested is the drawing, not the rounding.
    The scale and, when a grey check ran, why its tolerance is wide, are `notes`: lines of the report that are no check."""
    width_pt, height_pt = (v * PT_PER_MM for v in sizes_mm)
    try:
        pages = qgis_run.pdf_page_sizes(pdf)
    except ValueError as error:
        raise RuntimeError(f"the test sheet PDF cannot be read: {error}") from None
    count, check_page = placed["pages"], placed["check_page"]
    if len(pages) != count or any(abs(w - width_pt) > PAGE_TOLERANCE_PT or abs(h - height_pt) > PAGE_TOLERANCE_PT for w, h in pages):
        raise RuntimeError(f"the test sheet PDF has {len(pages)} pages of {', '.join(f'{w:g} x {h:g} pt' for w, h in pages)}, "
                           f"expected {count} of {width_pt:.1f} x {height_pt:.1f} pt (give or take {PAGE_TOLERANCE_PT:g} pt)")
    ok = [f"ok: page sizes: {count} pages of {pages[0][0]:g} x {pages[0][1]:g} pt (the layout's {width_pt:.1f} x {height_pt:.1f} pt)"]
    scale = page_scale(pages[0], (width_pt, height_pt))
    bad, missing = [], []
    notes = [f"page scale {scale:.5f} (QGIS rounds the page to whole points)"]

    def need(tool: str, what: str):
        if qgis_run.tool(tool) is None:
            missing.append(f"not checked: {what} ({tool} missing)")
            return False
        return True

    for path in placed["skipped"]:
        missing.append(f"not checked: {path} (not a width in mm)")
    if need("mutool", "control bar and line widths in the PDF"):
        paths = trace_paths(pdf, check_page)
        target = BAR_MM * PT_PER_MM * scale
        bar = min((p.extent for p in paths), key=lambda extent: abs(extent - target), default=None)
        if bar is not None and abs(bar - target) <= BAR_TOLERANCE_PT:
            ok.append(f"ok: control bar: {bar:.2f} pt wide (expected {target:.2f} pt = {BAR_MM} mm x page scale {scale:.5f})")
        else:
            bad.append(f"FAIL: control bar: {'no path' if bar is None else f'{bar:.2f} pt'}, expected {target:.2f} pt "
                       f"({BAR_MM} mm x page scale {scale:.5f}) give or take {BAR_TOLERANCE_PT:g} pt")
        lines = [p.line / PT_PER_MM / scale for p in paths
                 if p.line is not None and abs(p.extent - STROKE_MM * PT_PER_MM * scale) <= BAR_TOLERANCE_PT]
        for path, mm in placed["steps"]:
            found = min(lines, key=lambda width: abs(width - mm), default=None)
            if found is not None and abs(found - mm) <= STROKE_TOLERANCE_MM:
                lines.remove(found)
                ok.append(f"ok: {path}: drawn {found:.3f} mm wide (token {mm:g} mm)")
            else:
                bad.append(f"FAIL: {path}: " + ("no line of 40 mm" if found is None else f"drawn {found:.3f} mm wide")
                           + f", token {mm:g} mm give or take {STROKE_TOLERANCE_MM:g} mm")
    product_pages = check_page - 1                                            # the check page comes right after them
    if need("pdffonts", "no embedded font on the product page" if product_pages == 1 else "no embedded font on the product pages"):
        per_page = [(page, embedded_fonts(pdf, page)) for page in range(1, product_pages + 1)]
        for page, fonts in per_page:
            if fonts:
                bad.append(f"FAIL: {'the product page' if product_pages == 1 else f'product page {page}'} embeds fonts: {', '.join(fonts)}")
        if not any(fonts for _, fonts in per_page):
            ok.append("ok: the product page has no embedded font (text as outlines)" if product_pages == 1 else
                      f"ok: the {product_pages} product pages have no embedded font (text as outlines)")
    if not placed["fields"]:
        missing.append("not checked: printer greys (the tokens have no palette)")
    elif all([need("gs", "printer greys"), need("pdftoppm", "printer greys")]):         # a list: both are asked, so both are named
        with tempfile.TemporaryDirectory(prefix="kanevas-grey-") as tmp:
            greys = grey_check(printer_grey(pdf, os.path.join(tmp, "grey.pdf")), placed["fields"], check_page)
        notes.append(f"grey tolerance {GREY_TOLERANCE:g}: gs converts with Rec. 601 weights, the token luma is Rec. 709")
        for grey in greys:
            line = f"printer grey of palette.{grey.name}: {grey.printer:.3f} (token luma {grey.token:.3f}, give or take {GREY_TOLERANCE:g})"
            (ok if grey.ok else bad).append(("ok: " if grey.ok else "FAIL: ") + line)
    return ok, bad, missing, notes


def write_report(path: str, product: str, date: str, commit: str | None, pages: tuple, count: int, product_pages: int, ok: list,
                 bad: list, missing: list, notes: list) -> None:
    """testsheet.md: the note, the pages (`pages` their size in mm, `count` how many, `product_pages` of them the product's own)
    and one line per check, the FAILs first."""
    lines = [f"# Test sheet: {product}", "", f"- product: {product}", f"- date: {date}", *([f"- commit: {commit}"] if commit else []),
             f"- pages: {pages[0]:g} x {pages[1]:g} mm, {count} pages: the product{f' ({product_pages} pages)' if product_pages > 1 else ''}, "
             "the check page, the main map in greyscale",
             *(f"- {note}" for note in notes), "",
             "## Checks", "", *(f"- {line}" for line in [*bad, *ok, *missing]), ""]
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def build(project, layout_name: str, T: tokens_io.Tokens, out_pdf: str, commit: str | None = None, *,
          may_be_empty: Iterable[str] = (), today: str | None = None) -> str:
    """Clone the layout `layout_name`, append the check page and the greyscale page after its pages, export `out_pdf`, measure it and write
    testsheet.md beside it (`out_pdf` with .md) → the path of that report (a Report). `commit` goes into the note (leave it
    out with None), `today` is the date of the note (ISO; default today), `may_be_empty` is passed to qgis_run.export_pdf.
    RuntimeError when the layout is missing, the pages do not fit, the export is refused or the PDF's pages are not the
    layout's (then no PDF is left); a failed check is no error, it is a FAIL line of the report. The clone is gone from the project afterwards."""
    date = today or datetime.date.today().isoformat()
    clone, placed = add_test_pages(project, layout_name, T, commit, date)
    sizes = layout_kit.page_mm(clone)
    try:
        qgis_run.export_pdf(project, clone.name(), out_pdf, may_be_empty=may_be_empty)
    finally:
        project.layoutManager().removeLayout(clone)         # deletes the layout: nothing of `clone` is used after this
    try:
        ok, bad, missing, notes = measure(out_pdf, layout_name, sizes, placed, T)
    except RuntimeError:
        os.remove(out_pdf)                                   # a PDF that is not the layout's stays no test sheet
        raise
    path = os.path.splitext(out_pdf)[0] + ".md"
    write_report(path, layout_name, date, commit, sizes, placed["pages"], placed["check_page"] - 1, ok, bad, missing, notes)
    report = Report(path)
    report.checked, report.failed, report.not_checked, report.pages = len(ok) + len(bad), bad, missing, placed["pages"]
    return report


def summary(report: Report, shown_pdf: str) -> list:
    """The lines a build or the command prints about the report, the one place that words them: where the PDF and the report were
    written (`shown_pdf` as the caller names it, the report beside it), how many checks ran, failed and did not run, then each
    failed and each unchecked line."""
    return [f"wrote {shown_pdf} ({report.pages} pages)",
            f"wrote {os.path.splitext(shown_pdf)[0]}.md ({report.checked} checked, {len(report.failed)} failed, {len(report.not_checked)} not checked)",
            *(f"testsheet: {line}" for line in [*report.failed, *report.not_checked])]


# ---------------------------------------------------------------- the command

def main(argv: list) -> int:
    parser = argparse.ArgumentParser(description="Make a test sheet of a layout and measure it (see the top of this file).")
    parser.add_argument("project", help="the .qgz project (only read)")
    parser.add_argument("--layout", required=True, help="the name of the print layout")
    parser.add_argument("--tokens", required=True, help="tokens.json of the style")
    parser.add_argument("--out", default="testsheet.pdf", help="the PDF to write (testsheet.md goes beside it)")
    args = parser.parse_args(argv)
    qgis_run.start()
    from qgis.core import QgsProject
    try:
        T = tokens_io.load(args.tokens)
    except (OSError, ValueError) as error:
        print(f"error: cannot read {args.tokens}: {error}")
        return 1
    project = QgsProject()
    if not project.read(args.project):
        print(f"error: cannot read {args.project}")
        return 1
    out = os.path.abspath(args.out)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    try:
        report = build(project, args.layout, T, out, git_commit(os.path.dirname(os.path.abspath(args.project))))
    except RuntimeError as error:
        print(f"error: {error}")
        return 1
    for line in summary(report, args.out):
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
