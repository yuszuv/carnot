#!/usr/bin/env python3
"""Build the QGIS project `{{name}}.qgz` ({{product}}, {{format}}, {{scale}}, {{crs}}) in stages. This file belongs to the project: change it.

Needs: QGIS's Python (run it with any Python: it finds QGIS's and runs itself again with it), PyYAML and numpy (QGIS's Python
brings both). The kanevas scripts it uses are in the folder below (set when the project was created).

    python3 build_project.py --stage N [--out {{name}}.qgz] [--bbox xmin,ymin,xmax,ymax] [--tokens {{tokens}}]

Each stage builds on the ones before it, from the data, every time, and writes stages/<N>.png (a preview of the whole sheet at
100 dpi, or of --bbox: a probe of one area at the scale of the sheet) and the project.

    1  floors (check_floors), the layers of data-sources.yaml in drawing order, the project CRS, the extent
       (frame.json when there is one, else project.extent of data-sources.yaml)
    2  build_assets (design/build/: palette, variables, styles), the token variables, one style per layer and a greyscale
       one, the ground, the three map themes print, screen and greyscale; logs `else: <n> feature(s) in <layer>`
    3  labels on
    (4 and 5, the layout and the export, are not in this template yet)

It writes the project file, stages/ (the previews and the ground layer, stages/ground.gpkg) and, in stage 2, what build_assets writes
to design/build/. It never writes a project named meine-*: that is the project you make by hand.

For a Ruby reader: `def f(x: int) -> str:` only annotates types; `sys.exit(n)` is `exit n`; `raise Stop(...)` / `except Stop as s:`
is `raise` / `rescue`; `argparse` is OptionParser; `types.SimpleNamespace` is an OpenStruct.
"""
import argparse
import importlib.util
import json
import math
import os
import subprocess
import sys
import types

NAME = "{{name}}"
TOKENS = "{{tokens}}"
SKILL_SCRIPTS = "{{skill_scripts}}"
ROOT = os.path.dirname(os.path.abspath(__file__))
RESERVED = "meine-"
REEXEC = "KANEVAS_REEXEC"                    # set in the child that runs this file again with QGIS's Python
DPI = 100                                    # of the previews
LAST_STAGE = 3                               # stages 4 and 5 come with the layout and the export
sys.path.insert(0, SKILL_SCRIPTS)
import qgis_run  # noqa: E402  (stdlib only until QGIS starts)


class Stop(Exception):
    """The build stops with this exit code; `lines` is what to say."""
    def __init__(self, code: int, *lines: str):
        super().__init__(lines[0] if lines else "")
        self.code, self.lines = code, lines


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
    parser.add_argument("--stage", type=int, required=True, choices=[1, 2, 3, 4, 5], metavar="N", help="1 to 5; 1 to 3 are built")
    parser.add_argument("--out", default=os.path.join(ROOT, f"{NAME}.qgz"), help=f"the project file (default {NAME}.qgz next to this file); never meine-*")
    parser.add_argument("--bbox", type=bbox_type, help="xmin,ymin,xmax,ymax in the project CRS: render only this area (a probe)")
    parser.add_argument("--tokens", default=TOKENS, help=f"tokens.json (default {TOKENS}); build_assets writes into design/build/ of this project")
    return parser.parse_args(argv)


def path_in_project(path: str) -> str:
    return path if os.path.isabs(path) else os.path.join(ROOT, path)


# ---------------------------------------------------------------- the stages; `b` is what they build on

def project_crs(ds: dict):
    from qgis.core import QgsCoordinateReferenceSystem
    text = ds["project"]["crs"]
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
    extent = ds["project"]["extent"]
    if not (isinstance(extent, list) and len(extent) == 4 and all(isinstance(v, (int, float)) for v in extent)):
        raise Stop(1, "error: data-sources.yaml: project.extent must be four numbers [xmin, ymin, xmax, ymax]")
    scale = ds["project"]["scale"]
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
    b.project.setTitle(b.ds["project"]["name"])
    b.layers = qgis_project.add_layers(b.project, b.ds, ROOT)
    pinned = []
    for layer in b.layers.values():
        source = layer.crs()
        if layer.isValid() and source != b.crs and source.authid() not in pinned:
            pinned.append(source.authid())
            if qgis_project.pin_datum_shift(b.project, source, b.crs):
                b.log.append(f"datum shift {source.authid()} -> {b.crs.authid()} pinned")
    b.extent, b.scale, source = sheet_extent(b.ds)
    b.project.viewSettings().setDefaultViewExtent(QgsReferencedRectangle(QgsRectangle(*b.extent), b.crs))
    b.log.append(f"{b.ds['project']['name']}: stage 1, {len(b.layers)} layers, floors hold, crs {b.crs.authid() or b.crs.description()}, "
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
    switched = 0
    for layer in layers.values():
        manager = layer.styleManager()
        had = False
        for style in manager.styles():
            manager.setCurrentStyle(style)
            if layer.labeling() is not None:
                layer.setLabelsEnabled(on)
                had = True
        manager.setCurrentStyle("default")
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
    T = tokens_io.load(path_in_project(b.tokens))
    with open(os.path.join(b.assets, "project-variables.json"), encoding="utf-8") as f:
        variables = json.load(f)
    printing = ext(T.data).get("print")
    paper = printing.get("paper", "unprinted") if isinstance(printing, dict) else "unprinted"
    os.makedirs(os.path.join(ROOT, "stages"), exist_ok=True)
    try:
        qgis_project.apply_variables(b.project, variables)
        qgis_project.load_styles(b.layers, os.path.join(b.assets, "styles"))
        ground = qgis_project.add_ground(b.project, b.extent, b.crs, os.path.join(ROOT, "stages", "ground.gpkg"),
                                         variable=qgis_project.ground_variable(T))
        qgis_project.make_themes(b.project, b.layers, ground, paper)
    except (ValueError, RuntimeError) as error:
        raise Stop(1, f"error: {error}") from None
    set_labels(b.layers, False)
    b.theme = "print"
    b.log.append(f"stage 2: variables, styles, ground and themes print, screen, greyscale (paper {paper})")
    b.log.extend(else_lines(b.layers))


def stage3(b) -> None:
    """Labels on."""
    b.log.append(f"labels: {set_labels(b.layers, True)} layer(s)")


STAGES = {1: stage1, 2: stage2, 3: stage3}


def build(args) -> list:
    """Run stages 1 to args.stage, render the preview, save the project → the lines to print."""
    qgis_run.start()
    import datasources
    from qgis.core import QgsRectangle
    try:
        ds = datasources.load(os.path.join(ROOT, "data-sources.yaml"))
    except (OSError, SystemExit, datasources.yaml.YAMLError) as error:
        raise Stop(1, f"error: cannot read data-sources.yaml: {getattr(error, 'strerror', None) or error}") from None
    b = types.SimpleNamespace(ds=ds, tokens=args.tokens, log=[], theme=None)
    try:
        for number in range(1, args.stage + 1):
            STAGES[number](b)
    except KeyError as error:                        # a project key the file does not have: validate says which
        raise Stop(1, f"error: data-sources.yaml has no {error}: fill in the project and the layers") from None
    area = args.bbox or b.extent
    width_mm, height_mm = ((area[2] - area[0]) / b.scale * 1000, (area[3] - area[1]) / b.scale * 1000)
    os.makedirs(os.path.join(ROOT, "stages"), exist_ok=True)
    png = os.path.join(ROOT, "stages", f"{args.stage}.png")
    try:
        qgis_run.render_map(b.project, QgsRectangle(*area), width_mm, height_mm, DPI, png, b.theme)
    except RuntimeError as error:
        raise Stop(1, f"error: {error}") from None
    out = os.path.abspath(args.out)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    if not b.project.write(out):
        raise Stop(1, f"error: cannot write {out}")
    return [*b.log, f"wrote stages/{args.stage}.png", f"wrote {os.path.basename(out)}"]


def main(argv: list = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    args = parse(argv)
    reason = refuse_out(args.out)
    if reason:
        print(f"error: {reason}")
        return 1
    if args.stage > LAST_STAGE:
        print(f"error: stage {args.stage} is not in this template yet: the layout and the export come later (stages 1 to {LAST_STAGE} are built)")
        return 1
    if importlib.util.find_spec("qgis") is None:    # not QGIS's Python: run this file again with it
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
