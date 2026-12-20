#!/usr/bin/env python3
"""Bring the pictures of the build stages into the tutorial of a print project and say what is left to fill.

Needs: Python 3 with PyYAML (QGIS's Python brings it; it runs itself again with QGIS's Python when it finds one). Rendering
(--public with a layer whose `use` is not `any`) needs PyQGIS; without it a picture is not rendered and the line says so.

    tutorial.py --project <name>.qgz [--public] [--check]          (make tutorial [PUBLIC=1] [CHECK=1])

The project folder is the folder of <name>.qgz; it holds `tutorial/` (the chapters scaffold.py wrote: one per build stage,
each with the picture `img/stage-<n>.png` and spots `<!-- fill: … -->` that Claude fills in build stage 7), `stages/` (the
pictures `stages/<n>.png` the build stages leave) and `data-sources.yaml`.

- Without --public every `stages/<n>.png` is copied to `tutorial/img/stage-<n>.png`, and a later page of a layout,
  `stages/<n>_<k>.png`, to `tutorial/img/stage-<n>_<k>.png` when a chapter links it (the town plan's page 2). When a layer
  of data-sources.yaml has a `use` other than `any` (private, non-commercial), the line of each copy says that it shows that
  layer and is not for a public tutorial.
- With --public and such a layer, every picture is rendered again from <name>.qgz without those layers (render rather than
  leave out): stages 1 to 3 the map (1 in QGIS's own symbols, as before the styles; 2 and 3 in the theme `print`, 2 without
  labels), from stage 4 on the first page of the layout (of an atlas: sheet 1) and the later pages a chapter links. The line
  names each layer left out: `stage-3.png: rendered without layer vbb (private)`. A layout is rendered as the build would
  have made it without them: its legend laid out again without their classes, its index set again from the public layers
  (without their names and cells, and without the pages only they filled), its credit line without their attributions.
  Without QGIS there is no picture (an older copy is removed) and the line says `not rendered without QGIS`; a picture that
  fails to render is an error line `error: stage-<n>.png: not rendered: …`, no picture, and exit 1. A layout whose index
  has no record (built before 0.12, index_unrecorded) cannot have its index set again: its page 1 is rendered, its later
  pages are not, and each one a chapter links is an error line `error: stage-4_2.png: not rendered: the index has no
  record, build stage 4 again` (exit 1); `make stage4` writes the record. A later page in tutorial/img/ that no chapter
  links (a tutorial without --public copied it before its link went) is removed: `stage-4_2.png: removed, no chapter links it`.
- Then one line per chapter, `<file>: <n> spot(s) to fill`, a line for each linked picture that is missing, and
  `unchecked: <n> chapter(s)`: the chapters that still begin with UNCHECKED_MARK (their menu paths have not been clicked
  through; the user removes the line after doing so).

Exit 0; 1 when a picture failed to render, or with --check when a spot is left to fill or a linked picture is missing; 1 when
the project has no tutorial/; 2 when data-sources.yaml cannot be read. It writes only into tutorial/img/.

    import tutorial
    tutorial.run("demo.qgz", public=True, check=False, log=print)        # the exit code; the lines go to `log`
    tutorial.render_stage("demo.qgz", 3, ["vbb"], "stage-3.png")         # needs QGIS's Python

For a Ruby reader: `re.findall(pattern, text)` is `text.scan(pattern)`; `log=print` passes the function itself, like
`method(:puts)`; a `with tempfile.TemporaryDirectory() as tmp:` block is `Dir.mktmpdir { |tmp| … }`; `sorted(..., key=f)`
is `sort_by(&f)`; `def f(*, public=False)` makes `public` a keyword argument only.
"""
import argparse
import importlib.util
import json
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
LATER_PAGE = re.compile(r"img/stage-(\d+)_(\d+)\.png")        # the link of a chapter to a later page of a layout
LATER_PICTURE = re.compile(r"stage-\d+_\d+\.png")              # a later page in tutorial/img/
FILL_SPOT = re.compile(r"<!--\s*fill:.*?-->", re.S)
IMAGE_LINK = re.compile(r"!\[[^\]]*\]\(([^)\s]+)\)")
PAPER = "#ffffff"                  # what the layout pages lie on (layout_kit.UNPRINTED): a printed paper fills its page itself
UNRECORDED = f"the index has no record, build stage {LAYOUT_STAGE} again"   # why the later pages of such a layout are refused


class UnrecordedIndex(RuntimeError):
    """render_stage wrote page 1 of the layout but refused its later pages: the layout's index has no record
    (index_unrecorded) and layers are hidden, so the index would still show their names and cells."""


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


def credit_line(layers: list) -> str:
    """The credit line of `layers` (entries of data-sources.yaml) as the build writes it: each attribution once, in the order
    of the file, joined by "; " (credit_line in build_project.py)."""
    found = []
    for entry in layers:
        if entry.get("attribution") not in found:
            found.append(entry.get("attribution"))
    return "; ".join(str(text).strip() for text in found)


def public_legend(project, layout) -> None:
    """Lay the legend of `layout` out again from what its main map draws now, in the box and the order the build gave it
    (layout_kit.LEGEND_PROPERTY) and in the text format of its texts: a class only a removed layer drew is gone, the others
    close up. Nothing happens to a layout without that record."""
    import layout_kit
    record = layout.customProperty(layout_kit.LEGEND_PROPERTY)
    old = [item for item in layout.items() if getattr(item, "id", lambda: "")().startswith(("legend: ", "legend patch: "))]
    texts = [item for item in old if item.id().startswith("legend: ")]
    if not record or not texts:
        return
    record = json.loads(record)
    atlas = layout.atlas()
    coverage = atlas.coverageLayer() if atlas.enabled() else None                # an atlas lists the classes of every sheet
    entries = layout_kit.legend_entries(project, layout.itemById("main map"), coverage.extent() if coverage else None)
    order = {name: index for index, name in enumerate(record["classes"])}
    fmt = texts[0].textFormat()
    for item in old:
        layout.removeLayoutItem(item)
    if entries:
        layout_kit.place_legend(layout, sorted(entries, key=lambda entry: order.get(entry[0], len(order))), record["box"], fmt)


def index_items(layout) -> list:
    """The items of the index of `layout` (grid_index.add_index): its names and cells (`index: …`) and its title."""
    return [item for item in layout.items() if getattr(item, "id", lambda: "")().startswith("index: ")
            or getattr(item, "id", lambda: "")() == "index title"]


def index_unrecorded(layout) -> bool:
    """Whether `layout` has an index (items `index: …`) but no record of it (grid_index.INDEX_PROPERTY): built before the
    record, so its index cannot be set again without a layer. Always true for an atlas's register layout (built from a list,
    never recorded), which the tutorial does not render: render_stage asks it of picture_layout only."""
    import grid_index
    return (not layout.customProperty(grid_index.INDEX_PROPERTY)
            and any(item.id().startswith("index: ") for item in index_items(layout)))


def public_index(project, layout) -> None:
    """Set the index of `layout` again from the layers of its record (grid_index.INDEX_PROPERTY) that are still in `project`, in
    the box, the columns, the title and the grid the build gave it and in the text format of its texts: a name only a removed
    layer had is gone, a name in a removed and a kept layer keeps only the cells of the kept one. The pages the index went on
    to are deleted first (the last `pages` - 1 of the layout: add_index adds them at its end) and come back as far as the new
    index needs them. With no layer of the record left there is no index, its title included. Nothing happens to a layout
    without that record."""
    import grid_index
    record = layout.customProperty(grid_index.INDEX_PROPERTY)
    old = index_items(layout)
    texts = sorted(old, key=lambda item: item.id() == "index title")          # a name's format first, the title's if none
    if not record or not texts:
        return
    record = json.loads(record)
    fmt = texts[0].textFormat()
    for item in old:
        layout.removeLayoutItem(item)
    pages = layout.pageCollection()
    for _ in range(min(record["pages"] - 1, pages.pageCount() - record["first_page"] - 1)):
        pages.deletePage(pages.pageCount() - 1)
    layout.removeCustomProperty(grid_index.INDEX_PROPERTY)
    kept = {}
    for layer in project.mapLayers().values():
        if not layer.customProperty("kanevas/inset"):                          # an inset's copy carries the same kanevas/layer
            kept.setdefault(qgis_run.layer_id(layer), layer)
    sources = [(kept[layer], field) for layer, field in record["sources"] if layer in kept]
    if not sources:
        return
    *extent, columns, rows, cell_mm = record["grid"]
    entries, _ = grid_index.index_entries(sources, grid_index.Grid(tuple(extent), int(columns), int(rows), cell_mm),
                                          crs=project.crs())
    grid_index.add_index(layout, entries, tuple(record["box"]), fmt, columns=record["columns"], title=record["title"])


def public_project(project_file: str, hidden: list):
    """`project_file` read into a new QgsProject without the layers whose data-sources id is in `hidden` (and their copies in an
    inset, which carry the same kanevas/layer), its layouts as the build would have made them without those layers: the legend
    laid out again (public_legend), the index set again from the public layers (public_index) and the credit line without
    their attributions. RuntimeError when it cannot be read."""
    qgis_run.start()
    import datasources
    from qgis.core import QgsProject
    project = QgsProject()
    if not project.read(project_file):
        raise RuntimeError(f"cannot read {os.path.basename(project_file)}: {project.error() or 'no such file'}")
    project.removeMapLayers([layer.id() for layer in project.mapLayers().values() if qgis_run.layer_id(layer) in hidden])
    ds = datasources.load(os.path.join(os.path.dirname(os.path.abspath(project_file)), "data-sources.yaml"))
    shown = [entry for entry in ds.get("layers") or [] if isinstance(entry, dict) and entry.get("id") not in hidden]
    for layout in project.layoutManager().printLayouts():
        public_legend(project, layout)
        public_index(project, layout)
        credit = layout.itemById("credit")
        if credit is not None:
            credit.setText(credit_line(shown))
            credit.adjustSizeToText()
    return project


def render_stage(project_file: str, stage: int, hidden: list, png: str) -> None:
    """Render the picture of build stage `stage` from `project_file` to `png`, without the layers whose data-sources id is
    in `hidden`, from public_project (so a layout has neither their legend entries nor their credit). Stages 1 to 3: the extent
    of the project (its default view, set by stage 1), as wide as the build's own picture stages/<n>.png at DPI; stage 1 in
    QGIS's own symbols without the ground (unstyled), stages 2 and 3 in the theme `print`, labels off before stage 3. From stage
    4 on: the first page of the layout (picture_layout), on white paper, its later pages beside `png` (`<png>_2.png`, …);
    when layers are hidden and the layout's index has no record (index_unrecorded), only `png` is written and UnrecordedIndex
    raised if there are later pages. RuntimeError when the project cannot be read or the picture cannot be made; QGIS may
    raise others."""
    from qgis.PyQt.QtGui import QImage
    project = public_project(project_file, hidden)
    if stage >= LAYOUT_STAGE:
        layout = picture_layout(project)
        refused = bool(hidden) and index_unrecorded(layout)    # its index still names the hidden layers (public_index left it)
        with tempfile.TemporaryDirectory(prefix="kanevas-tutorial-") as tmp:
            first = os.path.join(tmp, "page.png")            # render_layout writes the later pages and sheets beside it
            count = qgis_run.render_layout(project, layout.name(), first, DPI, background=PAPER)
            shutil.move(first, png)
            if refused and count > 1:                        # the later pages stay in tmp and go with it
                raise UnrecordedIndex(UNRECORDED)
            for number in range(2, count + 1):               # beside `png` as <png>_<k>.png: pictures takes those a chapter links
                shutil.move(os.path.join(tmp, f"page_{number}.png"), f"{os.path.splitext(png)[0]}_{number}.png")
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


def linked_pages(folder: str) -> dict:
    """{stage: [names stage-<n>_<k>.png]} of the later pages of a layout that the chapters of tutorial/ link."""
    tutorial = os.path.join(folder, "tutorial")
    found = {}
    for name in sorted(name for name in os.listdir(tutorial) if name.endswith(".md")):
        with open(os.path.join(tutorial, name), encoding="utf-8") as f:
            for match in LATER_PAGE.finditer(f.read()):
                found.setdefault(int(match.group(1)), []).append(match.group(0)[len("img/"):])
    return {stage: sorted(set(names)) for stage, names in found.items()}


def pictures(project: str, folder: str, limited: list, public: bool, log) -> int:
    """Copy or render every stages/<n>.png to tutorial/img/stage-<n>.png, with the later pages a chapter links (see the module
    text). A picture is rendered under a temporary name and moved into place only when it is whole; one that fails, whatever
    QGIS raises, is an error line and the next one is made; so is each linked later page render_stage refuses
    (UnrecordedIndex), while its page 1 goes into place. → the number of pictures that failed."""
    stages = stage_pictures(folder)
    later = linked_pages(folder)
    if not stages:
        log("no stage pictures in stages/: build the stages first (make stage1 ... make stage5)")
        return 0
    failed = 0
    img = os.path.join(folder, "tutorial", "img")
    os.makedirs(img, exist_ok=True)
    render = public and limited
    if render:                                           # a page an earlier tutorial copied, of a link since removed, or of any stage
        linked = {page for pages in later.values() for page in pages}
        for stale in sorted(os.listdir(img)):
            if LATER_PICTURE.fullmatch(stale) and stale not in linked:
                os.remove(os.path.join(img, stale))
                log(f"{stale}: removed, no chapter links it")
    for stage in stages:
        name = f"stage-{stage}.png"
        pages = [name, *later.get(stage, [])]
        if not render:
            warning = f", shows {named(limited)}: not for a public tutorial (make tutorial PUBLIC=1)" if limited else ""
            for page in pages:
                built = page[len("stage-"):]
                if os.path.isfile(os.path.join(folder, "stages", built)):    # a missing later page: chapters() names it
                    shutil.copyfile(os.path.join(folder, "stages", built), os.path.join(img, page))
                    log(f"{page}: copied from stages/{built}{warning}")
            continue
        for page in pages:                               # an older copy may show what a public tutorial must not
            if os.path.exists(os.path.join(img, page)):
                os.remove(os.path.join(img, page))
        if not qgis_here():
            for page in pages:
                log(f"{page}: not rendered without QGIS (it would show {named(limited)})")
            continue
        refused = None
        try:
            with tempfile.TemporaryDirectory(prefix="kanevas-tutorial-") as tmp:
                try:
                    render_stage(project, stage, [layer for layer, _ in limited], os.path.join(tmp, name))
                except UnrecordedIndex as error:         # page 1 is whole; the later pages would show the hidden layers' index
                    refused = error
                done = [page for page in (pages[:1] if refused else pages)
                        if os.path.isfile(os.path.join(tmp, page))]
                for page in done:
                    shutil.move(os.path.join(tmp, page), os.path.join(img, page))
        except Exception as error:                       # noqa: BLE001  (QGIS raises more than RuntimeError; the next picture still comes)
            log(f"error: {name}: not rendered: {error}")
            failed += 1
            continue
        for page in done:
            log(f"{page}: rendered without {named(limited)}")
        for page in (pages[1:] if refused else []):
            log(f"error: {page}: not rendered: {refused}")
            failed += 1
    return failed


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
    failed = pictures(project, folder, limited, public, log)
    open_items = chapters(folder, log)
    return 1 if failed or (check and open_items) else 0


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
