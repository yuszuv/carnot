#!/usr/bin/env python3
"""Hand a map over: as layer definition files (one .qlr per legend group, the data copied beside them) or as a collection for
the QGIS plugin Resource Sharing (the style only), each with its section in handover/handover.md.

Needs: QGIS's Python (PyQGIS, GDAL, PyYAML, numpy) for `qlr`; `collection` needs only numpy and PyYAML, and PyQGIS for its
preview. A Python without PyQGIS runs it again with QGIS's when there is one.

    handover.py qlr --project <name>.qgz --data-sources data-sources.yaml --tokens T --out handover [--public]
    handover.py collection --tokens T --build design/build --models models --out handover [--name SLUG]
                [--project <name>.qgz --data-sources data-sources.yaml] [--author NAME] [--fonts-licensed]
                                                  (make handover WHAT=qlr|collection [PUBLIC=1] [AUTHOR=…] [FONTS_LICENSED=1])

`qlr` writes <out>/layers/<group>.qlr, one per legend group in the order of the legend (groups): the group of a layer is the
`group` of the symbol of its content class (of a layer with `classes`, of its class that comes first in the legend), and a
layer without one goes into `Other`, last. Each file is a layer tree group of that name with its layers in the order the map
draws them (top first), each with its two named styles (default, greyscale). The data of each layer is copied into
<out>/layers/data/<id>.gpkg (that layer only, never the rest of its GeoPackage), and the files name it by a path relative to
themselves, so layers/ moves as a whole. layers/ is written anew on every run. With --public a layer whose `use` is not
`any` is left out, data and all (a copy of the data is the data), and a line names it; without --public a line names each
file that holds such a layer. QGIS gives every layer of a .qlr a new id when it loads one, while a label mask names the
layers it cuts by id: the print knockout does not come along (no knockout, no error); the report says so when the map has one.

`collection` writes <out>/resource-sharing/, a repository for the plugin QGIS Resource Sharing, laid out as its documentation
says (https://qgis-contribution.github.io/QGIS-ResourceSharing/authoring/repository-structure.html and
…/authoring/creating-metadata.html; the address qgis-contribs.github.io/qgis-resources-sharing of the plan answers 404):
metadata.ini (`[general]` with `collections = <slug>`, a section `[<slug>]` with the required name, author, description,
tags and license_file, preview, qgis_minimum_version 4.0, qgis_maximum_version 4.99), README.md, and
collections/<slug>/ with svg/ (the SVG files of symbols/ beside the tokens), symbol/ (qgis-symbols.xml of the build), style/
(the QML of the build: default and greyscale), models/ (the .model3 of models/), preview/map.png and LICENSE. The slug is
--name, else the tokens' `prefix`. It holds the style only, never data. With --project and --data-sources the preview is
rendered from the map as build stage 3 drew it (stages/3.png must be there), always without the layers whose `use` is not
`any`, because a collection is there to be shared (tutorial.render_stage); without both there is no preview and the line
says `not rendered: preview needs --project and --data-sources`. The repository is written anew on every run.

The verdict whether the style may be published (publish_verdict) ends the lines and the report: `publish: no` when
source.rights of the tokens says `protected`, `ask` without source.rights or while the font licences are not confirmed
(--fonts-licensed says they are: kanevas cannot know a licence), else `allowed`.

Exit 0; 1 on an error (a line `error: …`); 3 for `qlr` without QGIS.

    import handover
    handover.groups(T, ds)                     # [("Land", ["water", "landcover"]), ("Transport", ["roads"]), …]
    handover.publish_verdict(T, fonts_licensed=False)   # ("ask", "no source.rights in the tokens: …")
    handover.write_report("handover", "qfield", lines)  # replaces that section of handover/handover.md, keeps the others

For a Ruby reader: a list of tuples [("Land", [...])] is an Array of pairs, like `hash.to_a`; `sorted(xs, key=f)` is
`xs.sort_by(&f)` and stable; `def f(*, public=False)` makes `public` a keyword argument only; `log=print` passes the method
itself, like `method(:puts)`; `with tempfile.TemporaryDirectory() as tmp:` is `Dir.mktmpdir { |tmp| … }`.
"""
import argparse
import glob
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import qgis_run  # noqa: E402  (stdlib only until QGIS starts; the other modules are imported where needed, after rerun_with_qgis)

OTHER = "Other"                       # the group of a layer whose class has no legend group
REPORT = "handover.md"
SECTIONS = ("qlr", "collection", "qfield")      # the sections of the report, in this order
REPOSITORY = "resource-sharing"
SLUG = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*")
QGIS_MINIMUM, QGIS_MAXIMUM = "4.0", "4.99"
PREVIEW = "preview/map.png"
PREVIEW_STAGE = 3                     # the preview shows the map as this build stage drew it: styled and labelled
MISSING_PREVIEW = "not rendered: preview needs --project and --data-sources"


# ---------------------------------------------------------------- groups and verdict

def layer_classes(layer: dict) -> list:
    """The content classes a layer of data-sources.yaml draws: its `content`, or the values of `classes.map` and `else`."""
    if "content" in layer:
        return [layer["content"]]
    classes = layer.get("classes") if isinstance(layer.get("classes"), dict) else {}
    mapped = classes.get("map") if isinstance(classes.get("map"), dict) else {}
    found = []
    for name in [*mapped.values(), classes.get("else")]:
        if isinstance(name, str) and name not in found:
            found.append(name)
    return found


def class_symbols(T) -> dict:
    """Content class → the `symbol` object its symbol group holds ({} when it names none)."""
    import datasources
    import tokens_io
    groups = {".".join(path): group for path, group in tokens_io.groups_with(T.data, "symbol")}
    found = {}
    for name, entry in datasources.content_classes(T).items():
        group = datasources.symbol_group(entry, groups)
        symbol = tokens_io.ext(group).get("symbol") if group is not None else None
        found[name] = symbol if isinstance(symbol, dict) else {}
    return found


def legend_key(symbol: dict) -> tuple:
    """Where a symbol stands in the legend: by its `order`, one without an order last (layout_kit.legend_order)."""
    import tokens_io
    value = symbol.get("order")
    return (0, value) if tokens_io.is_number(value) else (1, 0)


def groups(T, ds: dict) -> list:
    """[(legend group, [layer ids])] of the layers of `ds`, in the order of the legend: a group where its first symbol stands,
    the layers of a group by their first class in the legend (the order of the file when two tie), `Other` last."""
    symbols = class_symbols(T)
    placed = []
    for index, layer in enumerate(ds.get("layers") or []):
        if not isinstance(layer, dict) or not isinstance(layer.get("id"), str):
            continue
        classes = sorted(layer_classes(layer), key=lambda name: legend_key(symbols.get(name, {})))
        symbol = symbols.get(classes[0], {}) if classes else {}
        group = symbol.get("group") if isinstance(symbol.get("group"), str) and symbol["group"].strip() else OTHER
        placed.append((group == OTHER, legend_key(symbol), index, group, layer.get("id")))
    found = {}
    for *_, group, layer_id in sorted(placed, key=lambda entry: entry[:3]):
        found.setdefault(group, []).append(layer_id)
    return list(found.items())


def slug(name: str) -> str:
    """A file name for a group: 'Land use' → 'land-use', 'Gewässer & Straßen' → 'gewasser-strassen' (accents dropped, ß → ss)."""
    text = "".join(c for c in unicodedata.normalize("NFKD", name.casefold()) if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-") or "group"


def publish_verdict(T, fonts_licensed: bool) -> tuple:
    """("allowed" | "ask" | "no", reason): may the style be published? `no` when source.rights of the tokens says protected,
    `ask` without source.rights or while the font licences are not confirmed (`fonts_licensed`), else `allowed`."""
    import tokens_io
    source = tokens_io.ext(T.data).get("source")
    rights = source.get("rights") if isinstance(source, dict) else None
    rights = rights.strip() if isinstance(rights, str) else ""
    if "protected" in rights.casefold():
        return "no", f"the source is protected (source.rights: {rights}): the style is for this project only"
    if not rights:
        return "ask", "no source.rights in the tokens: ask whoever made the style whether it may be shared"
    if not fonts_licensed:
        families = ", ".join(qgis_run.font_families(T)) or "none named"
        return "ask", (f"the font licences are not confirmed (fonts: {families}): check that they allow it, then run again "
                       "with --fonts-licensed")
    return "allowed", f"source.rights: {rights}; the font licences are confirmed"


# ---------------------------------------------------------------- the report

def write_report(out: str, section: str, lines: list) -> None:
    """Write `lines` as the section `## <section>` of <out>/handover.md: an older one of that name is replaced, the others
    stay (in the order of SECTIONS, unknown ones after them)."""
    path = os.path.join(out, REPORT)
    sections = {}
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as f:
            for match in re.finditer(r"(?ms)^## (\S+)\n(.*?)(?=^## |\Z)", f.read()):
                sections[match.group(1)] = match.group(2).strip("\n")
    sections[section] = "\n".join(lines)
    order = [name for name in SECTIONS if name in sections] + [name for name in sections if name not in SECTIONS]
    os.makedirs(out, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write("# Handover\n\n" + "".join(f"## {name}\n\n{sections[name]}\n\n" for name in order).rstrip("\n") + "\n")


def knockout_note(T) -> list:
    """The report's note on the print knockout, when the map has one (a type role with knockout: true)."""
    import tokens_io
    if not tokens_io.knockout_roles(T):
        return []
    return ["", "The print knockout does not come along: a label mask names the layers it cuts by their id in this project, "
                "and QGIS gives every layer a new id when it loads a .qlr, so in a project made from these files the masks "
                "point nowhere (no knockout, no error). Set it by hand there: *Layer Properties ▸ Labels ▸ Mask* "
                "(kanevas, references/qgis-goodies.md, *Print knockout*)."]


# ---------------------------------------------------------------- qlr

def named(limited: list) -> str:
    """`layer water (private), layer parcels (non-commercial)`."""
    return ", ".join(f"layer {layer} ({use})" for layer, use in limited)


def qlr(project_file: str, data_sources: str, tokens: str, out: str, *, public: bool = False, log=print) -> int:
    """Write the .qlr files and their data (see the module text) → the exit code. Needs QGIS's Python."""
    import datasources
    import layer_styles
    import tokens_io
    lines = []

    def say(line: str) -> None:
        lines.append(line)
        log(line)

    try:
        T = tokens_io.load(tokens)
        ds = datasources.load(data_sources)
    except (OSError, ValueError, SystemExit, datasources.yaml.YAMLError) as error:
        log(f"error: cannot read the tokens or data-sources.yaml: {getattr(error, 'strerror', None) or error}")
        return 1
    entries = {layer["id"]: layer for layer in ds.get("layers") or [] if isinstance(layer, dict) and "id" in layer}
    root = os.path.dirname(os.path.abspath(data_sources))
    qgis_run.start()
    from osgeo import gdal
    from qgis.core import Qgis, QgsDataProvider, QgsLayerDefinition, QgsLayerTreeGroup, QgsProject
    gdal.UseExceptions()
    project = QgsProject()
    if not project.read(project_file):
        log(f"error: cannot read {os.path.basename(project_file)}: {project.error() or 'no such file'}")
        return 1
    for layer_id in entries:
        if project.mapLayer(layer_styles.layer_id(layer_id)) is None:
            log(f"error: layer {layer_id}: not in {os.path.basename(project_file)}: build the project first (make stage3)")
            return 1
    folder = os.path.abspath(os.path.join(out, "layers"))       # absolute: QGIS writes a relative path only for an absolute one
    shutil.rmtree(folder, ignore_errors=True)
    os.makedirs(os.path.join(folder, "data"))
    drawn = {layer_id: index for index, layer_id in enumerate(reversed(list(entries)))}     # top first, as a layer tree lists them
    names = set()
    for group, ids in groups(T, ds):
        kept = []
        for layer_id in ids:
            use = datasources.layer_use(entries[layer_id])
            if public and use != "any":
                say(f"left out: layer {layer_id} ({use}): a copy of its data is its data")
            else:
                kept.append(layer_id)
        name = slug(group)
        while name in names:                                     # two groups with one slug: Land use, Land-use
            name += "-2"
        names.add(name)
        if not kept:
            say(f"layers/{name}.qlr: not written, every layer of {group} is left out")
            continue
        node = QgsLayerTreeGroup(group)
        for layer_id in sorted(kept, key=drawn.get):
            entry, layer = entries[layer_id], project.mapLayer(layer_styles.layer_id(layer_id))
            copy = os.path.join(folder, "data", f"{layer_id}.gpkg")
            try:
                gdal.VectorTranslate(copy, os.path.join(root, entry["file"]), format="GPKG", layers=[entry["layer"]],
                                     layerName=entry["layer"])
            except RuntimeError as error:
                log(f"error: layer {layer_id}: cannot copy its data: {error}")
                return 1
            layer.setDataSource(f"{copy}|layername={entry['layer']}", layer.name(), "ogr", QgsDataProvider.ProviderOptions())
            node.addLayer(layer)
        ok, error = QgsLayerDefinition.exportLayerDefinition(os.path.join(folder, f"{name}.qlr"), [node], Qgis.FilePathType.Relative)
        if not ok:
            log(f"error: layers/{name}.qlr: {error}")
            return 1
        say(f"layers/{name}.qlr: {', '.join(kept)}")
        limited = [(layer_id, datasources.layer_use(entries[layer_id])) for layer_id in kept
                   if datasources.layer_use(entries[layer_id]) != "any"]
        if limited:
            say(f"layers/{name}.qlr: holds {named(limited)}: not for people outside the project (make handover WHAT=qlr PUBLIC=1)")
    write_report(out, "qlr", lines + [
        "", "Load a file in QGIS: *Layer ▸ Add Layer ▸ Add from Layer Definition File…*. Each file adds its legend group with "
            "its layers, styled as in the map (the named styles default and greyscale). The data lies in layers/data/ and the "
            "files name it by relative paths: move or pass on layers/ as a whole."] + knockout_note(T))
    return 0


# ---------------------------------------------------------------- collection

def ini_value(text) -> str:
    """One line of metadata.ini: white space collapsed, % doubled (a ConfigParser reads %% as %)."""
    return " ".join(str(text).split()).replace("%", "%%")


def render_preview(project_file: str, data_sources: str, png: str, log) -> bool:
    """Render PREVIEW of the map to `png` without the layers whose `use` is not `any` (tutorial.render_stage, stage 3) and say
    so; without QGIS a line and no picture. → False when it failed (an error line)."""
    import tutorial
    try:
        limited = tutorial.limited_layers(data_sources)
    except (OSError, SystemExit, ValueError) as error:
        log(f"error: {PREVIEW}: cannot read {data_sources}: {getattr(error, 'strerror', None) or error}")
        return False
    if not tutorial.qgis_here():
        log(f"{PREVIEW}: not rendered without QGIS")
        return True
    built = os.path.join(os.path.dirname(os.path.abspath(project_file)), "stages", f"{PREVIEW_STAGE}.png")
    if not os.path.isfile(built):
        log(f"error: {PREVIEW}: not rendered: stages/{PREVIEW_STAGE}.png missing, build stage {PREVIEW_STAGE} first "
            f"(make stage{PREVIEW_STAGE})")
        return False
    try:
        with tempfile.TemporaryDirectory(prefix="kanevas-handover-") as tmp:
            partial = os.path.join(tmp, "map.png")
            tutorial.render_stage(project_file, PREVIEW_STAGE, [layer for layer, _ in limited], partial)
            os.makedirs(os.path.dirname(png), exist_ok=True)
            shutil.move(partial, png)
    except Exception as error:                                   # noqa: BLE001  (QGIS raises more than RuntimeError)
        log(f"error: {PREVIEW}: not rendered: {error}")
        return False
    log(f"{PREVIEW}: rendered without {tutorial.named(limited)}" if limited else
        f"{PREVIEW}: rendered from {os.path.basename(project_file)}")
    return True


def matching(folder: str, pattern: str) -> list:
    """The files in `folder` whose names match `pattern` ("*.qml"), sorted; the folder's own name is no pattern ("Karte [alt]")."""
    return sorted(path for path in glob.glob(os.path.join(glob.escape(folder), pattern)) if os.path.isfile(path))


def copy_files(found: list, folder: str) -> int:
    """Copy the files `found` into `folder` (made when there is one) → how many."""
    if found:
        os.makedirs(folder, exist_ok=True)
    for path in found:
        shutil.copyfile(path, os.path.join(folder, os.path.basename(path)))
    return len(found)


def collection(tokens: str, build: str, models: str, out: str, *, name: str = None, author: str = None,
               fonts_licensed: bool = False, project: str = None, data_sources: str = None, log=print) -> int:
    """Write the Resource Sharing repository (see the module text) → the exit code."""
    import tokens_io
    lines = []

    def say(line: str) -> None:
        lines.append(line)
        log(line)

    try:
        T = tokens_io.load(tokens)
    except (OSError, ValueError) as error:
        log(f"error: cannot read {tokens}: {getattr(error, 'strerror', None) or error}")
        return 1
    meta = tokens_io.ext(T.data)
    title = meta.get("name") if isinstance(meta.get("name"), str) and meta["name"].strip() else None
    prefix = meta.get("prefix") if isinstance(meta.get("prefix"), str) else ""
    name = name or (prefix if SLUG.fullmatch(prefix) else slug(title or "style"))
    if not SLUG.fullmatch(name):
        log(f"error: --name {name}: a collection's name is a slug of letters, digits, - and _")
        return 1
    library, styles = os.path.join(build, "qgis-symbols.xml"), os.path.join(build, "styles")
    if not os.path.isfile(library):
        log(f"error: {library} not found: build the assets first (make stage2)")
        return 1
    if not matching(styles, "*.qml"):
        log(f"error: no layer styles in {styles}: build them with QGIS first (make stage2)")
        return 1
    repository = os.path.join(out, REPOSITORY)
    base = os.path.join(repository, "collections", name)
    shutil.rmtree(repository, ignore_errors=True)
    os.makedirs(base)
    counts = {"svg": copy_files(matching(os.path.join(T.base_dir, "symbols"), "*.svg"), os.path.join(base, "svg")),
              "symbol": copy_files([library], os.path.join(base, "symbol")),
              "style": copy_files(matching(styles, "*.qml"), os.path.join(base, "style")),
              "models": copy_files(matching(models, "*.model3"), os.path.join(base, "models"))}
    say(f"{REPOSITORY}/collections/{name}: " + ", ".join(f"{folder} {count}" for folder, count in counts.items()))
    rendered = False
    if project and data_sources:
        if not render_preview(project, data_sources, os.path.join(base, *PREVIEW.split("/")), say):
            return 1
        rendered = os.path.isfile(os.path.join(base, *PREVIEW.split("/")))
    else:
        say(MISSING_PREVIEW)
    if not author:
        say("metadata.ini: author unknown, give it before publishing (make handover WHAT=collection AUTHOR=…)")
    verdict, reason = publish_verdict(T, fonts_licensed)
    title = title or name
    groups_named = []
    for symbol in class_symbols(T).values():
        group = symbol.get("group")
        if isinstance(group, str) and group.strip() and group not in groups_named:
            groups_named.append(group)
    description = T.data.get("$description") if isinstance(T.data.get("$description"), str) else f"The map style {title}."
    entry = {"name": title, "author": author or "unknown", "description": f"{description} The style only, no data.",
             "tags": ", ".join(["map style", "kanevas", *(group.replace(",", " ") for group in groups_named)]),
             "license_file": "LICENSE", **({"preview": PREVIEW} if rendered else {}),
             "qgis_minimum_version": QGIS_MINIMUM, "qgis_maximum_version": QGIS_MAXIMUM}
    with open(os.path.join(repository, "metadata.ini"), "w", encoding="utf-8") as f:
        f.write(f"[general]\ncollections = {name}\n\n[{name}]\n" + "".join(f"{key} = {ini_value(value)}\n" for key, value in entry.items()))
    url = "file://" + os.path.abspath(repository).replace(os.sep, "/")
    with open(os.path.join(repository, "README.md"), "w", encoding="utf-8") as f:
        f.write(f"# {title}\n\nA repository for the QGIS plugin *QGIS Resource Sharing* with one collection, `{name}`: the map "
                "style (SVG symbols, the symbol library, the layer styles, the processing models), never data.\n\n"
                f"Add it in the plugin's *Settings* as a repository with the URL of this folder ({url} here), then install the "
                "collection under *All collections*.\n")
    fonts = ", ".join(qgis_run.font_families(T)) or "none named"
    rights = meta.get("source", {}).get("rights") if isinstance(meta.get("source"), dict) else None
    with open(os.path.join(base, "LICENSE"), "w", encoding="utf-8") as f:
        f.write(f"The map style {title} (collection {name}): SVG symbols, a QGIS symbol library, layer styles and processing "
                "models, made with kanevas.\n\n"
                f"Rights of the source of the style: {rights.strip() if isinstance(rights, str) and rights.strip() else 'not recorded'}.\n"
                f"publish: {verdict} ({reason})\n\n"
                f"No geodata is part of this collection. The styles name these fonts, which are not part of it either: {fonts}; "
                "install them under their own licences.\n")
    say(f"publish: {verdict} ({reason})")
    write_report(out, "collection", lines + [
        "", f"The repository {REPOSITORY}/ holds the style only, never data. In QGIS: install the plugin *QGIS Resource Sharing*, "
            f"add a repository in its *Settings* with the URL {url}, then install the collection `{name}` under "
            "*All collections*: its symbols land in the Style Manager, its models in the Processing Toolbox."] +
        (["", "The layer styles carry the print knockout as label masks that name the layers of this project by id; in another "
              "project they point nowhere (no knockout, no error)."] if knockout_note(T) else []))
    return 0


# ---------------------------------------------------------------- command line

def main(argv: list = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    parser = argparse.ArgumentParser(description="Hand a map over as layer definition files or as a Resource Sharing collection.")
    commands = parser.add_subparsers(dest="command", required=True)
    layers = commands.add_parser("qlr", help="one .qlr per legend group, the data copied beside them")
    layers.add_argument("--project", required=True, help="the project the build writes, <name>.qgz")
    layers.add_argument("--data-sources", required=True, help="data-sources.yaml")
    layers.add_argument("--tokens", required=True, help="tokens.json")
    layers.add_argument("--out", required=True, help="the handover folder, e.g. handover")
    layers.add_argument("--public", action="store_true", help="leave out the layers whose use is not any")
    style = commands.add_parser("collection", help="a repository for the QGIS plugin Resource Sharing (the style only)")
    style.add_argument("--tokens", required=True, help="tokens.json (its folder holds symbols/)")
    style.add_argument("--build", required=True, help="the assets of the build, e.g. design/build")
    style.add_argument("--models", required=True, help="the folder of the processing models, e.g. models")
    style.add_argument("--out", required=True, help="the handover folder, e.g. handover")
    style.add_argument("--name", help="the slug of the collection (default: the prefix of the tokens)")
    style.add_argument("--project", help="<name>.qgz: with --data-sources, the preview is rendered from it")
    style.add_argument("--data-sources", help="data-sources.yaml: which layers the preview leaves out")
    style.add_argument("--author", help="the author named in metadata.ini (default: unknown)")
    style.add_argument("--fonts-licensed", action="store_true", help="the font licences are checked and allow publishing")
    args = parser.parse_args(argv)
    if args.command == "qlr":
        code = qgis_run.rerun_with_qgis(__file__, argv)
        if code is not None:
            return code
        return qlr(args.project, args.data_sources, args.tokens, args.out, public=args.public)
    import importlib.util
    here = not qgis_run.no_qgis() and importlib.util.find_spec("qgis") is not None
    if not here and not os.environ.get(qgis_run.REEXEC):         # QGIS's Python renders the preview: use it when there is one
        prefix = qgis_run.find_qgis_python()
        if prefix is not None:
            return subprocess.call([*prefix, os.path.abspath(__file__), *argv], env={**os.environ, qgis_run.REEXEC: "1"})
    return collection(args.tokens, args.build, args.models, args.out, name=args.name, author=args.author,
                      fonts_licensed=args.fonts_licensed, project=args.project, data_sources=args.data_sources)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
