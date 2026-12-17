#!/usr/bin/env python3
"""Bring the pictures of the build stages into the tutorial of a print project and say what is left to fill.

Needs: Python 3 with PyYAML (QGIS's Python brings it; it runs itself again with QGIS's Python when it finds one). Rendering
(--public with a layer whose `use` is not `any`) needs PyQGIS; without it a picture is not rendered and the line says so.

    tutorial.py --project <name>.qgz [--public] [--check]          (make tutorial [PUBLIC=1] [CHECK=1])

The project folder is the folder of <name>.qgz; it holds `tutorial/` (the chapters scaffold.py wrote: one per build stage,
each with the picture `img/stage-<n>.png` and spots `<!-- fill: … -->` that Claude fills in build stage 7), `stages/` (the
pictures `stages/<n>.png` the build stages leave) and `data-sources.yaml`.

- Without --public every `stages/<n>.png` is copied to `tutorial/img/stage-<n>.png`. When a layer of data-sources.yaml has a
  `use` other than `any` (private, non-commercial), the line of each copy says that it shows that layer and is not for a
  public tutorial.
- With --public and such a layer, every picture is rendered again from <name>.qgz without those layers (render rather than
  leave out): stages 1 to 3 the map (1 in QGIS's own symbols, as before the styles; 2 and 3 in the theme `print`, 2 without
  labels), from stage 4 on the first page of the layout (of an atlas: sheet 1). The line names each layer left out:
  `stage-3.png: rendered without layer vbb (private)`. Without QGIS there is no picture (an older copy is removed) and the
  line says `not rendered without QGIS`.
- Then one line per chapter, `<file>: <n> spot(s) to fill`, a line for each linked picture that is missing, and
  `unchecked: <n> chapter(s)`: the chapters that still begin with UNCHECKED_MARK (their menu paths have not been clicked
  through; the user removes the line after doing so).

Exit 0; with --check 1 when a spot is left to fill or a linked picture is missing; 1 when the project has no tutorial/;
2 when data-sources.yaml cannot be read. It writes only into tutorial/img/.

    import tutorial
    tutorial.run("demo.qgz", public=True, check=False, log=print)        # the exit code; the lines go to `log`
    tutorial.render_stage("demo.qgz", 3, ["vbb"], "stage-3.png")         # needs QGIS's Python

For a Ruby reader: `re.findall(pattern, text)` is `text.scan(pattern)`; `log=print` passes the function itself, like
`method(:puts)`; a `with tempfile.TemporaryDirectory() as tmp:` block is `Dir.mktmpdir { |tmp| … }`; `sorted(..., key=f)`
is `sort_by(&f)`; `def f(*, public=False)` makes `public` a keyword argument only.
"""
import argparse
import importlib.util
import os
import re
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import qgis_run  # noqa: E402  (stdlib only until QGIS starts)

UNCHECKED_MARK = "> **Unchecked:** the menu paths in this chapter have not been clicked through yet (QGIS 4.4, English UI)."
DPI = 100                          # of the pictures: the previews of the build (DPI in build_project.py)
LAYOUT_STAGE = 4                   # from this stage on a picture is the layout, before it the map
LABEL_STAGE = 3                    # the stage that turns the labels on
STAGE_PNG = re.compile(r"(\d+)\.png")                    # stages/<n>.png; <n>_2.png is a later page, not a stage
FILL_SPOT = re.compile(r"<!--\s*fill:.*?-->", re.S)
IMAGE_LINK = re.compile(r"!\[[^\]]*\]\(([^)\s]+)\)")
PAPER = "#ffffff"                  # what the layout pages lie on (layout_kit.UNPRINTED): a printed paper fills its page itself


def limited_layers(data_sources: str) -> list:
    """[(id, use)] of the layers of data-sources.yaml whose `use` is not `any`, in the order of the file. OSError when the
    file cannot be read, ValueError when it is no YAML, SystemExit when it is no mapping or this Python has no PyYAML."""
    import datasources
    try:
        ds = datasources.load(data_sources)
    except datasources.yaml.YAMLError as error:
        raise ValueError(str(error)) from None
    layers = ds.get("layers") if isinstance(ds.get("layers"), list) else []
    return [(layer.get("id"), datasources.layer_use(layer)) for layer in layers
            if isinstance(layer, dict) and datasources.layer_use(layer) != "any"]


def named(limited: list) -> str:
    """`layer vbb (private), layer parcels (non-commercial)`."""
    return ", ".join(f"layer {layer} ({use})" for layer, use in limited)


def stage_pictures(folder: str) -> list:
    """The stage numbers that have a picture stages/<n>.png in the project `folder`, in order."""
    stages = os.path.join(folder, "stages")
    names = os.listdir(stages) if os.path.isdir(stages) else []
    return sorted(int(match.group(1)) for match in map(STAGE_PNG.fullmatch, names) if match)


def picture_layout(project):
    """The layout the stage pictures show: the one with an atlas, else the only one. RuntimeError when there is none or
    several without an atlas."""
    layouts = project.layoutManager().printLayouts()
    atlases = [layout for layout in layouts if layout.atlas().enabled()]
    if len(atlases) == 1 or len(layouts) == 1:
        return (atlases or layouts)[0]
    raise RuntimeError(f"the project has {len(layouts)} layouts and not one atlas: which one the picture shows is unclear")


def labels_off(project) -> None:
    """Switch off the labels of every layer in each of its styles, as the build does before stage 3."""
    for layer in project.mapLayers().values():
        manager = layer.styleManager()
        current = manager.currentStyle()
        for style in manager.styles():
            manager.setCurrentStyle(style)
            if layer.labeling() is not None:
                layer.setLabelsEnabled(False)
        manager.setCurrentStyle(current)


def unstyled(project) -> None:
    """The project as stage 1 drew it, before the styles: QGIS's own symbol for every data layer and no ground layer."""
    import qgis_project
    from qgis.core import QgsSingleSymbolRenderer, QgsSymbol, QgsVectorLayer
    for layer in project.mapLayers().values():
        if qgis_run.layer_id(layer) == qgis_project.GROUND:
            project.layerTreeRoot().findLayer(layer.id()).setItemVisibilityChecked(False)
        elif isinstance(layer, QgsVectorLayer):
            layer.setRenderer(QgsSingleSymbolRenderer(QgsSymbol.defaultSymbol(layer.geometryType())))


def render_stage(project_file: str, stage: int, hidden: list, png: str) -> None:
    """Render the picture of build stage `stage` from `project_file` to `png`, without the layers whose data-sources id is
    in `hidden` (and their copies in an inset, which carry the same kanevas/layer). Stages 1 to 3: the extent of the project
    (its default view, set by stage 1), as wide as the build's own picture stages/<n>.png at DPI; stage 1 in QGIS's own
    symbols without the ground (unstyled), stages 2 and 3 in the theme `print`, labels off before stage 3. From stage 4 on:
    the first page of the layout (picture_layout), on white paper. RuntimeError when the project cannot be read or the
    picture cannot be made."""
    qgis_run.start()
    from qgis.core import QgsProject
    from qgis.PyQt.QtGui import QImage
    project = QgsProject()
    if not project.read(project_file):
        raise RuntimeError(f"cannot read {os.path.basename(project_file)}: {project.error() or 'no such file'}")
    project.removeMapLayers([layer.id() for layer in project.mapLayers().values() if qgis_run.layer_id(layer) in hidden])
    if stage >= LAYOUT_STAGE:
        with tempfile.TemporaryDirectory(prefix="kanevas-tutorial-") as tmp:
            first = os.path.join(tmp, "page.png")            # render_layout writes the later pages and sheets beside it
            qgis_run.render_layout(project, picture_layout(project).name(), first, DPI, background=PAPER)
            shutil.move(first, png)
        return
    if stage < LABEL_STAGE:
        labels_off(project)
    extent = project.viewSettings().defaultViewExtent()
    built = QImage(os.path.join(os.path.dirname(os.path.abspath(project_file)), "stages", f"{stage}.png"))
    if extent.isEmpty() or built.isNull():
        raise RuntimeError("the project has no extent or the build's picture cannot be read")
    width_mm = built.width() / DPI * 25.4
    theme = "print" if project.mapThemeCollection().hasMapTheme("print") else None
    if stage == 1:
        unstyled(project)
        theme = None
    qgis_run.render_map(project, extent, width_mm, width_mm * extent.height() / extent.width(), DPI, png, theme)


def qgis_here() -> bool:
    """Whether this Python can render: it has PyQGIS and KANEVAS_NO_QGIS does not say otherwise."""
    return not qgis_run.no_qgis() and importlib.util.find_spec("qgis") is not None


def pictures(project: str, folder: str, limited: list, public: bool, log) -> None:
    """Copy or render every stages/<n>.png to tutorial/img/stage-<n>.png (see the module text)."""
    stages = stage_pictures(folder)
    if not stages:
        log("no stage pictures in stages/: build the stages first (make stage1 ... make stage5)")
        return
    img = os.path.join(folder, "tutorial", "img")
    os.makedirs(img, exist_ok=True)
    render = public and limited
    for stage in stages:
        name = f"stage-{stage}.png"
        source, target = os.path.join(folder, "stages", f"{stage}.png"), os.path.join(img, name)
        if not render:
            shutil.copyfile(source, target)
            warning = f", shows {named(limited)}: not for a public tutorial (make tutorial PUBLIC=1)" if limited else ""
            log(f"{name}: copied from stages/{stage}.png{warning}")
            continue
        if os.path.exists(target):                       # an older copy may show what a public tutorial must not
            os.remove(target)
        if not qgis_here():
            log(f"{name}: not rendered without QGIS (it would show {named(limited)})")
            continue
        try:
            render_stage(project, stage, [layer for layer, _ in limited], target)
        except RuntimeError as error:
            log(f"{name}: not rendered: {error}")
            continue
        log(f"{name}: rendered without {named(limited)}")


def chapters(folder: str, log) -> int:
    """One line per chapter of tutorial/: the spots to fill and the pictures it links that are missing; then the unchecked
    chapters. → the number of open spots and missing pictures."""
    tutorial = os.path.join(folder, "tutorial")
    open_items, unchecked = 0, 0
    for name in sorted(name for name in os.listdir(tutorial) if name.endswith(".md")):
        with open(os.path.join(tutorial, name), encoding="utf-8") as f:
            text = f.read()
        spots = len(FILL_SPOT.findall(text))
        log(f"{name}: {spots} spot(s) to fill")
        open_items += spots
        for link in IMAGE_LINK.findall(text):
            if "://" not in link and not os.path.isfile(os.path.join(tutorial, *link.split("/"))):
                log(f"{name}: missing {link}")
                open_items += 1
        if text.splitlines()[:1] == [UNCHECKED_MARK]:
            unchecked += 1
    log(f"unchecked: {unchecked} chapter(s)")
    return open_items


def run(project: str, *, public: bool = False, check: bool = False, log=print) -> int:
    """The pictures and the lines for the project <name>.qgz at `project` (see the module text) → the exit code."""
    folder = os.path.dirname(os.path.abspath(project))
    if not os.path.isdir(os.path.join(folder, "tutorial")):
        log(f"error: no tutorial/ in {folder}: only the print templates have one")
        return 1
    try:
        limited = limited_layers(os.path.join(folder, "data-sources.yaml"))
    except (OSError, SystemExit, ValueError) as error:
        log(f"cannot read data-sources.yaml: {getattr(error, 'strerror', None) or error}")
        return 2
    pictures(project, folder, limited, public, log)
    open_items = chapters(folder, log)
    return 1 if check and open_items else 0


def main(argv: list = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    parser = argparse.ArgumentParser(description="Bring the stage pictures into tutorial/img/ and say what is left to fill.")
    parser.add_argument("--project", required=True, help="the project the build writes, <name>.qgz (its folder holds tutorial/ and stages/)")
    parser.add_argument("--public", action="store_true", help="render the pictures again without the layers whose use is not any")
    parser.add_argument("--check", action="store_true", help="exit 1 when a spot is left to fill or a linked picture is missing")
    args = parser.parse_args(argv)
    if not qgis_here() and not os.environ.get(qgis_run.REEXEC):     # QGIS's Python renders and has PyYAML: use it when there is one
        prefix = qgis_run.find_qgis_python()
        if prefix is not None:
            return subprocess.call([*prefix, os.path.abspath(__file__), *argv], env={**os.environ, qgis_run.REEXEC: "1"})
    return run(args.project, public=args.public, check=args.check)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
