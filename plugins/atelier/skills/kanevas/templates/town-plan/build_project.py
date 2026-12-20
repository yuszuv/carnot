#!/usr/bin/env python3
"""Build the QGIS project `{{name}}.qgz`, a town plan with a street index ({{product}}, {{format}}, {{scale}}, {{crs}}), in stages.
This file belongs to the project: change it.

Needs: QGIS's Python (run it with any Python: it finds QGIS's and runs itself again with it), PyYAML and numpy (QGIS's Python
brings both). The kanevas scripts it uses are in SKILL_SCRIPTS below (set when the project was created; the environment variable
KANEVAS_SCRIPTS overrides it; when neither holds them it stops with one line and exit 3: README.md, *When kanevas moves*).

    python3 build_project.py --stage N [--out {{name}}.qgz] [--bbox xmin,ymin,xmax,ymax] [--tokens {{tokens}}]

Each stage builds on the ones before it, from the data, every time, and writes stages/<N>.png (a preview of the whole map at
100 dpi, from stage 4 on of every page of the layout: <N>.png, <N>_2.png, …; or of --bbox: a probe of one area of the map at the
scale of the plan) and the project. The previews an earlier run of stage N left (stages/<N>.png, <N>_2.png, …) are removed first.

    1  floors (check_floors), the layers of data-sources.yaml in drawing order, the project CRS, the extent
       (frame.json when there is one, else project.extent of data-sources.yaml, the least area: with FILL_PAGE it grows
       about its centre to the map box of page 1, logs `extent grown to the map box …`); logs `data ends inside the frame …`
       with the sides and their mm where all the data end before the frame (a line, not a stop)
    2  build_assets (design/build/: palette, variables, styles), the token variables, one style per layer and a greyscale
       one, the ground, the three map themes print, screen and greyscale; logs `else: <n> feature(s) in <layer>`
    3  labels on; logs `knockout: <n> layer(s)` for the layers whose labels are knocked out of the lines in print
       (a type role with knockout: true; the masks are in the styles of design/build/styles/)
    4  the layout "{{product}}" ({{format}}), two pages and more: page 1 the map (theme print) with its grid, cells of about
       CELL_MM, letters across and numbers down in a margin of GRID_LABEL_MM; page 2 the title, the legend of what the map draws,
       the scale bar, the credit line from the attributions, and below them the index: the names of the layers with labels
       (INDEX_LAYERS) and their cells, in INDEX_COLUMNS columns, going on on pages after it as long as it needs; logs the pages,
       the grid and the names (and the features without a name), and `not labelled on the map: <name> (<layer>), …` for the
       names of the index the map leaves without a label (a line, not a stop)
    5  the export: export/{{name}}.pdf (vector, every page; refused while a layer is missing or empty, see MAY_BE_EMPTY),
       export/{{name}}.png and {{name}}_2.png, … (one per page) at 150 dpi, export/testsheet.pdf and export/testsheet.md (the
       test sheet: the layout's pages, then a check page and the map of page 1 in greyscale, measured in its PDF; a check that
       needs a tool you do not have is named `not checked`) and export/export.log (this build's log and, per layer, its licence,
       attribution, fetch, `use` and, for a processing model, `prepare: model <path> <parameters>`)

It writes the project file, stages/ (the previews and the ground layer stages/ground.gpkg), in stage 2 what build_assets writes
to design/build/, and in stage 5 export/. It never writes a project named meine-*: that is the project you make by hand.
Where things go is set by the constants below (the plan geometry): change them, they are this project's.

For a Ruby reader: `def f(x: int) -> str:` only annotates types; `sys.exit(n)` is `exit n`; `raise Stop(...)` / `except Stop as s:`
is `raise` / `rescue`; `argparse` is OptionParser; `types.SimpleNamespace` is an OpenStruct; a tuple `("streets",)` is a frozen
Array of one (the comma makes it a tuple).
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
PRODUCT = "{{product}}"                      # the product of the tokens: the name of the layout and the title on page 2
FORMAT = "{{format}}"                        # its sheet: A0 to A6 (portrait or landscape) or "<width>x<height> mm"
TOKENS = "{{tokens}}"
SKILL_SCRIPTS = os.environ.get("KANEVAS_SCRIPTS") or "{{skill_scripts}}"   # kanevas scripts/; KANEVAS_SCRIPTS overrides it
ROOT = os.path.dirname(os.path.abspath(__file__))
RESERVED = "meine-"
REEXEC = "KANEVAS_REEXEC"                    # set in the child that runs this file again with QGIS's Python
DPI = 100                                    # of the previews
EXPORT_DPI = 150                             # of export/<name>.png
# The plan, in mm. Page 1: the map with its grid labels in a margin around it, the whole inside the page's margin; the map
# box is the page less 2 x (MARGIN_MM + GRID_LABEL_MM) each way (map_box_mm: 267 x 180 mm on A4 landscape). Page 2: the
# title at the margin, the band of legend, scale bar and credit line below it, the index below the band down to the margin.
FILL_PAGE = True                             # the extent of data-sources.yaml is the least area: the map grows to the map box
MARGIN_MM = 10
GAP_MM = 5                                   # below the title, and between the band and the index
BAND_MM = 25                                 # the height of the band: the legend and the scale bar, the credit line under them
SCALE_COLUMN_MM = 55                         # the scale bar's part of the band, on the right
SCALE_BAR_MM = 40                            # the longest scale bar: it is cut to a round length
DECIMAL_MARK = "."                           # of the scale bar's numbers (0.5 km); "," for a German sheet
CREDIT_MM = 4                                # the credit line, the last line of the band
FURNITURE_ROLE = "role.text.primary"         # the colour of the grid and the scale bar
CELL_MM = 40                                 # a grid cell on paper, about: the map is cut into as many as fit best
GRID_LABEL_MM = 5                            # the margin around the map that holds the letters and numbers of the grid
GRID_LINE_MM = 0.2                           # the width of the grid lines
INDEX_COLUMNS = 3                            # the columns of the index
INDEX_LAYERS = ()                            # ids of the layers whose names go into the index; () is every layer with labels
INDEX_TITLE = "Index"                        # the heading of the index; None for none
MAY_BE_EMPTY = ()                            # ids of layers that may be empty on this plan; any other empty layer stops the export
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


# ---------------------------------------------------------------- the frame of page 1 (no QGIS)

def map_box_mm(page: tuple) -> tuple:
    """(width, height) in mm of the map box of a page (width, height): the page less its margin and the margin of the grid
    labels on each side. Stage 1 grows the extent to it, stage 4 checks the map against it."""
    width, height = page
    edge = 2 * (MARGIN_MM + GRID_LABEL_MM)
    return width - edge, height - edge


def grown_extent(extent: list, box_mm: tuple, scale: float) -> list:
    """[xmin, ymin, xmax, ymax]: `extent` grown about its centre to the map box `box_mm` (width, height) at 1:`scale`. An
    extent that already is the box (frame.json) stays as it is, and so does one that is larger than the box in either
    direction: nothing grows then, and stage 4 stops with the sizes."""
    import layout_kit
    xmin, ymin, xmax, ymax = extent
    have = ((xmax - xmin) * 1000 / scale, (ymax - ymin) * 1000 / scale)
    larger = any(mm > box + layout_kit.FIT_MM for mm, box in zip(have, box_mm))
    the_box = all(abs(mm - box) <= layout_kit.FIT_MM for mm, box in zip(have, box_mm))
    if larger or the_box:
        return list(extent)
    x, y = (xmin + xmax) / 2, (ymin + ymax) / 2
    half_width, half_height = (box * scale / 1000 / 2 for box in box_mm)
    return [x - half_width, y - half_height, x + half_width, y + half_height]


def frame_gaps_mm(frame: list, data: list | None, scale: float) -> dict:
    """{"left": mm, "right": mm, "top": mm, "bottom": mm} on paper at 1:`scale`, in that order, for the sides of `frame` where
    `data` (the extent of all the data, both [xmin, ymin, xmax, ymax]) ends more than layout_kit.FIT_MM before it, rounded to
    0.01 mm; {} when the data reach every side, and when there is no data at all (`data` None)."""
    import layout_kit
    if data is None:
        return {}
    metres = {"left": data[0] - frame[0], "right": frame[2] - data[2], "top": frame[3] - data[3], "bottom": data[1] - frame[1]}
    return {side: round(gap * 1000 / scale, 2) for side, gap in metres.items() if gap * 1000 / scale > layout_kit.FIT_MM}


def plain(value: float) -> str:
    """A number as the log writes it: no trailing zeros, no exponent (5799750, 399662.5, 13.5)."""
    return f"{value:.10g}"


def extent_text(extent: list) -> str:
    """[xmin, ymin, xmax, ymax] with plain numbers, to copy into fetch and prepare."""
    return "[" + ", ".join(plain(v) for v in extent) + "]"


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


def data_extent(b) -> list | None:
    """[xmin, ymin, xmax, ymax] in the project CRS around all the data of the layers: the union of their extents, each taken
    into the project CRS. A layer that did not load, has no features or cannot be taken into the CRS counts for nothing (it
    neither moves the union nor stops the build); None when no layer holds data."""
    from qgis.core import QgsCoordinateTransform, QgsCsException, QgsRectangle, QgsVectorLayer
    union = None
    for layer in b.layers.values():
        if not layer.isValid() or (isinstance(layer, QgsVectorLayer) and layer.featureCount() == 0) or layer.extent().isNull():
            continue
        try:
            extent = QgsCoordinateTransform(layer.crs(), b.crs, b.project).transformBoundingBox(layer.extent())
        except QgsCsException:
            continue
        if union is None:
            union = QgsRectangle(extent)
        else:
            union.combineExtentWith(extent)
    return None if union is None else [union.xMinimum(), union.yMinimum(), union.xMaximum(), union.yMaximum()]


def stage1(b) -> None:
    """Floors, the layers in drawing order, the CRS (and the datum shift where the data is in another one), the extent: from
    data-sources.yaml and with FILL_PAGE grown to the map box, and a line when the data end inside it."""
    import check_floors
    import layout_kit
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
    b.log.append(f"{project_value(b.ds, 'name')}: stage 1, {len(b.layers)} layers, floors hold, crs {b.crs.authid() or b.crs.description()}, "
                 f"extent from {source}")
    if source == "data-sources.yaml" and FILL_PAGE:
        try:
            box = map_box_mm(layout_kit.page_size(FORMAT))
        except ValueError as error:
            raise Stop(1, f"error: {error}") from None
        grown = grown_extent(b.extent, box, b.scale)
        if grown != b.extent:
            was = ((b.extent[2] - b.extent[0]) * 1000 / b.scale, (b.extent[3] - b.extent[1]) * 1000 / b.scale)
            b.log.append(f"extent grown to the map box {plain(box[0])} x {plain(box[1])} mm (was {plain(round(was[0], 2))} x "
                         f"{plain(round(was[1], 2))} mm): {extent_text(grown)}")
            b.extent = grown
    gaps = frame_gaps_mm(b.extent, data_extent(b), b.scale)
    if gaps:
        sides = ", ".join(f"{side} {plain(mm)} mm" for side, mm in gaps.items())
        b.log.append(f"data ends inside the frame {extent_text(b.extent)}: {sides}: fetch and prepare for the frame")
    b.project.viewSettings().setDefaultViewExtent(QgsReferencedRectangle(QgsRectangle(*b.extent), b.crs))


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
    """`<base>.png`, or with several pages `<base>.png to <base>_<count>.png` (the names render_layout gives them)."""
    return f"{base}.png" if count == 1 else f"{base}.png to {os.path.basename(base)}_{count}.png"


def index_sources(ds: dict) -> list:
    """[(layer id, name field)] of the layers whose names go into the index: every layer with `labels` in data-sources.yaml (its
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
            raise Stop(1, f"error: index: layer {layer_id} has no field {field} (labels.field in data-sources.yaml)")
        found.append((layer, field))
    return found


def stage4(b) -> None:
    """The layout: page 1 the map in the theme print with its grid; page 2 the title, the legend of what the map draws, the scale
    bar, the credit line and below them the index of the names, which adds pages after page 2 when it needs them (see the plan
    geometry at the top). The map is rendered once more at EXPORT_DPI to find the names of the index it leaves without a label."""
    import grid_index
    import layout_kit
    import qgis_project
    from qgis.core import QgsRectangle
    from tokens_io import variable_name
    T = b.T
    try:
        width, height = layout_kit.page_size(FORMAT)
        b.background = layout_kit.paper_colour(b.project, b.paper, b.ground)[0]       # what the PNGs of the pages lie on
        layout = layout_kit.new_layout(b.project, PRODUCT, FORMAT, b.paper, ground=b.ground)
        text = layout_kit.furniture_format(T, b.project, "legend")                    # grid labels, scale bar, index: no halo (E3)
        # page 1: the map and its grid, the grid labels in their margin around it, all inside the page's margin
        corner = MARGIN_MM + GRID_LABEL_MM
        map_mm = ((b.extent[2] - b.extent[0]) / b.scale * 1000, (b.extent[3] - b.extent[1]) / b.scale * 1000)
        box = map_box_mm((width, height))
        if map_mm[0] > box[0] + layout_kit.FIT_MM or map_mm[1] > box[1] + layout_kit.FIT_MM:
            raise ValueError(f"the map is {map_mm[0]:.1f} x {map_mm[1]:.1f} mm at 1:{b.scale:g}; with its grid labels and the margins it "
                             f"needs {map_mm[0] + width - box[0]:.1f} x {map_mm[1] + height - box[1]:.1f} mm, the page is {width:g} x "
                             f"{height:g} mm: make the extent smaller or the sheet larger")
        drawn = b.project.mapThemeCollection().mapThemeVisibleLayers("print")
        main = layout_kit.add_main_map(layout, b.extent, b.scale, drawn, at_mm=(corner, corner), theme="print")
        shown = main.extent()
        grid = grid_index.grid_for((shown.xMinimum(), shown.yMinimum(), shown.xMaximum(), shown.yMaximum()), map_mm, CELL_MM)
        colour, expression = qgis_project.project_colour(b.project, variable_name(FURNITURE_ROLE), "the grid colour")
        grid_index.add_grid(layout, main, grid, text, colour, expression, GRID_LINE_MM, GRID_LABEL_MM)
        # page 2: the title, the band of legend, scale bar and credit line, the index below it
        top = layout_kit.add_page(layout)
        title = layout_kit.text_item(layout, PRODUCT, layout_kit.furniture_format(T, b.project, "title"))
        title_width, title_height = layout_kit.item_mm(title)
        if title_width > width - 2 * MARGIN_MM + layout_kit.FIT_MM:
            raise RuntimeError(f"the title {PRODUCT!r} is {title_width - (width - 2 * MARGIN_MM):.1f} mm wider than the page between its margins")
        title.setId("title")
        layout.addLayoutItem(title)
        layout_kit.place(title, MARGIN_MM, top + MARGIN_MM)
        band = top + MARGIN_MM + title_height + GAP_MM
        legend = layout_kit.legend_entries(b.project, main, QgsRectangle(*b.extent))
        layout_kit.add_legend(layout, legend, (MARGIN_MM, band, width - 2 * MARGIN_MM - SCALE_COLUMN_MM, BAND_MM - CREDIT_MM - 1), T)
        layout_kit.add_scale_bar(layout, main, SCALE_BAR_MM, FURNITURE_ROLE, at_mm=(width - MARGIN_MM - SCALE_COLUMN_MM + GAP_MM, band + 1),
                                 text=text, decimal=DECIMAL_MARK)
        layout_kit.add_credit(layout, credit_line(b.ds), (MARGIN_MM, band + BAND_MM - CREDIT_MM, width - 2 * MARGIN_MM, CREDIT_MM), T)
        names, unnamed = grid_index.index_entries(index_layers(b), grid, crs=b.crs)
        below = band + BAND_MM + GAP_MM
        index_pages = grid_index.add_index(layout, names, (MARGIN_MM, below, width - 2 * MARGIN_MM, top + height - MARGIN_MM - below), text,
                                           columns=INDEX_COLUMNS, title=INDEX_TITLE)
    except KeyError as error:                        # a class the map draws has no legend text (or a rule no class)
        raise Stop(1, f"error: legend: {error.args[0]}") from None
    except (ValueError, RuntimeError) as error:
        raise Stop(1, f"error: {error}") from None
    b.pages = 1 + index_pages
    index = "index" if index_pages == 1 else f"index on {index_pages} pages"
    b.log.append(f"stage 4: layout {PRODUCT} ({FORMAT}, {width:g} x {height:g} mm, {counted(b.pages, 'page')}: map, {index}), "
                 f"{len(legend)} legend entries, grid {grid.columns} x {grid.rows}, index {grid_index.summary(names, unnamed)}")
    missing = grid_index.unlabelled_line(grid_index.unlabelled(names, grid_index.placed_labels(main, EXPORT_DPI)))
    if missing:
        b.log.append(missing)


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


def stage5(b) -> None:
    """The export: the PDF through qgis_run.export_pdf (vector, text as outlines; no PDF while a layer is missing or empty,
    MAY_BE_EMPTY names the ones that may be), a PNG per page at EXPORT_DPI, the test sheet (testsheet.pdf and testsheet.md: what it
    found, a FAIL or a check it could not make, is a line of the build, not a stop), and export.log: this build's log and the
    data sources."""
    import testsheet
    folder = os.path.join(ROOT, "export")
    os.makedirs(folder, exist_ok=True)
    pdf, png = (os.path.join(folder, f"{NAME}.{suffix}") for suffix in ("pdf", "png"))
    for name in os.listdir(folder):                    # what an earlier build left (also the pages of a longer index): none beside a refusal
        if name in (f"{NAME}.pdf", f"{NAME}.png", "testsheet.pdf", "testsheet.md", "export.log") or re.fullmatch(re.escape(NAME) + r"_\d+\.png", name):
            os.remove(os.path.join(folder, name))
    try:
        qgis_run.export_pdf(b.project, PRODUCT, pdf, may_be_empty=MAY_BE_EMPTY)
        count = qgis_run.render_layout(b.project, PRODUCT, png, EXPORT_DPI, background=b.background)
        report = testsheet.build(b.project, PRODUCT, b.T, os.path.join(folder, "testsheet.pdf"), commit=testsheet.git_commit(ROOT),
                                 may_be_empty=MAY_BE_EMPTY)
    except RuntimeError as error:
        raise Stop(1, f"error: {error}") from None
    b.log += [f"wrote export/{NAME}.pdf ({counted(b.pages, 'page')})", f"wrote export/{png_range(NAME, count)} ({EXPORT_DPI} dpi)",
              *testsheet.summary(report, "export/testsheet.pdf"), "wrote export/export.log"]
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
    # the previews an earlier run of this stage left (also the pages of a longer index): none beside a refusal or a shorter index
    for name in os.listdir(stages) if os.path.isdir(stages) else []:
        if re.fullmatch(re.escape(str(args.stage)) + r"(_\d+)?\.png", name):
            os.remove(os.path.join(stages, name))
    for number in range(1, args.stage + 1):
        STAGES[number](b)
    os.makedirs(stages, exist_ok=True)
    png = os.path.join(stages, f"{args.stage}.png")
    count = 1
    try:
        if args.stage >= 4 and not args.bbox:                       # the layout, one image per page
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
