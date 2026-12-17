#!/usr/bin/env python3
"""Build the QGIS project `{{name}}.qgz` ({{product}}, {{format}}, {{scale}}, {{crs}}) in stages. This file belongs to the project: change it.

Needs: QGIS's Python (run it with any Python: it finds QGIS's and runs itself again with it), PyYAML and numpy (QGIS's Python
brings both). The kanevas scripts it uses are in SKILL_SCRIPTS below (set when the project was created; the environment variable
KANEVAS_SCRIPTS overrides it; when neither holds them it stops with one line and exit 3: README.md, *When kanevas moves*).

    python3 build_project.py --stage N [--out {{name}}.qgz] [--bbox xmin,ymin,xmax,ymax] [--tokens {{tokens}}] [--atlas]

Each stage builds on the ones before it, from the data, every time, and writes stages/<N>.png (a preview of the whole map at
100 dpi, from stage 4 on of the whole sheet; or of --bbox: a probe of one area of the map at the scale of the sheet) and the project.
The previews an earlier run of stage N left (stages/<N>.png, <N>_2.png, …) are removed first.

    1  floors (check_floors), the layers of data-sources.yaml in drawing order, the project CRS, the extent
       (frame.json when there is one, else project.extent of data-sources.yaml)
    2  build_assets (design/build/: palette, variables, styles), the token variables, one style per layer and a greyscale
       one, the ground, the three map themes print, screen and greyscale; logs `else: <n> feature(s) in <layer>`
    3  labels on; logs `knockout: <n> layer(s)` for the layers whose labels are knocked out of the lines in print
       (a type role with knockout: true; the masks are in the styles of design/build/styles/)
    4  the layout "{{product}}" ({{format}}): the main map (theme print), the inset when the tokens have an inset rule
       ($extensions inset), the scale bar, the legend of what the map draws, the credit line from the attributions
    5  the export: export/{{name}}.pdf (vector; refused while a layer is missing or empty, see MAY_BE_EMPTY), export/{{name}}.png
       at 150 dpi, export/testsheet.pdf and export/testsheet.md (the test sheet: the layout with a check page and a greyscale page,
       measured in its PDF; a check that needs a tool you do not have is named `not checked`) and export/export.log (this build's
       log and, per layer, its licence, attribution, fetch, `use` and, for a processing model, `prepare: model <path> <parameters>`)

With --atlas stage 4 lays out a series of sheets instead of one: the map of the layout is one sheet at the scale of the map, a grid
of sheets (stages/sheets.gpkg, overlapping by OVERLAP_MM) covers the extent, every page of the PDF is one sheet with its number "n / total"
above the map, the inset becomes an overview that outlines the current sheet, and the legend lists the classes of all sheets. The PNGs
are one per sheet (<name>.png, <name>_2.png, …).

It writes the project file, stages/ (the previews, the ground layer stages/ground.gpkg and with --atlas the sheet grid), in stage 2 what build_assets writes
to design/build/, and in stage 5 export/. It never writes a project named meine-*: that is the project you make by hand.
Where the furniture goes is set by the constants below (the sheet geometry): change them, they are this project's.

For a Ruby reader: `def f(x: int) -> str:` only annotates types; `sys.exit(n)` is `exit n`; `raise Stop(...)` / `except Stop as s:`
is `raise` / `rescue`; `argparse` is OptionParser; `types.SimpleNamespace` is an OpenStruct.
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
PRODUCT = "{{product}}"                      # the product of the tokens: the name of the layout
FORMAT = "{{format}}"                        # its sheet: A0 to A6 (portrait or landscape) or "<width>x<height> mm"
TOKENS = "{{tokens}}"
SKILL_SCRIPTS = os.environ.get("KANEVAS_SCRIPTS") or "{{skill_scripts}}"   # kanevas scripts/; KANEVAS_SCRIPTS overrides it
ROOT = os.path.dirname(os.path.abspath(__file__))
RESERVED = "meine-"
REEXEC = "KANEVAS_REEXEC"                    # set in the child that runs this file again with QGIS's Python
DPI = 100                                    # of the previews
EXPORT_DPI = 150                             # of export/<name>.png
# The sheet, in mm. The map's top-left corner sits at the margin. The inset goes to the right of the map, the band of legend,
# scale bar and credit line below it; where the sheet has no room for them beside the map (a map that fills the sheet) they
# move onto the map, on a panel of paper.
MARGIN_MM = 10
OVERLAP_MM = 10                              # --atlas: neighbouring sheets overlap by this much on paper
GAP_MM = 5                                   # between the map and the furniture
INSET_MM = (32, 32)                          # width, height of the inset
BAND_MM = 25                                 # the height of the band: the legend and the scale bar, the credit line under them
SCALE_COLUMN_MM = 55                         # the scale bar's part of the band, on the right
SCALE_BAR_MM = 40                            # the longest scale bar: it is cut to a round length
DECIMAL_MARK = "."                           # of the scale bar's numbers (0.5 km); "," for a German sheet
CREDIT_MM = 4                                # the credit line, the last line of the band
FURNITURE_ROLE = "role.text.primary"         # the colour of the inset frame and the scale bar
MAY_BE_EMPTY = ()                            # ids of layers that may be empty on this sheet; any other empty layer stops the export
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
    parser.add_argument("--atlas", action="store_true", help="from stage 4: a series of sheets over the extent, one PDF page per sheet")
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


def data_extent(b) -> tuple:
    """(xmin, ymin, xmax, ymax) in the project CRS of all data layers together: what the inset shows."""
    from qgis.core import QgsCoordinateTransform, QgsRectangle
    total = QgsRectangle()
    total.setNull()
    for layer in b.layers.values():
        extent = layer.extent()
        if layer.crs() != b.crs:
            extent = QgsCoordinateTransform(layer.crs(), b.crs, b.project).transformBoundingBox(extent)
        total.combineExtentWith(extent)
    return total.xMinimum(), total.yMinimum(), total.xMaximum(), total.yMaximum()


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


def stage4(b) -> None:
    """The layout: the page, the main map in the theme print, the inset (when the tokens have an inset rule), the legend of what
    the map draws, the scale bar, the credit line; panels of paper behind the furniture (see the sheet geometry at the top).
    With --atlas the main map is one sheet of a grid over the extent, the atlas pages it, and the inset is the overview."""
    import frame_gate
    import layout_kit
    from qgis.core import QgsRectangle
    from tokens_io import ext
    T = b.T
    rule = ext(T.data).get("inset")
    rule = rule.get("rule") if isinstance(rule, dict) else None
    word = "overview" if b.atlas else "inset"
    inset = f"no {word} (the tokens have no inset rule)"
    atlas = ""
    try:
        width, height = layout_kit.page_size(FORMAT)
        b.background = layout_kit.paper_colour(b.project, b.paper, b.ground)[0]       # what the PNGs of the sheet lie on
        layout = layout_kit.new_layout(b.project, PRODUCT, FORMAT, b.paper, ground=b.ground)
        drawn = b.project.mapThemeCollection().mapThemeVisibleLayers("print")
        seen = QgsRectangle(*b.extent)                                                # what the legend is made from
        shown = b.extent                                                              # what the main map shows
        if b.atlas:                                                                   # the map is a sheet: what is left of the page
            sheet = (width - 2 * MARGIN_MM - (GAP_MM + INSET_MM[0] if rule else 0), height - 2 * MARGIN_MM - GAP_MM - BAND_MM)
            columns, rows, cells = layout_kit.grid_cells(b.extent, sheet, b.scale, OVERLAP_MM)
            seen = QgsRectangle(min(c[0] for c in cells), min(c[1] for c in cells), max(c[2] for c in cells), max(c[3] for c in cells))
            shown = cells[0]
        main = layout_kit.add_main_map(layout, shown, b.scale, drawn, at_mm=(MARGIN_MM, MARGIN_MM), theme="print")
        size = main.sizeWithUnits()
        right = min(MARGIN_MM + size.width() + GAP_MM, width - MARGIN_MM - INSET_MM[0])
        band = min(MARGIN_MM + size.height() + GAP_MM, height - MARGIN_MM - BAND_MM)
        box = (right, MARGIN_MM, *INSET_MM) if rule else None
        if rule:
            layout_kit.add_panel(layout, box, b.paper, b.ground)
        if rule and not b.atlas:
            bbox = data_extent(b)
            _, fits, needed = frame_gate.inset_extent(bbox, INSET_MM, b.scale)
            scale = b.scale if fits else layout_kit.nice(needed, up=True)      # the map's scale when the data fits, else a round one
            layout_kit.add_inset(layout, box, bbox, scale, drawn, FURNITURE_ROLE)
            inset = f"inset 1:{scale:g}"
        layout_kit.add_panel(layout, (MARGIN_MM, band, width - 2 * MARGIN_MM, BAND_MM), b.paper, b.ground)
        if b.atlas:
            coverage = layout_kit.atlas_grid(b.extent, sheet, b.scale, OVERLAP_MM, b.crs, os.path.join(ROOT, "stages", "sheets.gpkg"))
            layout_kit.enable_atlas(layout, main, coverage, overview_box_mm=box, frame_role=FURNITURE_ROLE,
                                    text=layout_kit.furniture_format(T, b.project, "legend"))
            b.sheets = coverage.featureCount()
            atlas = f", atlas of {counted(b.sheets, 'sheet')} ({columns} x {rows}, overlap {OVERLAP_MM:g} mm)"
            if rule:
                inset = f"overview 1:{layout.itemById('inset').scale():g}"
        entries = layout_kit.legend_entries(b.project, main, seen)
        layout_kit.add_legend(layout, entries, (MARGIN_MM, band, width - 2 * MARGIN_MM - SCALE_COLUMN_MM, BAND_MM - CREDIT_MM - 1), T)
        layout_kit.add_scale_bar(layout, main, SCALE_BAR_MM, FURNITURE_ROLE, at_mm=(width - MARGIN_MM - SCALE_COLUMN_MM + GAP_MM, band + 1),
                                 text=layout_kit.furniture_format(T, b.project, "legend"), decimal=DECIMAL_MARK)
        layout_kit.add_credit(layout, credit_line(b.ds), (MARGIN_MM, band + BAND_MM - CREDIT_MM, width - 2 * MARGIN_MM, CREDIT_MM), T)
    except KeyError as error:                        # a class the map draws has no legend text (or a rule no class)
        raise Stop(1, f"error: legend: {error.args[0]}") from None
    except (ValueError, RuntimeError) as error:
        raise Stop(1, f"error: {error}") from None
    b.log.append(f"stage 4: layout {PRODUCT} ({FORMAT}, {width:g} x {height:g} mm), {len(entries)} legend entries, {inset}{atlas}")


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
    MAY_BE_EMPTY names the ones that may be), the PNG at EXPORT_DPI, the test sheet (testsheet.pdf and testsheet.md: what it
    found, a FAIL or a check it could not make, is a line of the build, not a stop), and export.log: this build's log and the
    data sources."""
    import testsheet
    folder = os.path.join(ROOT, "export")
    os.makedirs(folder, exist_ok=True)
    pdf, png = (os.path.join(folder, f"{NAME}.{suffix}") for suffix in ("pdf", "png"))
    for name in os.listdir(folder):                    # what an earlier build left (also the sheets of a longer atlas): none beside a refusal
        if name in (f"{NAME}.pdf", f"{NAME}.png", "testsheet.pdf", "testsheet.md", "export.log") or re.fullmatch(re.escape(NAME) + r"_\d+\.png", name):
            os.remove(os.path.join(folder, name))
    try:
        qgis_run.export_pdf(b.project, PRODUCT, pdf, may_be_empty=MAY_BE_EMPTY)
        count = qgis_run.render_layout(b.project, PRODUCT, png, EXPORT_DPI, background=b.background)
        report = testsheet.build(b.project, PRODUCT, b.T, os.path.join(folder, "testsheet.pdf"), commit=testsheet.git_commit(ROOT),
                                 may_be_empty=MAY_BE_EMPTY)
    except RuntimeError as error:
        raise Stop(1, f"error: {error}") from None
    pages = f" ({counted(b.sheets, 'page')})" if b.atlas else ""
    b.log += [f"wrote export/{NAME}.pdf{pages}", f"wrote export/{png_range(NAME, count)} ({EXPORT_DPI} dpi)",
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
    b = types.SimpleNamespace(ds=ds, tokens=args.tokens, log=[], theme=None, atlas=args.atlas, sheets=None)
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
        if args.stage >= 4 and not args.bbox:                       # the sheet (with --atlas one image per sheet)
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
