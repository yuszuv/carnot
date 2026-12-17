#!/usr/bin/env python3
"""Build the QGIS project `{{name}}.qgz`, an atlas series ({{product}}, {{format}}, {{scale}}, {{crs}}): an overview, the sheets and a
register, in stages. This file belongs to the project: change it.

Needs: QGIS's Python (run it with any Python: it finds QGIS's and runs itself again with it), PyYAML and numpy (QGIS's Python
brings both). The kanevas scripts it uses are in SKILL_SCRIPTS below (set when the project was created; the environment variable
KANEVAS_SCRIPTS overrides it; when neither holds them it stops with one line and exit 3: README.md, *When kanevas moves*).

    python3 build_project.py --stage N [--out {{name}}.qgz] [--bbox xmin,ymin,xmax,ymax] [--tokens {{tokens}}]

Each stage builds on the ones before it, from the data, every time, and writes stages/<N>.png (a preview of the whole map at
100 dpi, from stage 4 on of every sheet of the atlas: <N>.png, <N>_2.png, …; or of --bbox: a probe of one area of the map at the
scale of the atlas) and the project. The previews an earlier run of stage N left (stages/<N>.png, <N>_2.png, …) are removed first.

    1  floors (check_floors), the layers of data-sources.yaml in drawing order, the project CRS, the extent
       (frame.json when there is one, else project.extent of data-sources.yaml)
    2  build_assets (design/build/: palette, variables, styles), the token variables, one style per layer and a greyscale
       one, the ground, the three map themes print, screen and greyscale; logs `else: <n> feature(s) in <layer>`
    3  labels on; logs `knockout: <n> layer(s)` for the layers whose labels are knocked out of the lines in print
       (a type role with knockout: true; the masks are in the styles of design/build/styles/)
    4  three layouts ({{format}}). "{{product}}" is the atlas: a grid of sheets (stages/sheets.gpkg, overlapping by OVERLAP_MM)
       covers the extent, every page is one sheet at the scale of the atlas (theme print) with its grid (cells of about CELL_MM,
       letters across and numbers down in a margin of GRID_LABEL_MM), the pages of the sheets beyond its four edges in strips of
       NEIGHBOUR_MM around it, its number "n / total", and below it the legend of what the sheets draw, the scale bar and the
       credit line. "{{product}} overview" is the whole area on one page with the sheet cut and the page of every sheet.
       "{{product}} index" is the register: the names of the layers with labels (INDEX_LAYERS) with the page and the cell of every
       sheet they are on ("5 B2"), in INDEX_COLUMNS columns, going on on pages after it as long as it needs. Logs the sheets and
       the names (and the features without a name)
    5  the export: export/{{name}}-overview.pdf, export/{{name}}-sheets.pdf (a page per sheet) and export/{{name}}-index.pdf (vector;
       refused while a layer is missing or empty, see MAY_BE_EMPTY) and, when pdfunite is installed, the three as one,
       export/{{name}}.pdf (without it a `not checked` line); export/{{name}}.png, {{name}}_2.png, … (one per sheet) at 150 dpi,
       export/testsheet.pdf and export/testsheet.md (the test sheet of the atlas layout: sheet 1, then a check page and its map in
       greyscale, measured in its PDF; a check that needs a tool you do not have is named `not checked`) and export/export.log
       (this build's log and, per layer, its licence, attribution, fetch, `use` and, for a processing model, `prepare: model
       <path> <parameters>`)

It writes the project file, stages/ (the previews, the ground layer stages/ground.gpkg and the sheet grid stages/sheets.gpkg), in
stage 2 what build_assets writes to design/build/, and in stage 5 export/. It never writes a project named meine-*: that is the
project you make by hand. Where things go is set by the constants below (the atlas geometry): change them, they are this project's.

For a Ruby reader: `def f(x: int) -> str:` only annotates types; `sys.exit(n)` is `exit n`; `raise Stop(...)` / `except Stop as s:`
is `raise` / `rescue`; `argparse` is OptionParser; `types.SimpleNamespace` is an OpenStruct; a tuple `("streets",)` is a frozen
Array of one (the comma makes it a tuple); `enumerate(xs, 1)` is `xs.each.with_index(1)`; `found.setdefault(k, [])` is
`found[k] ||= []`.
"""
import argparse
import importlib.util
import json
import math
import os
import re
import subprocess
import sys
import types

NAME = "{{name}}"
PRODUCT = "{{product}}"                      # the product of the tokens: the name of the atlas layout, the title of the overview
OVERVIEW = f"{PRODUCT} overview"             # the names of the other two layouts
REGISTER = f"{PRODUCT} index"
FORMAT = "{{format}}"                        # the sheet: A0 to A6 (portrait or landscape) or "<width>x<height> mm"
TOKENS = "{{tokens}}"
SKILL_SCRIPTS = os.environ.get("KANEVAS_SCRIPTS") or "{{skill_scripts}}"   # kanevas scripts/; KANEVAS_SCRIPTS overrides it
ROOT = os.path.dirname(os.path.abspath(__file__))
RESERVED = "meine-"
REEXEC = "KANEVAS_REEXEC"                    # set in the child that runs this file again with QGIS's Python
DPI = 100                                    # of the previews
EXPORT_DPI = 150                             # of export/<name>.png
# The atlas, in mm. A sheet: the map, around it the margin of its grid labels, around that the strips of the neighbour pages,
# the whole inside the page's margin; below them the band of legend, scale bar and credit line. The overview: the title at the
# margin, the map of the whole area below it. The register: its columns between the margins.
MARGIN_MM = 10
GAP_MM = 5                                   # between the strip below the map and the band; below the title of the overview
BAND_MM = 25                                 # the height of the band: the legend and the scale bar, the credit line under them
SCALE_COLUMN_MM = 55                         # the scale bar's part of the band, on the right
SCALE_BAR_MM = 40                            # the longest scale bar: it is cut to a round length
DECIMAL_MARK = "."                           # of the scale bar's numbers (0.5 km); "," for a German sheet
CREDIT_MM = 4                                # the credit line, the last line of the band
FURNITURE_ROLE = "role.text.primary"         # the colour of the grid, the sheet cut of the overview and the scale bar
OVERLAP_MM = 10                              # neighbouring sheets overlap by this much on paper
CELL_MM = 40                                 # a grid cell on paper, about: a sheet's map is cut into as many as fit best
GRID_LABEL_MM = 5                            # the margin around the map that holds the letters and numbers of the grid
GRID_LINE_MM = 0.2                           # the width of the grid lines
NEIGHBOUR_MM = 8                             # the strips around a sheet that hold the page of the sheet beyond each edge
NEIGHBOUR_ARROWS = {"n_north": "↑", "n_east": "→", "n_south": "↓", "n_west": "←"}   # before the page of that sheet: "↑ 2"; "" for none
SHEET_LINE_MM = 0.4                          # the outline of a sheet on the overview
INDEX_COLUMNS = 3                            # the columns of the register
INDEX_LAYERS = ()                            # ids of the layers whose names go into the register; () is every layer with labels
INDEX_TITLE = "Index"                        # the heading of the register; None for none
MAY_BE_EMPTY = ()                            # ids of layers that may be empty in this atlas; any other empty layer stops the export
PARTS = ("overview", "sheets", "index")      # export/<name>-<part>.pdf, and their order in export/<name>.pdf
if not os.path.isfile(os.path.join(SKILL_SCRIPTS, "qgis_run.py")):  # kanevas moved (an update): one line, not a traceback
    sys.stdout.reconfigure(encoding="utf-8")
    print(f"kanevas scripts not found at {SKILL_SCRIPTS}: set KANEVAS_SCRIPTS to the scripts/ folder of the installed kanevas")
    sys.exit(3)
sys.path.insert(0, SKILL_SCRIPTS)
import qgis_run  # noqa: E402  (stdlib only until QGIS starts)
from qgis_run import Stop  # noqa: E402  (the build stops with an exit code and the lines to say)


def refuse_out(out: str) -> str | None:
    """The reason to refuse --out, or None."""
    if os.path.basename(out).lower().startswith(RESERVED):
        return f"--out {out}: {RESERVED}* is your own hand-made project, this build never writes to it"
    return None


def bbox_type(text: str) -> tuple:
    """argparse type: xmin,ymin,xmax,ymax, four finite numbers with min below max."""
    try:
        values = tuple(float(part) for part in text.split(","))
    except ValueError:
        values = ()
    if len(values) != 4 or not all(math.isfinite(v) for v in values) or not (values[0] < values[2] and values[1] < values[3]):
        raise argparse.ArgumentTypeError(f"{text!r} is not xmin,ymin,xmax,ymax (four numbers, min below max)")
    return values


def parse(argv: list):
    parser = argparse.ArgumentParser(description="Build the QGIS project in stages (see the top of this file).")
    parser.add_argument("--stage", type=int, required=True, choices=[1, 2, 3, 4, 5], metavar="N", help="1 to 5")
    parser.add_argument("--out", default=os.path.join(ROOT, f"{NAME}.qgz"), help=f"the project file (default {NAME}.qgz next to this file); never meine-*")
    parser.add_argument("--bbox", type=bbox_type, help="xmin,ymin,xmax,ymax in the project CRS: render only this area (a probe)")
    parser.add_argument("--tokens", default=TOKENS, help=f"tokens.json (default {TOKENS}); build_assets writes into design/build/ of this project")
    return parser.parse_args(argv)


def path_in_project(path: str) -> str:
    return path if os.path.isabs(path) else os.path.join(ROOT, path)


def project_value(ds: dict, key: str):
    """project.<key> of data-sources.yaml; a Stop that names it when the file does not have it."""
    project = ds.get("project")
    if not isinstance(project, dict) or key not in project:
        raise Stop(1, f"error: data-sources.yaml has no project.{key}: fill in the project and the layers")
    return project[key]


# ---------------------------------------------------------------- the stages; `b` is what they build on

def project_crs(ds: dict):
    from qgis.core import QgsCoordinateReferenceSystem
    text = project_value(ds, "crs")
    if not isinstance(text, str):
        raise Stop(1, "error: data-sources.yaml: project.crs must be text like EPSG:25833")
    crs = QgsCoordinateReferenceSystem(text) if text.strip().upper().startswith("EPSG:") else QgsCoordinateReferenceSystem.fromWkt(text)
    if not crs.isValid():
        raise Stop(1, f"error: data-sources.yaml: project.crs {text[:40]!r} is not a CRS QGIS knows")
    return crs


def sheet_extent(ds: dict) -> tuple:
    """(extent, scale denominator, where it came from): frame.json when it is there, else project of data-sources.yaml."""
    frame_path = os.path.join(ROOT, "frame.json")
    if os.path.isfile(frame_path):
        try:
            with open(frame_path, encoding="utf-8") as f:
                frame = json.load(f)
        except (OSError, ValueError) as error:
            raise Stop(1, f"error: cannot read frame.json: {error}") from None
        if not isinstance(frame, dict):
            raise Stop(1, "error: frame.json: not an object (run frame_gate.py again)")
        extent, scale, source = frame.get("extent"), frame.get("scale"), "frame.json"
        if not (isinstance(extent, list) and len(extent) == 4 and all(isinstance(v, (int, float)) and math.isfinite(v) for v in extent)):
            raise Stop(1, "error: frame.json: extent must be four numbers (run frame_gate.py again)")
        if not (isinstance(scale, (int, float)) and scale > 0):
            raise Stop(1, "error: frame.json: scale must be a number (run frame_gate.py again)")
        return extent, scale, source
    extent = project_value(ds, "extent")
    if not (isinstance(extent, list) and len(extent) == 4 and all(isinstance(v, (int, float)) for v in extent)):
        raise Stop(1, "error: data-sources.yaml: project.extent must be four numbers [xmin, ymin, xmax, ymax]")
    scale = project_value(ds, "scale")
    if not (isinstance(scale, str) and scale.startswith("1:") and scale[2:].isdigit() and int(scale[2:]) > 0):
        raise Stop(1, "error: data-sources.yaml: project.scale must be text like 1:25000")
    return extent, int(scale[2:]), "data-sources.yaml"


def stage1(b) -> None:
    """Floors, the layers in drawing order, the CRS (and the datum shift where the data is in another one), the extent."""
    import check_floors
    import qgis_project
    from qgis.core import QgsProject, QgsRectangle, QgsReferencedRectangle
    try:
        broken = check_floors.check(b.ds, ROOT)
    except ValueError as error:
        raise Stop(1, f"error: {error}") from None
    if broken:
        raise Stop(check_floors.EXIT_BROKEN_FLOOR, *broken)
    b.crs = project_crs(b.ds)
    b.project = QgsProject()                         # never the instance: it is the session's, this one is ours
    b.project.setCrs(b.crs)
    b.project.setTitle(project_value(b.ds, "name"))
    metadata = b.project.metadata()
    metadata.setAuthor("")                           # a new project takes the login name as its author: not into a shared file
    b.project.setMetadata(metadata)
    try:
        b.layers = qgis_project.add_layers(b.project, b.ds, ROOT)
    except KeyError as error:                        # a layer without id, file or layer: validate says which
        raise Stop(1, f"error: data-sources.yaml: a layer has no {error}: fill in the layers") from None
    pinned = []
    for layer in b.layers.values():
        source = layer.crs()
        if layer.isValid() and source != b.crs and source.authid() not in pinned:
            pinned.append(source.authid())
            if qgis_project.pin_datum_shift(b.project, source, b.crs):
                b.log.append(f"datum shift {source.authid()} -> {b.crs.authid()} pinned")
    b.extent, b.scale, source = sheet_extent(b.ds)
    b.project.viewSettings().setDefaultViewExtent(QgsReferencedRectangle(QgsRectangle(*b.extent), b.crs))
    b.log.append(f"{project_value(b.ds, 'name')}: stage 1, {len(b.layers)} layers, floors hold, crs {b.crs.authid() or b.crs.description()}, "
                 f"extent from {source}")


def run_build_assets(b) -> None:
    """build_assets.py in a subprocess: checks tokens and data-sources together, writes design/build/ only when both pass."""
    done = subprocess.run([sys.executable, os.path.join(SKILL_SCRIPTS, "build_assets.py"), path_in_project(b.tokens), "--out", b.assets,
                           "--data-sources", os.path.join(ROOT, "data-sources.yaml")], capture_output=True)
    lines = done.stdout.decode("utf-8", "replace").splitlines() + done.stderr.decode("utf-8", "replace").splitlines()
    if done.returncode != 0:
        raise Stop(done.returncode, *lines)
    b.log.extend(lines)


def set_labels(layers: dict, on: bool) -> int:
    """Switch the labels of every layer that has labeling, in each of its styles (default and greyscale). → the layers switched."""
    import qgis_project
    switched = 0
    for layer in layers.values():
        manager = layer.styleManager()
        had = False
        for style in manager.styles():
            manager.setCurrentStyle(style)
            if layer.labeling() is not None:
                layer.setLabelsEnabled(on)
                had = True
        manager.setCurrentStyle(qgis_project.DEFAULT)
        switched += had
    return switched


def else_lines(layers: dict) -> list:
    """`else: <n> feature(s) in <layer>` for each layer with an else rule: the features no class of data-sources.yaml takes, drawn in the else class."""
    import qgis_project
    from qgis.core import QgsRuleBasedRenderer
    found = []
    for layer_id, layer in layers.items():
        renderer = layer.renderer()
        if isinstance(renderer, QgsRuleBasedRenderer) and any(rule.isElse() for rule in renderer.rootRule().children()):
            found.append(f"else: {qgis_project.else_counts(layer)} feature(s) in {layer_id}")
    return found


def stage2(b) -> None:
    """Assets, token variables, two styles per layer, the ground, the themes; labels stay off until stage 3."""
    import qgis_project
    import tokens_io
    from tokens_io import ext
    b.assets = os.path.join(ROOT, "design", "build")        # always the project's own, wherever the tokens are
    run_build_assets(b)
    T = b.T = tokens_io.load(path_in_project(b.tokens))
    with open(os.path.join(b.assets, "project-variables.json"), encoding="utf-8") as f:
        variables = json.load(f)
    printing = ext(T.data).get("print")
    paper = b.paper = printing.get("paper", "unprinted") if isinstance(printing, dict) else "unprinted"
    b.ground = qgis_project.ground_variable(T)
    os.makedirs(os.path.join(ROOT, "stages"), exist_ok=True)
    try:
        qgis_project.apply_variables(b.project, variables)
        qgis_project.load_styles(b.layers, os.path.join(b.assets, "styles"))
        ground = qgis_project.add_ground(b.project, b.extent, b.crs, os.path.join(ROOT, "stages", "ground.gpkg"), variable=b.ground)
        qgis_project.make_themes(b.project, b.layers, ground, paper)
    except (ValueError, RuntimeError) as error:
        raise Stop(1, f"error: {error}") from None
    set_labels(b.layers, False)
    b.theme = "print"
    b.log.append(f"stage 2: variables, styles, ground and themes print, screen, greyscale (paper {paper})")
    b.log.extend(else_lines(b.layers))


def stage3(b) -> None:
    """Labels on, and how many layers knock their labels out in print (none: no line)."""
    import qgis_project
    b.log.append(f"labels: {set_labels(b.layers, True)} layer(s)")
    knocked_out = qgis_project.knockout_count(b.layers)
    if knocked_out:
        b.log.append(f"knockout: {knocked_out} layer(s)")


def credit_line(ds: dict) -> str:
    """The attributions of the layers as they are written, each once, in the order of the file, joined by "; "."""
    found = []
    for entry in ds["layers"]:
        if entry.get("attribution") not in found:
            found.append(entry.get("attribution"))
    return "; ".join(str(text).strip() for text in found)


def counted(number: int, word: str) -> str:
    """`1 page`, `2 pages`: the number and the word, in the plural unless it is one."""
    return f"{number} {word}" if number == 1 else f"{number} {word}s"


def png_range(base: str, count: int) -> str:
    """`<base>.png`, or with several sheets `<base>.png to <base>_<count>.png` (the names render_layout gives them)."""
    return f"{base}.png" if count == 1 else f"{base}.png to {os.path.basename(base)}_{count}.png"


def index_sources(ds: dict) -> list:
    """[(layer id, name field)] of the layers whose names go into the register: every layer with `labels` in data-sources.yaml (its
    `labels.field`), in the order of the file, or the ones INDEX_LAYERS names, in its order. A Stop when INDEX_LAYERS names a
    layer that is not there or has no labels."""
    labelled = {entry.get("id"): entry["labels"].get("field") for entry in ds["layers"] if isinstance(entry.get("labels"), dict)}
    if not INDEX_LAYERS:
        return list(labelled.items())
    unknown = [layer_id for layer_id in INDEX_LAYERS if layer_id not in labelled]
    if unknown:
        raise Stop(1, f"error: INDEX_LAYERS names {', '.join(unknown)}: no layer with labels in data-sources.yaml")
    return [(layer_id, labelled[layer_id]) for layer_id in INDEX_LAYERS]


def index_layers(b) -> list:
    """[(QgsVectorLayer, name field)] for grid_index.index_entries; a Stop when a layer's data has no such field."""
    found = []
    for layer_id, field in index_sources(b.ds):
        layer = b.layers[layer_id]
        if layer.fields().indexOf(field) < 0:
            raise Stop(1, f"error: register: layer {layer_id} has no field {field} (labels.field in data-sources.yaml)")
        found.append((layer, field))
    return found


def sheet_map_mm(width: float, height: float) -> tuple:
    """(width, height) in mm of a sheet's map on a page of `width` x `height` mm: the page less its margins, the strips of the
    neighbour pages and the margin of the grid labels on all four sides, and below them the gap and the band. ValueError when
    nothing is left."""
    ring = MARGIN_MM + NEIGHBOUR_MM + GRID_LABEL_MM
    sheet = (width - 2 * ring, height - 2 * ring - GAP_MM - BAND_MM)
    if min(sheet) <= 0:
        raise ValueError(f"a page of {width:g} x {height:g} mm leaves no room for the map of a sheet: its margins, strips and band "
                         f"take {2 * ring:g} x {2 * ring + GAP_MM + BAND_MM:g} mm; make the sheet larger or the constants smaller")
    return sheet


def overview_scale(needed: float) -> int:
    """`needed` (a scale denominator) rounded up to two significant digits, 26977 to 27000: the overview as large as its box
    allows, at a scale that reads well."""
    step = 10 ** max(0, math.floor(math.log10(needed)) - 1)
    return math.ceil(needed / step) * step


def register(sources: list, cells: list, sheet_mm: tuple, crs) -> tuple:
    """(entries, unnamed) of the register: the names of `sources` ([(QgsVectorLayer, name field)]) on each sheet of `cells`
    ([(xmin, ymin, xmax, ymax)], sheet 1 first), each sheet with its own grid (grid_index.grid_for of its map, `sheet_mm` on
    paper), its page in front of the cell ("5 B2"). A name on several sheets is one entry with the cells of all of them, sheet by
    sheet; the names are sorted by DIN 5007-1. `unnamed` counts each feature without a name on any sheet once."""
    import grid_index
    found = {}
    for page, cell in enumerate(cells, 1):
        entries, _ = grid_index.index_entries(sources, grid_index.grid_for(cell, sheet_mm, CELL_MM), prefix=page, crs=crs)
        for entry in entries:
            found.setdefault(entry.name, []).extend(entry.cells)
    whole = (min(c[0] for c in cells), min(c[1] for c in cells), max(c[2] for c in cells), max(c[3] for c in cells))
    _, unnamed = grid_index.index_entries(sources, grid_index.Grid(whole, 1, 1, CELL_MM), crs=crs)     # one cell: each feature once
    return [grid_index.IndexEntry(name, tuple(found[name])) for name in sorted(found, key=grid_index.sort_key)], unnamed


def add_neighbours(layout, main, sheets: int, text) -> None:
    """The page of the sheet beyond each edge of the map `main`, in a strip NEIGHBOUR_MM wide outside the margin of its grid
    labels, centred, NEIGHBOUR_ARROWS in front: `→ 2`. The strip above is shorter by the width of the page number at each end
    (it shares the strip, at the top right), so it stays centred on the map. Each is a label of the atlas (`neighbour n_east`, …) that reads the field of
    the sheet grid, empty where the series ends (NULL there). RuntimeError when the widest of them, the arrow with the last page,
    does not fit its strip."""
    import layout_kit
    from qgis.PyQt.QtCore import Qt
    position, size = main.positionWithUnits(), main.sizeWithUnits()
    left, top, width, height = position.x(), position.y(), size.width(), size.height()
    outer = GRID_LABEL_MM + NEIGHBOUR_MM
    number = layout_kit.PAGE_NUMBER_MM[0]
    boxes = {"n_north": (left + number, top - outer, width - 2 * number, NEIGHBOUR_MM), "n_east": (left + width + GRID_LABEL_MM, top, NEIGHBOUR_MM, height),
             "n_south": (left, top + height + GRID_LABEL_MM, width, NEIGHBOUR_MM), "n_west": (left - outer, top, NEIGHBOUR_MM, height)}
    for field, box in boxes.items():
        arrow = NEIGHBOUR_ARROWS[field]
        widest = f"{arrow} {sheets}" if arrow else str(sheets)
        need_width, need_height = layout_kit.item_mm(layout_kit.text_item(layout, widest, text))
        if need_width > box[2] + layout_kit.FIT_MM or need_height > box[3] + layout_kit.FIT_MM:
            raise RuntimeError(f"the neighbour page {widest!r} needs {need_width:.1f} x {need_height:.1f} mm, its strip is {box[2]:.1f} x "
                               f"{box[3]:.1f} mm: give NEIGHBOUR_MM more")
        value = f"attribute(@atlas_feature, '{field}')"
        label = layout_kit.text_item(layout, f"[% '{arrow} ' || {value} %]" if arrow else f"[% {value} %]", text)
        label.setId(f"neighbour {field}")
        label.setHAlign(Qt.AlignmentFlag.AlignHCenter)
        label.setVAlign(Qt.AlignmentFlag.AlignVCenter)
        layout.addLayoutItem(label)
        layout_kit.place(label, *box)


def add_sheet_cut(layout, map_item, coverage, text, colour: str, expression: str | None, paper: str, ground: str | None) -> None:
    """The sheets of `coverage` on the map `map_item` of the overview: the outline of each (`sheet <page>`, SHEET_LINE_MM in
    `colour`, bound to `expression`) and its page in its middle (`sheet <page> number`, in the text format `text`) on a panel of
    paper."""
    import layout_kit
    from qgis.core import QgsLayoutItemPolygon
    from qgis.PyQt.QtCore import QPointF
    from qgis.PyQt.QtGui import QPolygonF
    position, size, shown = map_item.positionWithUnits(), map_item.sizeWithUnits(), map_item.extent()

    def on_paper(x: float, y: float) -> tuple:
        return (position.x() + (x - shown.xMinimum()) / shown.width() * size.width(),
                position.y() + (shown.yMaximum() - y) / shown.height() * size.height())
    sheets = sorted(coverage.getFeatures(), key=lambda f: f["page"])
    for feature in sheets:                              # the outlines first: no outline crosses a number
        box = feature.geometry().boundingBox()
        (x0, y0), (x1, y1) = on_paper(box.xMinimum(), box.yMaximum()), on_paper(box.xMaximum(), box.yMinimum())
        outline = QgsLayoutItemPolygon(QPolygonF([QPointF(x0, y0), QPointF(x1, y0), QPointF(x1, y1), QPointF(x0, y1)]), layout)
        outline.setSymbol(layout_kit.outline(colour, expression, SHEET_LINE_MM))
        outline.setId(f"sheet {feature['page']}")
        layout.addLayoutItem(outline)
    for feature in sheets:
        centre = feature.geometry().boundingBox().center()
        x, y = on_paper(centre.x(), centre.y())
        number = layout_kit.text_item(layout, str(feature["page"]), text)
        number.setId(f"sheet {feature['page']} number")
        width, height = layout_kit.item_mm(number)
        panel = layout_kit.add_panel(layout, (x - width / 2 - 1, y - height / 2 - 0.5, width + 2, height + 1), paper, ground)
        layout.addLayoutItem(number)
        layout_kit.place(number, x - width / 2, y - height / 2)
        number.setZValue(panel.zValue() + 1)            # made before its panel, the number would lie under it


def stage4(b) -> None:
    """The three layouts: the atlas of the sheets, the overview with the sheet cut, the register (see the atlas geometry at the
    top). The atlas comes first: the overview draws its sheet grid and the register reads its sheets."""
    import grid_index
    import layout_kit
    import qgis_project
    from qgis.core import QgsRectangle
    from tokens_io import variable_name
    T = b.T
    try:
        width, height = layout_kit.page_size(FORMAT)
        b.background = layout_kit.paper_colour(b.project, b.paper, b.ground)[0]       # what the PNGs of the sheets lie on
        text = layout_kit.furniture_format(T, b.project, "legend")                    # grid labels, numbers, register: no halo (E3)
        colour, expression = qgis_project.project_colour(b.project, variable_name(FURNITURE_ROLE), "the grid colour")
        drawn = b.project.mapThemeCollection().mapThemeVisibleLayers("print")
        # the atlas: a sheet per page, the map with its grid, the neighbour pages around it, the band below
        layout = layout_kit.new_layout(b.project, PRODUCT, FORMAT, b.paper, ground=b.ground)
        sheet = sheet_map_mm(width, height)
        columns, rows, cells = layout_kit.grid_cells(b.extent, sheet, b.scale, OVERLAP_MM)
        corner = MARGIN_MM + NEIGHBOUR_MM + GRID_LABEL_MM
        main = layout_kit.add_main_map(layout, cells[0], b.scale, drawn, at_mm=(corner, corner), theme="print")
        shown = main.extent()
        grid = grid_index.grid_for((shown.xMinimum(), shown.yMinimum(), shown.xMaximum(), shown.yMaximum()), sheet, CELL_MM)
        grid_index.add_grid(layout, main, grid, text, colour, expression, GRID_LINE_MM, GRID_LABEL_MM)
        coverage = layout_kit.atlas_grid(b.extent, sheet, b.scale, OVERLAP_MM, b.crs, os.path.join(ROOT, "stages", "sheets.gpkg"))
        number_width = layout_kit.PAGE_NUMBER_MM[0]                                  # "n / total" at the top right, in the strip
        layout_kit.enable_atlas(layout, main, coverage, page_box_mm=(width - MARGIN_MM - number_width, MARGIN_MM, number_width, NEIGHBOUR_MM),
                                text=text)
        add_neighbours(layout, main, len(cells), text)
        band = corner + sheet[1] + GRID_LABEL_MM + NEIGHBOUR_MM + GAP_MM
        seen = QgsRectangle(min(c[0] for c in cells), min(c[1] for c in cells), max(c[2] for c in cells), max(c[3] for c in cells))
        legend = layout_kit.legend_entries(b.project, main, seen)                    # the classes of every sheet
        layout_kit.add_legend(layout, legend, (MARGIN_MM, band, width - 2 * MARGIN_MM - SCALE_COLUMN_MM, BAND_MM - CREDIT_MM - 1), T)
        layout_kit.add_scale_bar(layout, main, SCALE_BAR_MM, FURNITURE_ROLE, at_mm=(width - MARGIN_MM - SCALE_COLUMN_MM + GAP_MM, band + 1),
                                 text=text, decimal=DECIMAL_MARK)
        layout_kit.add_credit(layout, credit_line(b.ds), (MARGIN_MM, band + BAND_MM - CREDIT_MM, width - 2 * MARGIN_MM, CREDIT_MM), T)
        # the overview: the title, the whole area below it with the sheet cut
        overview = layout_kit.new_layout(b.project, OVERVIEW, FORMAT, b.paper, ground=b.ground)
        title = layout_kit.text_item(overview, PRODUCT, layout_kit.furniture_format(T, b.project, "title"))
        title_width, title_height = layout_kit.item_mm(title)
        if title_width > width - 2 * MARGIN_MM + layout_kit.FIT_MM:
            raise RuntimeError(f"the title {PRODUCT!r} is {title_width - (width - 2 * MARGIN_MM):.1f} mm wider than the page between its margins")
        title.setId("title")
        overview.addLayoutItem(title)
        layout_kit.place(title, MARGIN_MM, MARGIN_MM)
        box = (MARGIN_MM, MARGIN_MM + title_height + GAP_MM, width - 2 * MARGIN_MM, height - 2 * MARGIN_MM - title_height - GAP_MM)
        scale = overview_scale(max(seen.width() / box[2], seen.height() / box[3]) * 1000)
        centre, half = seen.center(), (box[2] * scale / 2000, box[3] * scale / 2000)       # an extent of the box's shape: the map keeps the box
        around = QgsRectangle(centre.x() - half[0], centre.y() - half[1], centre.x() + half[0], centre.y() + half[1])
        area = layout_kit.map_item(overview, "overview map", box, around, scale, layout_kit.inset_layers(b.project, drawn))
        add_sheet_cut(overview, area, coverage, layout_kit.furniture_format(T, b.project, "title"), colour, expression, b.paper, b.ground)
        # the register: the names with their page and cell
        index = layout_kit.new_layout(b.project, REGISTER, FORMAT, b.paper, ground=b.ground)
        names, unnamed = register(index_layers(b), cells, sheet, b.crs)
        index_pages = grid_index.add_index(index, names, (MARGIN_MM, MARGIN_MM, width - 2 * MARGIN_MM, height - 2 * MARGIN_MM), text,
                                           columns=INDEX_COLUMNS, title=INDEX_TITLE)
    except KeyError as error:                        # a class the map draws has no legend text (or a rule no class)
        raise Stop(1, f"error: legend: {error.args[0]}") from None
    except (ValueError, RuntimeError) as error:
        raise Stop(1, f"error: {error}") from None
    b.pages = {"overview": 1, "sheets": len(cells), "index": index_pages}
    b.log += [f"stage 4: atlas of {counted(len(cells), 'sheet')} ({columns} x {rows}), overview, register {grid_index.summary(names, unnamed)}",
              f"layouts: {OVERVIEW} (1:{scale:g}); {PRODUCT} ({FORMAT}, {width:g} x {height:g} mm, sheets of {sheet[0]:g} x {sheet[1]:g} mm "
              f"overlapping by {OVERLAP_MM:g} mm, grid {grid.columns} x {grid.rows}, {len(legend)} legend entries); "
              f"{REGISTER} ({counted(index_pages, 'page')})"]


def source_lines(ds: dict) -> list:
    """The data source of every layer: `layer <id>`, then its licence, attribution and fetch command (a command of several
    lines indented under the first), its `use` (any, private or non-commercial) and, when `prepare` is a processing model,
    `prepare: model <path> <parameters>` (the parameters as one JSON object)."""
    import datasources
    lines = []
    for entry in ds["layers"]:
        fetch = str(entry.get("fetch", "")).strip().splitlines() or [""]
        lines += [f"layer {entry.get('id')}", f"  licence: {entry.get('licence')}", f"  attribution: {entry.get('attribution')}",
                  f"  fetch: {fetch[0]}", *(f"    {line}" for line in fetch[1:]), f"  use: {datasources.layer_use(entry)}"]
        prepare = entry.get("prepare")
        if isinstance(prepare, dict):                  # a model, not shell text
            lines.append(f"  prepare: model {prepare.get('model')} {json.dumps(prepare.get('parameters') or {}, ensure_ascii=False)}")
    return lines


def unite(folder: str, pages: dict) -> list:
    """The three PDFs of `folder` as one, <name>.pdf, in the order of PARTS (qgis_run.unite_pdfs) → the line that says so; without
    pdfunite nothing is written and the line is `not checked: pdfunite missing, three PDFs written`. `pages` is {part: its pages}.
    RuntimeError when pdfunite fails."""
    if not qgis_run.unite_pdfs([os.path.join(folder, f"{NAME}-{part}.pdf") for part in PARTS], os.path.join(folder, f"{NAME}.pdf")):
        return ["not checked: pdfunite missing, three PDFs written"]
    index = "index" if pages["index"] == 1 else f"index on {pages['index']} pages"
    return [f"wrote export/{NAME}.pdf ({sum(pages.values())} pages: overview, {counted(pages['sheets'], 'sheet')}, {index})"]


def stage5(b) -> None:
    """The export: a PDF of each layout through qgis_run.export_pdf (vector, text as outlines; no PDF while a layer is missing or
    empty, MAY_BE_EMPTY names the ones that may be), the three as one when pdfunite is there, a PNG per sheet at EXPORT_DPI, the
    test sheet of the atlas layout (sheet 1; testsheet.pdf and testsheet.md: what it found, a FAIL or a check it could not make, is
    a line of the build, not a stop), and export.log: this build's log and the data sources."""
    import testsheet
    folder = os.path.join(ROOT, "export")
    os.makedirs(folder, exist_ok=True)
    own = {f"{NAME}.pdf", *(f"{NAME}-{part}.pdf" for part in PARTS), f"{NAME}.png", "testsheet.pdf", "testsheet.md", "export.log"}
    for name in os.listdir(folder):                    # what an earlier build left (also the sheets of a longer atlas): none beside a refusal
        if name in own or re.fullmatch(re.escape(NAME) + r"_\d+\.png", name):
            os.remove(os.path.join(folder, name))
    layouts = {"overview": OVERVIEW, "sheets": PRODUCT, "index": REGISTER}
    try:
        for part in PARTS:
            qgis_run.export_pdf(b.project, layouts[part], os.path.join(folder, f"{NAME}-{part}.pdf"), may_be_empty=MAY_BE_EMPTY)
            b.log.append(f"wrote export/{NAME}-{part}.pdf ({counted(b.pages[part], 'page')})")
        b.log += unite(folder, b.pages)
        count = qgis_run.render_layout(b.project, PRODUCT, os.path.join(folder, f"{NAME}.png"), EXPORT_DPI, background=b.background)
        report = testsheet.build(b.project, PRODUCT, b.T, os.path.join(folder, "testsheet.pdf"), commit=testsheet.git_commit(ROOT),
                                 may_be_empty=MAY_BE_EMPTY)
    except RuntimeError as error:
        raise Stop(1, f"error: {error}") from None
    b.log += [f"wrote export/{png_range(NAME, count)} ({EXPORT_DPI} dpi)", *testsheet.summary(report, "export/testsheet.pdf"),
              "wrote export/export.log"]
    with open(os.path.join(folder, "export.log"), "w", encoding="utf-8") as f:
        f.write("\n".join([*b.log, "", "data sources:", *source_lines(b.ds)]) + "\n")


STAGES = {1: stage1, 2: stage2, 3: stage3, 4: stage4, 5: stage5}


def build(args) -> list:
    """Run stages 1 to args.stage, render the preview, save the project → the lines to print."""
    qgis_run.start()
    import datasources
    from qgis.core import QgsRectangle
    try:
        ds = datasources.load(os.path.join(ROOT, "data-sources.yaml"))
    except (OSError, SystemExit, datasources.yaml.YAMLError) as error:
        raise Stop(1, f"error: cannot read data-sources.yaml: {getattr(error, 'strerror', None) or error}") from None
    b = types.SimpleNamespace(ds=ds, tokens=args.tokens, log=[], theme=None, pages=None)
    stages = os.path.join(ROOT, "stages")
    # the previews an earlier run of this stage left (also the sheets of a longer atlas): none beside a refusal or a shorter atlas
    for name in os.listdir(stages) if os.path.isdir(stages) else []:
        if re.fullmatch(re.escape(str(args.stage)) + r"(_\d+)?\.png", name):
            os.remove(os.path.join(stages, name))
    for number in range(1, args.stage + 1):
        STAGES[number](b)
    os.makedirs(stages, exist_ok=True)
    png = os.path.join(stages, f"{args.stage}.png")
    count = 1
    try:
        if args.stage >= 4 and not args.bbox:                       # the atlas, one image per sheet
            count = qgis_run.render_layout(b.project, PRODUCT, png, DPI, background=b.background)
        else:                                                       # the map, or a probe of one area of it
            area = args.bbox or b.extent
            width_mm, height_mm = ((area[2] - area[0]) / b.scale * 1000, (area[3] - area[1]) / b.scale * 1000)
            qgis_run.render_map(b.project, QgsRectangle(*area), width_mm, height_mm, DPI, png, b.theme)
    except RuntimeError as error:
        raise Stop(1, f"error: {error}") from None
    out = os.path.abspath(args.out)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    if not b.project.write(out):
        raise Stop(1, f"error: cannot write {out}")
    return [*b.log, f"wrote stages/{png_range(str(args.stage), count)}", f"wrote {os.path.basename(out)}"]


def main(argv: list = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    args = parse(argv)
    reason = refuse_out(args.out)
    if reason:
        print(f"error: {reason}")
        return 1
    if qgis_run.no_qgis() or importlib.util.find_spec("qgis") is None:    # not QGIS's Python: run this file again with it
        prefix = qgis_run.find_qgis_python()
        if prefix is None or os.environ.get(REEXEC):
            print(qgis_run.missing_message())
            return qgis_run.NO_QGIS_EXIT
        return subprocess.call([*prefix, os.path.abspath(__file__), *argv], env={**os.environ, REEXEC: "1"})
    try:
        for line in build(args):
            print(line)
    except Stop as stop:
        for line in stop.lines:
            print(line)
        return stop.code
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
