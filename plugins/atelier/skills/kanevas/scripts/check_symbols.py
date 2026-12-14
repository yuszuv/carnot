#!/usr/bin/env python3
"""Import a built symbol library into a fresh QGIS profile and check every symbol: ink, size, colours, fonts.

Needs: QGIS's Python (PyQGIS); `check_symbols.py` run with another Python runs itself again with QGIS's. A report only: it
never writes into the tokens or the library.

    check_symbols.py qgis-symbols.xml --tokens tokens.json --out DIR

Writes DIR/symbol-check.md (a table of every symbol and the problems grouped by text) and DIR/symbol-sheet.pdf (a contact
sheet at 1:1, an area symbol on 12 x 12 mm, a marker at its own size, a line 30 mm long). The profile is a throwaway one
(qgis_run.start), the library goes into a memory style. Exit 0 also with problems; 1 when the import fails (QGIS reads fewer
symbols than the file holds) or a symbol draws nothing; 3 without QGIS.

What is checked, per symbol (rendered at 300 dpi, ink = a pixel with alpha > 16):

    ink        an empty symbol is a problem; the ink of a marker is measured (its longer side in mm)
    size       a marker's size in the library against the size its token names (+-0.1 mm); the ink against the token's size,
               so a drawing that does not fill its frame shows (a frame is not the ink: the ink may be smaller)
    colours    every colour a layer's options carry and every colour in an embedded SVG must be in the token palette. The
               options of an SVG marker whose drawing has no param( count for nothing and are left out. The SVG is read by
               map_assets (read_drawing_bytes), the same allowlist as the library's own
    fonts      a font-family in an embedded SVG that QFontDatabase does not know (Qt then draws another font without a word)

    import check_symbols
    rows, imported, expected, log = check_symbols.check("qgis-symbols.xml", T)     # list of Row, ints, QGIS messages
    check_symbols.svg_colours(svg_bytes), check_symbols.svg_fonts(svg_text)         # no QGIS needed

For a Ruby reader: a NamedTuple is a Struct; `for x in xs:` is `xs.each`; a list comprehension `[f(x) for x in xs if c]` is
`xs.select { c }.map { f }`; `sorted(xs, key=f)` is `xs.sort_by(&f)`; `x or y` is the same as in Ruby; `sys.exit(n)` is `exit n`;
numpy `a[..., 3] > 16` is a boolean mask over the array, `.any()` and `.sum()` fold it.
"""
import argparse
import base64
import importlib.util
import math
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from types import SimpleNamespace
from typing import NamedTuple

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import qgis_run  # noqa: E402  (stdlib only)

REEXEC = "KANEVAS_REEXEC"


def rerun_with_qgis(argv: list) -> int | None:
    """None when this Python is QGIS's; else run this file again with QGIS's Python → its exit code, or NO_QGIS_EXIT (3) with the
    message when there is none (or this already is the second round). It runs before the imports below: numpy and PyQGIS may
    not be in the Python that was started."""
    if not qgis_run.no_qgis() and importlib.util.find_spec("qgis") is not None:
        return None
    prefix = qgis_run.find_qgis_python()
    if prefix is None or os.environ.get(REEXEC):
        print(qgis_run.missing_message())
        return qgis_run.NO_QGIS_EXIT
    return subprocess.call([*prefix, os.path.abspath(__file__), *argv], env={**os.environ, REEXEC: "1"})


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    _code = rerun_with_qgis(sys.argv[1:])
    if _code is not None:
        sys.exit(_code)

import map_assets  # noqa: E402
import tokens_io  # noqa: E402
from colorspace import normalise_hex  # noqa: E402

DPI = 300
PX_PER_MM = DPI / 25.4
INK_ALPHA = 16                    # a pixel with an alpha above this is ink
FILL_MM = 12                      # an area symbol is drawn on a square of this side
LINE_MM = 30                      # a line symbol on a stroke of this length
SIZE_TOLERANCE_MM = 0.1           # a marker against its token
MARGIN_MM = 10                    # the sheet
CELL = (92.3, 24.0)               # one symbol on the sheet: width, height in mm
PATCH = (40.0, 20.0)              # its box on the sheet: the symbol is drawn in it, the text to the right
HEAD_MM = 6
SHEET_LAYOUT = "Symbol sheet"
OPTION_COLOUR = re.compile(r"(\d{1,3}),(\d{1,3}),(\d{1,3}),(\d{1,3})(?:,|$)")      # QGIS: r,g,b,a[,rgb:…]
SVG_HEX = re.compile(r"#[0-9a-fA-F]{3,8}\b")
SVG_RGB = re.compile(r"rgba?\(\s*([\d.]+%?)[\s,]+([\d.]+%?)[\s,]+([\d.]+%?)")
FONT_FAMILY = re.compile(r"""font-family\s*[:=]\s*(?:"([^"]*)"|'([^']*)'|([^;"'>]+))""", re.IGNORECASE)
COLOUR_ATTRIBUTES = ("fill", "stroke", "stop-color", "color")


class Row(NamedTuple):
    """What was found about one symbol. `problems` is a list of texts; the numbers are None where they do not apply."""
    name: str
    form: str                     # marker, fill or line (QGIS's word)
    ink_px: int
    ink_mm: tuple | None          # (width, height) of the ink, mm
    frame_mm: float | None        # a marker: its size in the library, the longer side of its frame
    token_mm: float | None        # a marker: the size its token names
    colours: list                 # the colours the symbol counts, hex
    outside: list                 # those not in the palette
    missing_fonts: list
    problems: list


# ---------------------------------------------------------------- what the library text says (no QGIS)

def library_symbols(path: str) -> list:
    """The <symbol> elements of the library at `path`, without the sub-symbols nested in a layer. ET.ParseError for a file that
    is no XML, ValueError when it is no QGIS style library."""
    root = ET.parse(path).getroot()
    symbols = root.find("symbols")
    if root.tag != "qgis_style" or symbols is None:
        raise ValueError(f"{path} is not a QGIS style library (no <symbols> in a <qgis_style>)")
    return symbols.findall("symbol")


def layer_options(layer) -> dict:
    """{option name: value} of a <layer> of a symbol (its own options, not those of a sub-symbol)."""
    return {option.get("name"): option.get("value", "") for option in layer.findall("Option/Option")}


def embedded_svg(options: dict) -> bytes | None:
    """The bytes of the SVG an SvgMarker layer carries (`name` = base64:…), or None for a marker that names a file."""
    name = options.get("name", "")
    if not name.startswith("base64:"):
        return None
    try:
        return base64.b64decode(name[len("base64:"):])
    except ValueError:
        return None


def svg_colour(value: str) -> str | None:
    """'#fa0', 'rgb(250, 170, 0)', 'red' → '#ffaa00' (a name is asked of Qt); None for none, currentColor, a param( or url( value."""
    value = value.strip()
    if value.lower() in ("none", "currentcolor", "transparent", "") or value.startswith(("param(", "url(")):
        return None
    match = SVG_RGB.match(value)
    if match:
        parts = [float(p[:-1]) * 2.55 if p.endswith("%") else float(p) for p in match.groups()]
        return "#" + "".join(f"{round(min(max(p, 0), 255)):02x}" for p in parts)
    try:
        return normalise_hex(value[:7] if len(value) in (5, 9) else value)
    except ValueError:
        pass
    from qgis.PyQt.QtGui import QColor
    named = QColor(value)
    return named.name() if named.isValid() else value


def svg_colours(svg: bytes) -> list:
    """The colours an SVG draws with, hex in order of appearance, each once (named colours and values that are no colour as
    written). Read by map_assets.read_drawing_bytes, so only what the allowlist keeps counts; param(fill) and param(outline) are
    no colour of the drawing."""
    node = map_assets.read_drawing_bytes(svg, map_assets.QGIS_PARAMS)
    found = []

    def walk(node) -> None:
        _name, attributes, children = node
        for key in COLOUR_ATTRIBUTES:
            colour = svg_colour(attributes[key]) if key in attributes else None
            if colour and colour not in found:
                found.append(colour)
        for child in children:
            walk(child)

    if node:
        walk(node)
    return found


def svg_fonts(svg: str) -> list:
    """The first family of each font-family in an SVG's text (an attribute or a style declaration), each once, in order."""
    found = []
    for match in FONT_FAMILY.finditer(svg):
        stack = next(group for group in match.groups() if group is not None)
        first = stack.split(",")[0].strip().strip("'\"")
        if first and first.lower() not in qgis_run.CSS_GENERIC_FAMILIES and first not in found:
            found.append(first)
    return found


def option_colour(value: str) -> str | None:
    """'60,57,85,255,rgb:0.23,…' → '#3c3955'; None for a value that is no QGIS colour."""
    match = OPTION_COLOUR.match(value)
    if not match or int(match.group(1)) > 255 or int(match.group(2)) > 255 or int(match.group(3)) > 255:
        return None
    return "#" + "".join(f"{int(part):02x}" for part in match.groups()[:3])


def symbol_facts(symbol) -> tuple:
    """(colours, svgs) of a library <symbol>: the colours its layers' options carry, hex in order, each once; and the bytes of
    each embedded SVG. A layer's colour options are left out when it is an SVG marker whose drawing has no param( (they change
    nothing), and the colour of a fill whose `style` is `no` or an outline whose `outline_style` is `no` (nothing is drawn)."""
    colours, svgs = [], []
    for layer in symbol.iter("layer"):                                   # also the layers of a sub-symbol
        options = layer_options(layer)
        svg = embedded_svg(options) if layer.get("class") == "SvgMarker" else None
        if svg is not None:
            svgs.append(svg)
        if layer.get("class") == "SvgMarker" and (svg is None or b"param(" not in svg):
            continue
        for name, value in options.items():
            if options.get("style") == "no" and name == "color" or options.get("outline_style") == "no" and name == "outline_color":
                continue
            colour = option_colour(value) if name.endswith("color") or name == "color2" else None
            if colour and colour not in colours:
                colours.append(colour)
    return colours, svgs


# ---------------------------------------------------------------- what the tokens say

def palette_hexes(T: tokens_io.Tokens) -> set:
    """Every colour the tokens name, palette and roles, hex."""
    return {T.resolve(path)[1] for prefix in ("palette.", "role.") for path in T.of_type(prefix, "color")}


def token_symbols(T: tokens_io.Tokens) -> dict:
    """{library name: the token's symbol object} for the symbols qgis_xml writes (the prefix as build_assets reads it)."""
    meta = tokens_io.ext(T.data)
    prefix = meta.get("qgisPrefix") or meta.get("prefix", "ds")
    found = {}
    for path, group in tokens_io.groups_with(T.data, "symbol"):
        symbol = tokens_io.ext(group)["symbol"]
        if isinstance(symbol, dict):
            found[map_assets.symbol_name(prefix, path, group)] = symbol
    return found


def token_size(T: tokens_io.Tokens, symbol: dict) -> tuple:
    """(mm, extra mm) a marker symbol of the tokens is meant to measure, and what its outline may add to the ink: a `special`
    symbol its `size` (5 when it names none), a `point` symbol its largest marker layer. (None, 0) for any other symbol."""
    if symbol.get("form") == "special":
        return (T.number(symbol["size"]) if "size" in symbol else 5), 0.0
    if symbol.get("form") == "point":
        layers = [layer for layer in symbol.get("layers", [])
                  if isinstance(layer, dict) and layer.get("kind") == "marker" and "size" in layer]
        if layers:
            widest = max(layers, key=lambda layer: T.number(layer["size"]))
            return T.number(widest["size"]), T.number(widest["outlineWidth"]) if "outlineWidth" in widest else 0.0
    return None, 0.0


# ---------------------------------------------------------------- rendering (QGIS)

def render(symbol):
    """The symbol drawn at 300 dpi on a transparent canvas: (QImage, where it was drawn in mm). A marker sits in the middle of a
    canvas twice its size, a line is LINE_MM long, an area fills a FILL_MM square."""
    from qgis.core import Qgis, QgsFillSymbol, QgsLineSymbol, QgsRenderContext
    from qgis.PyQt.QtCore import QPointF
    from qgis.PyQt.QtGui import QImage, QPainter, QPolygonF
    if isinstance(symbol, QgsFillSymbol):
        side = FILL_MM + 4
        size = (side, side)
    elif isinstance(symbol, QgsLineSymbol):
        size = (LINE_MM + 4, 4 + symbol.width())
    else:
        side = 2 * symbol.size() + 4
        size = (side, side)
    image = QImage(math.ceil(size[0] * PX_PER_MM), math.ceil(size[1] * PX_PER_MM), QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(0)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    context = QgsRenderContext.fromQPainter(painter)
    context.setScaleFactor(PX_PER_MM)
    context.setFlag(Qgis.RenderContextFlag.Antialiasing, True)
    to_px = lambda mm: mm * PX_PER_MM                                     # noqa: E731
    middle = QPointF(to_px(size[0] / 2), to_px(size[1] / 2))
    symbol.startRender(context)
    try:
        if isinstance(symbol, QgsFillSymbol):
            half = to_px(FILL_MM / 2)
            polygon = QPolygonF([QPointF(middle.x() + dx * half, middle.y() + dy * half) for dx, dy in ((-1, -1), (1, -1), (1, 1), (-1, 1), (-1, -1))])
            symbol.renderPolygon(polygon, None, None, context)
        elif isinstance(symbol, QgsLineSymbol):
            half = to_px(LINE_MM / 2)
            symbol.renderPolyline(QPolygonF([QPointF(middle.x() - half, middle.y()), QPointF(middle.x() + half, middle.y())]), None, context)
        else:
            symbol.renderPoint(middle, None, context)
    finally:
        symbol.stopRender(context)
        painter.end()
    return image


def measure_ink(image) -> tuple:
    """(pixels with alpha above INK_ALPHA, (width, height) of their bounding box in mm or None when there are none)."""
    import numpy as np
    bits = image.constBits()
    bits.setsize(image.sizeInBytes())
    alpha = np.frombuffer(bits, dtype=np.uint8).reshape(image.height(), image.bytesPerLine() // 4, 4)[:, :image.width(), 3]
    ink = alpha > INK_ALPHA                                              # ARGB32 is little endian: byte 3 is the alpha
    count = int(ink.sum())
    if not count:
        return 0, None
    rows, columns = np.where(ink.any(axis=1))[0], np.where(ink.any(axis=0))[0]
    return count, ((columns[-1] - columns[0] + 1) / PX_PER_MM, (rows[-1] - rows[0] + 1) / PX_PER_MM)


def frame_mm(symbol) -> float | None:
    """The longer side of a marker symbol's frame in mm: the largest of its layers' sizes, an SVG marker's by its fixed height
    to width ratio. None for a symbol that is no marker or a size in another unit than mm."""
    from qgis.core import Qgis, QgsMarkerSymbol
    if not isinstance(symbol, QgsMarkerSymbol):
        return None
    sides = []
    for layer in symbol.symbolLayers():
        if layer.layerType() == "FontMarker":                            # a label on a marker: its size follows the marker's
            continue
        if layer.sizeUnit() != Qgis.RenderUnit.Millimeters:
            return None
        ratio = layer.fixedAspectRatio() if layer.layerType() == "SvgMarker" else 0
        sides.append(layer.size() * max(1.0, ratio or 1.0))
    return max(sides) if sides else None


# ---------------------------------------------------------------- the check

def check(path: str, T: tokens_io.Tokens) -> tuple:
    """Import the library `path` into a memory style of QGIS and check each symbol against the tokens `T`.

    → (rows, imported, expected, log): a Row per symbol of the library in the order of the file, the number of symbols QGIS
    imported, the number the file holds, and QGIS's warnings and errors during the import. A symbol QGIS did not import is a
    Row with a problem; ET.ParseError and ValueError as library_symbols."""
    qgis_run.start()
    from qgis.core import QgsStyle
    from qgis.PyQt.QtGui import QFontDatabase
    elements = library_symbols(path)
    style = QgsStyle()
    style.createMemoryDatabase()
    with qgis_run.messages() as log:
        style.importXml(path)
    palette = palette_hexes(T)
    tokens = token_symbols(T)
    families = {family.casefold() for family in QFontDatabase.families()}
    rows = []
    for element in elements:
        name = element.get("name", "")
        symbol = style.symbol(name)
        problems = []
        if symbol is None:
            rows.append(Row(name, element.get("type", "?"), 0, None, None, None, [], [], [], ["not imported: QGIS did not read this symbol"]))
            continue
        pixels, ink = measure_ink(render(symbol.clone()))
        colours, svgs = symbol_facts(element)
        for svg in svgs:
            colours += [colour for colour in svg_colours(svg) if colour not in colours]
        outside = [colour for colour in colours if colour not in palette]
        missing = [family for svg in svgs for family in svg_fonts(svg.decode("utf-8", "replace")) if family.casefold() not in families]
        frame = frame_mm(symbol)
        token, extra = token_size(T, tokens[name]) if name in tokens else (None, 0.0)
        if pixels == 0:
            problems.append("empty: nothing is drawn (no ink)")
        if frame is not None and token is not None and abs(frame - token) > SIZE_TOLERANCE_MM:
            problems.append(f"size {frame:g} mm in the library, {token:g} mm in the token")
        if ink is not None and token is not None and frame is not None:
            longer = max(ink)
            if abs(longer - token) > SIZE_TOLERANCE_MM + extra:
                problems.append(f"ink {longer:.1f} mm against {token:g} mm in the token"
                                + (": the drawing does not fill its frame" if longer < token else ": the drawing is larger than its frame"))
        problems += [f"colour {colour} is not in the palette" for colour in outside]
        problems += [f"font {family} is not installed (Qt draws another)" for family in dict.fromkeys(missing)]
        rows.append(Row(name, element.get("type", "?"), pixels, ink, frame, token, colours, outside, list(dict.fromkeys(missing)), problems))
    return rows, len(style.symbolNames()), len(elements), list(log)


def grouped_problems(rows: list) -> dict:
    """{problem text: [symbol names]}: the same text of several symbols is one line (the colour that is wrong in six places)."""
    found = {}
    for row in rows:
        for problem in row.problems:
            found.setdefault(problem, []).append(row.name)
    return found


def write_report(path: str, library: str, rows: list, imported: int, expected: int, log: list) -> None:
    """symbol-check.md: the library, how many symbols were imported, a table of every symbol and the problems grouped by text."""
    cell = lambda value: "-" if value is None else f"{value:.1f}" if isinstance(value, float) else str(value)      # noqa: E731
    lines = ["# Symbol check", "", f"Library: {library}", f"Imported: {imported} of {expected} symbols",
             f"QGIS messages while importing: {len(log)}", *(f"- {line}" for line in log), "",
             "| symbol | form | ink px | ink mm | frame mm | token mm | colours | not in palette | missing fonts |",
             "|---|---|---|---|---|---|---|---|---|"]
    for row in rows:
        ink = f"{row.ink_mm[0]:.1f} x {row.ink_mm[1]:.1f}" if row.ink_mm else "-"
        lines.append(f"| {row.name} | {row.form} | {row.ink_px} | {ink} | {cell(row.frame_mm)} | {cell(row.token_mm)} | "
                     f"{' '.join(row.colours) or '-'} | {' '.join(row.outside) or '-'} | {', '.join(row.missing_fonts) or '-'} |")
    problems = grouped_problems(rows)
    lines += ["", "## Problems", ""]
    lines += [f"- {text}: {', '.join(names)}" for text, names in problems.items()] if problems else ["none"]
    if imported != expected:
        lines += ["", f"The import is incomplete: {imported} of {expected} symbols."]
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


# ---------------------------------------------------------------- the contact sheet

def contact_sheet(T: tokens_io.Tokens, library: str, rows: list, pdf: str) -> int:
    """Write the contact sheet `pdf`: A4 landscape pages with every imported symbol at its real size, its name and the size of its
    ink beside it. → the number of pages. RuntimeError when the export is refused (qgis_run.export_pdf)."""
    qgis_run.start()
    from qgis.core import QgsLayoutItemPage, QgsProject, QgsStyle, QgsTextFormat
    import layout_kit
    style = QgsStyle()
    style.createMemoryDatabase()
    style.importXml(library)
    project = QgsProject()
    layout = layout_kit.new_layout(project, SHEET_LAYOUT, "A4 landscape", "unprinted")
    width, height = layout_kit.page_mm(layout)
    try:
        fmt = layout_kit.furniture_format(T, project, "legend")
    except ValueError:                                                   # tokens without a type role: any text will do
        fmt = QgsTextFormat()
        fmt.setSize(6)
    columns = max(1, int((width - 2 * MARGIN_MM) // CELL[0]))
    per_column = max(1, int((height - 2 * MARGIN_MM - HEAD_MM) // CELL[1]))
    per_page = columns * per_column
    pages = max(1, math.ceil(len(rows) / per_page))
    for _ in range(pages - 1):
        page = QgsLayoutItemPage(layout)
        page.setPageSize(layout_kit.mm_size(width, height))
        layout.pageCollection().addPage(page)

    def label(text: str, x: float, y: float, item_id: str):
        item = layout_kit.text_item(layout, text, fmt)
        item.setId(item_id)
        layout.addLayoutItem(item)
        layout_kit.place(item, x, y)

    for index, row in enumerate(rows):
        page, slot = divmod(index, per_page)
        left = MARGIN_MM + (slot // per_column) * CELL[0]
        top = layout.pageCollection().page(page).y() + MARGIN_MM + HEAD_MM + (slot % per_column) * CELL[1]
        symbol = style.symbol(row.name)
        if symbol is not None:
            item = layout_kit.patch_item(layout, SimpleNamespace(symbol=symbol), *patch_box(symbol, left, top))
            item.setId(f"symbol {row.name}")
            layout.addLayoutItem(item)
        ink = f"ink {row.ink_mm[0]:.1f} x {row.ink_mm[1]:.1f} mm" if row.ink_mm else "no ink"
        label(f"{row.name}\n{ink}" + ("\nPROBLEM" if row.problems else ""), left + PATCH[0] + 4, top, f"label {row.name}")
    for page in range(pages):
        label(f"Symbol sheet at 1:1, {os.path.basename(library)}, page {page + 1} of {pages}", MARGIN_MM,
              layout.pageCollection().page(page).y() + MARGIN_MM - 1, f"head {page + 1}")
    qgis_run.export_pdf(project, SHEET_LAYOUT, pdf, author="")
    return pages


def patch_box(symbol, left: float, top: float) -> tuple:
    """(x, y, width, height) mm of the box layout_kit.patch_item draws `symbol` in, inside the cell at (left, top): an area
    FILL_MM square, a line LINE_MM long, a marker in the middle of the patch."""
    from qgis.core import QgsFillSymbol, QgsLineSymbol
    if isinstance(symbol, QgsFillSymbol):
        return left + (PATCH[0] - FILL_MM) / 2, top + (PATCH[1] - FILL_MM) / 2, FILL_MM, FILL_MM
    if isinstance(symbol, QgsLineSymbol):
        return left + (PATCH[0] - LINE_MM) / 2, top, LINE_MM, PATCH[1]
    return left, top, PATCH[0], PATCH[1]


# ---------------------------------------------------------------- the command

def main(argv: list) -> int:
    parser = argparse.ArgumentParser(description="Import a symbol library into QGIS and check every symbol (see the top of this file).")
    parser.add_argument("library", help="qgis-symbols.xml")
    parser.add_argument("--tokens", required=True, help="tokens.json the library was built from")
    parser.add_argument("--out", required=True, help="folder for symbol-check.md and symbol-sheet.pdf, made when needed")
    args = parser.parse_args(argv)
    try:
        T = tokens_io.load(args.tokens)
    except (OSError, ValueError) as error:
        print(f"error: cannot read {args.tokens}: {error}")
        return 1
    qgis_run.start()
    try:
        rows, imported, expected, log = check(args.library, T)
    except (OSError, ET.ParseError, ValueError) as error:
        print(f"error: cannot read {args.library}: {error}")
        return 1
    os.makedirs(args.out, exist_ok=True)
    report = os.path.join(args.out, "symbol-check.md")
    write_report(report, args.library, rows, imported, expected, log)
    print(f"imported {imported} of {expected} symbols")
    problems = grouped_problems(rows)
    print(f"wrote {os.path.join(args.out, 'symbol-check.md')} ({len(rows)} symbols, {sum(len(r.problems) for r in rows)} problems)")
    for text, names in problems.items():
        print(f"symbol: {text}: {', '.join(names)}")
    status = 0 if imported == expected and not any(row.ink_px == 0 for row in rows) else 1
    pdf = os.path.join(args.out, "symbol-sheet.pdf")
    try:
        pages = contact_sheet(T, args.library, rows, pdf)
        print(f"wrote {pdf} ({pages} {'page' if pages == 1 else 'pages'})")
    except RuntimeError as error:
        print(f"error: symbol-sheet.pdf not written: {error}")
        status = 1
    return status


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
