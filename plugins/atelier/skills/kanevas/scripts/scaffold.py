#!/usr/bin/env python3
"""Create a map project from a template: its build script, README, Makefile, a data-sources.yaml, the prepare model, the map-style rule
and, for a print template, the chapters of the tutorial.

Needs: Python 3 with numpy (tokens_io.py and colorspace.py next to this file read the tokens with it; QGIS's Python has it).
No QGIS, no PyYAML (the project it creates needs them to build).

    scaffold.py --template sheet-inset|town-plan|atlas|web-map --tokens design/tokens.json --product NAME --name SLUG --out DIR [--crs EPSG:25833]
                [--format FORMAT] [--scale SCALE]

--product is the `name` of a product in `tailoring.brief.products` of the tokens: its `format` and `scale` fill the project. The
medium of the product follows the template (MEDIA): a printed sheet needs `medium` print and a scale like 1:25000, a web map `medium`
screen and a zoom range like "zoom 12 to 16". --name is the slug of the project (`<name>.qgz`). --crs is the project CRS (default
EPSG:25833). --format and --scale stand in for the product's own (a brief that leaves them open, as imhof writes it when nobody
said them: the probe of imhof's stage 6b takes the working scale from `assumptions`); they are checked like the brief's, the
tokens are not changed, and a line names each one as not from the brief. The templates are the folders below templates/
(now: sheet-inset, a printed sheet with an inset map, build stages 1 to 5; town-plan, a town plan of a map page with a grid and a
page of legend and street index, stages 1 to 5 as well; atlas, an atlas series of an overview, the sheets and a register, stages
1 to 5; web-map, PMTiles tiles, glyphs, a range server and an offline viewer). A template's files below its own folders (town-plan:
tutorial/04b-grid-and-index.md, atlas: tutorial/04b-sheets-and-register.md) are copied into the same folders.
A print template (MEDIA) also gets the shared chapters of the tutorial, assets/templates/tutorial/*.md, into tutorial/, their
slots filled; a template's own chapter of the same name goes before the shared one (web-map gets no tutorial: its README is enough).

It creates, in DIR: the files of the template with their slots filled ({{name}}, {{product}}, {{format}}, {{scale}}, {{crs}},
{{tokens}}: the tokens path relative to DIR, {{skill_scripts}}: the absolute path of this folder), a `data-sources.yaml` made from
assets/templates/data-sources.yaml with one layer stub per content class of the tokens (bottom to top: areas, lines, points), and
`models/prepare_layer.model3`, copied byte for byte from assets/models/ (the processing model a `prepare` step can name; make_models.py
builds it), and `.claude/rules/map-style.md`, copied from assets/templates/map-style.md (the one source of that rule: no copy is kept in a template).
The same rule goes into the map folder too when the tokens lie in a folder called `design`: the map folder is its parent, so a session
that reads a .qml or design/ file there loads the rule as well (a path-scoped rule is documented for the folder that holds `.claude`;
its globs are relative, so the one file fits both places). A rule that exists there already is not a conflict: it stays, and the
command says `kept <path> (exists)`.

It never overwrites. If any target exists (or a file stands where a folder is needed) it writes nothing at all, lists the
files and exits 1. A tokens file without formatVersion "1.0" is refused like build_assets.py does (exit 1, nothing written,
a pointer to *Migrating a project* in imhof's references/tokens-format.md). Exit 0; 1 on a refusal; 2 when the tokens cannot be read.

    import scaffold
    scaffold.scaffold("sheet-inset", "design/tokens.json", "my-map", "Sheet", "sheet")    # the paths written
    scaffold.map_rule_target("design/tokens.json")      # <cwd>/.claude/rules/map-style.md; None when the folder is not `design`
    # raises scaffold.Refused (.lines: what to tell the user) or scaffold.LegacyTokens (a 0.x file)

For a Ruby reader: a dict is a Hash, a list an Array; an f-string f"{x}" is "#{x}"; `raise X(...)` in a function and
`except X as e:` in the caller is `raise`/`rescue => e`; `open(path, "x")` creates a file and fails when it exists (no overwrite);
`re.sub(pattern, fn, text)` is `text.gsub(pattern) { fn.(Regexp.last_match) }`; `json.dumps(s)` doubles as a quoted YAML string.
"""
import argparse
import json
import os
import re
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_assets  # noqa: E402  (its refusal text for a 0.x file, so both commands say the same)
import tokens_io  # noqa: E402
import web_style  # noqa: E402
from tokens_io import ext  # noqa: E402

SCRIPTS = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(SCRIPTS)
TEMPLATES = os.path.join(SKILL, "templates")
SHARED = os.path.join(SKILL, "assets", "templates")
SLOTS = ("name", "product", "format", "scale", "crs", "skill_scripts", "tokens")
SLOT = re.compile(r"\{\{(\w+)\}\}")
SCALE = re.compile(r"1:[1-9]\d*")                   # as datasources.SCALE, which needs PyYAML to import
MEDIA = {"sheet-inset": "print", "town-plan": "print", "atlas": "print", "web-map": "screen"}   # the medium of the product each template is made for
WEB_REFERENCE_SCALE = "1:25000"                     # project.scale of a web map's data-sources.yaml: it only sizes the QGIS styles (the web has zoom)
SLUG = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*")
RESERVED = "meine-"                                  # the hand-made project of the user: no build writes to it
FORMS = {"area": "polygon", "line": "line", "point": "point", "special": "point", "label": "point"}   # symbol form → data geometry
RANK = {"polygon": 0, "line": 1, "point": 2}        # bottom to top
MAP_STYLE = (".claude/rules/map-style.md", "map-style.md")      # (target in the project, file in assets/templates)
MODELS = ("models/prepare_layer.model3", os.path.join(SKILL, "assets", "models", "prepare_layer.model3"))      # (target, source): in every project
TUTORIAL = os.path.join(SHARED, "tutorial")         # the shared chapters → tutorial/ of a print project; a template's own file of the same name wins


class Refused(Exception):
    """The scaffold stops, nothing written. `lines` is what to tell the user: the first is the reason, the others its details."""
    def __init__(self, *lines: str):
        super().__init__(lines[0])
        self.lines = list(lines)


class LegacyTokens(Exception):
    """The tokens file is a 0.x file (or has an unknown formatVersion). `tokens` is the loaded Tokens, for build_assets.refuse."""
    def __init__(self, tokens):
        super().__init__("the tokens are not format 1.0")
        self.tokens = tokens


def templates() -> list:
    """The names of the templates: the folders below templates/."""
    if not os.path.isdir(TEMPLATES):
        return []
    return sorted(name for name in os.listdir(TEMPLATES) if os.path.isdir(os.path.join(TEMPLATES, name)))


def fill(text: str, values: dict, python: bool = False) -> str:
    """`text` with every {{slot}} replaced by its value. In Python source (`python`) the value is escaped for a string literal
    in double quotes, so a Windows path or a quote in a name cannot break the file. ValueError for a slot nobody fills."""
    def value(match):
        name = match.group(1)
        if name not in values:
            raise ValueError(f"unknown slot {{{{{name}}}}}")
        return json.dumps(values[name], ensure_ascii=False)[1:-1] if python else values[name]
    return SLOT.sub(value, text)


def read_text(path: str) -> str:
    with open(path, encoding="utf-8") as f:
        return f.read()


def product_named(T, name: str, template: str, overrides: dict = None) -> dict:
    """The product `name` of tailoring.brief.products, as a dict with a `format` and a `scale`, for `template`: its medium is the
    one the template is made for (MEDIA), its scale like 1:25000 for a print sheet and like "zoom 12 to 16" for a screen map.
    `overrides` ({"format": …, "scale": …}, a None value is no override) replaces the product's values in the copy returned.
    Refused with the list of products when there is no such one, or it does not fit the template."""
    brief = (ext(T.data).get("tailoring") or {}).get("brief")
    products = brief.get("products") if isinstance(brief, dict) else None
    products = [p for p in products if isinstance(p, dict)] if isinstance(products, list) else []
    found = next((p for p in products if p.get("name") == name), None)
    if found is None:
        names = ", ".join(repr(p.get("name")) for p in products) or "none"
        raise Refused(f"no product {name!r} in tailoring.brief.products of the tokens", f"  the products there: {names}")
    medium = MEDIA[template]
    if found.get("medium") != medium:
        raise Refused(f"product {name!r} has medium {found.get('medium')!r}: {template} is for a {medium} product")
    found = {**found, **{key: value for key, value in (overrides or {}).items() if value is not None}}
    for key in ("format", "scale"):
        if not isinstance(found.get(key), str) or not found[key].strip():
            raise Refused(f"product {name!r} has no {key}: a {template} project needs one (tailoring.brief.products)")
    if medium == "print" and not SCALE.fullmatch(found["scale"].strip()):
        raise Refused(f"product {name!r}: scale {found['scale']!r} is not a scale like 1:25000")
    if medium == "screen" and web_style.zoom_range(found["scale"]) is None:
        raise Refused(f"product {name!r}: scale {found['scale']!r} is not {web_style.ZOOM_HINT}")
    return found


def map_rule_target(tokens: str) -> str | None:
    """Where the map-style rule goes in the map folder: `<map>/.claude/rules/map-style.md` when the tokens file lies in a folder
    called `design` (the map folder is its parent), else None."""
    folder = os.path.dirname(os.path.abspath(tokens))
    if os.path.basename(folder) != "design":
        return None
    return os.path.join(os.path.dirname(folder), *MAP_STYLE[0].split("/"))


def symbol_form(T, entry) -> str | None:
    """The form of the symbol a content class names (area, line, point, special, label), or None when it names none."""
    groups = {".".join(path): group for path, group in tokens_io.groups_with(T.data, "symbol")}
    alias = entry.get("symbol") if isinstance(entry, dict) else None
    match = tokens_io.ALIAS.match(alias) if isinstance(alias, str) else None
    group = groups.get(match.group(1)) if match else None
    symbol = ext(group).get("symbol") if group is not None else None
    return symbol.get("form") if isinstance(symbol, dict) else None


def quoted(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


def layer_stub(layer_id: str, content: str, geometry: str | None, label: bool, crs: str) -> str:
    """The text of one layer in data-sources.yaml for the content class `content`, with `<…>` where the user decides."""
    where = f"data/prepared/{layer_id}.gpkg"
    lines = [
        f"  - id: {quoted(layer_id)}                # content class {quoted(content)}",
        f"    file: {where}",
        f"    layer: {quoted(layer_id)}",
        f"    geometry: {geometry or 'polygon'}           # polygon | line | point" + ("" if geometry else " (not known from the symbol: check)"),
        "    fields:                     # the attributes the map reads: name → type (String | Integer | Real)",
        "      <attribute>: String",
        f"    crs: {quoted(crs)}",
        "    licence: <e.g. dl-de/by-2-0, ODbL 1.0>",
        "    attribution: <exact credit line>",
        "    resampling: none            # vector layer; a raster says nearest | mode | bilinear | cubic",
        "    fetch: |                    # shell commands that download the data and write it into the `file` and `layer` above",
        f"      <shell commands that write {where}>",
        "    prepare: |                  # ogr2ogr / gdalwarp commands that work on that same `file` in place",
        f"      <ogr2ogr / gdalwarp commands that clip, select or simplify {where}>",
        "    floor:                      # the least number of features of `file` / `layer` after each step",
        "      fetch: <n>",
        "      prepare: <n>",
        f"    content: {quoted(content)}",
    ]
    if label:
        lines += ["    labels:                     # this class draws no symbol, only the labels of its layer",
                  "      field: <attribute>        # one of `fields`",
                  "      typography: typography.<role>   # a typography path in tokens.json"]
    return "\n".join(lines) + "\n"


def layer_stubs(T, crs: str) -> list:
    """One stub per content class of the tokens, bottom to top (areas, lines, points; a label class last of the points)."""
    classes = ext(T.data).get("content")
    classes = classes if isinstance(classes, dict) else {}
    rows = []
    for index, (name, entry) in enumerate(classes.items()):
        form = symbol_form(T, entry)
        geometry = FORMS.get(form)
        rows.append((RANK.get(geometry, 0), form == "label", index, name, geometry))
    used, stubs = set(), []
    for _, label, _, name, geometry in sorted(rows, key=lambda row: row[:3]):
        stem = re.sub(r"[^A-Za-z0-9_-]+", "-", name).strip("-") or "layer"
        layer_id, count = stem, 1
        while layer_id in used:                      # two class names that read the same as a file name
            count += 1
            layer_id = f"{stem}-{count}"
        used.add(layer_id)
        stubs.append(layer_stub(layer_id, name, geometry, label, crs))
    return stubs


def data_sources_text(T, product_name: str, scale: str, crs: str, web: bool = False) -> str:
    """The shared data-sources.yaml up to `layers:` with the project filled in, then one stub per content class. For a web map
    (`web`) `scale` is the reference scale of the QGIS styles and the comment says that a web map has zoom levels instead."""
    template = read_text(os.path.join(SHARED, "data-sources.yaml"))
    head, marker, _ = template.partition("\nlayers:\n")
    if not marker:
        raise RuntimeError("the shared data-sources template has no `layers:` line")
    for pattern, value in ((r"^(  name: ).*$", quoted(product_name)), (r"^(  crs: )EPSG:25833(?=\s)", quoted(crs)),
                           (r"^(  scale: )1:<n>(?=\s)", quoted(scale))):
        head, count = re.subn(pattern, lambda match, value=value: match.group(1) + value, head, count=1, flags=re.M)
        if count != 1:
            raise RuntimeError(f"the shared data-sources template has no line like {pattern!r}")
    if web:
        head = head.replace("# the reference scale of the print sheet", "# a web map has zoom levels (PRODUCT_ZOOM in build_tiles.py): this only sizes the QGIS styles", 1)
    stubs = layer_stubs(T, crs)
    return head + "\nlayers:\n" + "\n".join(stubs)


def template_files(template: str) -> list:
    """[(path in the project with /, source path)] of the files of a template, in order."""
    root = os.path.join(TEMPLATES, template)
    found = []
    for here, folders, names in os.walk(root):
        folders[:] = sorted(name for name in folders if name != "__pycache__")
        for name in sorted(names):
            if not name.endswith(".pyc"):
                source = os.path.join(here, name)
                found.append((os.path.relpath(source, root).replace(os.sep, "/"), source))
    return found


def tutorial_files(template: str) -> list:
    """[(path in the project with /, source path)] of the shared tutorial chapters a project of `template` gets: none for a
    screen template, else every TUTORIAL/*.md that the template has no own file of the same name for."""
    if MEDIA[template] != "print" or not os.path.isdir(TUTORIAL):
        return []
    own = {rel for rel, _ in template_files(template)}
    shared = [(f"tutorial/{name}", os.path.join(TUTORIAL, name)) for name in sorted(os.listdir(TUTORIAL)) if name.endswith(".md")]
    return [(rel, source) for rel, source in shared if rel not in own]


def relative_tokens(tokens: str, out: str) -> str:
    """The tokens path as the project reaches it, written with / (the absolute path when it is on another drive)."""
    try:
        return os.path.relpath(os.path.abspath(tokens), os.path.abspath(out)).replace(os.sep, "/")
    except ValueError:
        return os.path.abspath(tokens).replace(os.sep, "/")


def conflicts(out: str, targets: list) -> list:
    """The targets that would overwrite something (absolute paths): one that exists, or the topmost file that stands where
    a folder is needed for one."""
    root = os.path.abspath(out)
    found = []
    for rel in targets:
        path = os.path.join(root, *rel.split("/"))
        blocker, here = None, os.path.dirname(path)
        while True:                                   # up to the project folder; the last file met is the topmost
            if os.path.lexists(here) and not os.path.isdir(here):
                blocker = here
            if here == root or here == os.path.dirname(here):
                break
            here = os.path.dirname(here)
        culprit = path if os.path.lexists(path) else blocker
        if culprit and culprit not in found:
            found.append(culprit)
    return found


def scaffold(template: str, tokens: str, out: str, product: str, name: str, crs: str = "EPSG:25833", format: str = None,
             scale: str = None) -> list:
    """Create the project of `template` in `out` and return the paths written (see the module text). `format` and `scale`
    stand in for the product's own (--format, --scale).

    Everything is made in memory and checked first; the files are written only when none of them exists. Refused (nothing
    written) for an unknown template, a name that is no slug, a product that does not fit the template (print for sheet-inset,
    town-plan and atlas, screen for web-map), or any existing target;
    LegacyTokens for a tokens file that is not format 1.0; OSError when the tokens cannot be read."""
    if template not in templates():
        raise Refused(f"no template {template!r}", f"  the templates: {', '.join(templates()) or 'none'}")
    if not SLUG.fullmatch(name) or name.lower().startswith(RESERVED):
        raise Refused(f"--name {name!r} must be a slug of letters, digits, - and _ that does not start with {RESERVED}",
                      f"  ({RESERVED}<name>.qgz is the project you make by hand: no build writes to it)")
    T = tokens_io.load(tokens)
    if not T.strict:
        raise LegacyTokens(T)
    sheet = product_named(T, product, template, {"format": format, "scale": scale})
    scale = sheet["scale"].strip()                   # "1:25000" of a sheet, "zoom 12 to 16" of a screen map
    web = MEDIA[template] == "screen"
    values = {"name": name, "product": product, "format": sheet["format"].strip(), "scale": scale, "crs": crs,
              "skill_scripts": SCRIPTS, "tokens": relative_tokens(tokens, out)}
    files = []
    try:
        for rel, source in template_files(template):
            files.append((rel, fill(read_text(source), values, python=rel.endswith(".py")), source))
        for rel, source in tutorial_files(template):
            files.append((rel, fill(read_text(source), values), None))
        files.append(("data-sources.yaml", data_sources_text(T, product, WEB_REFERENCE_SCALE if web else scale, crs, web), None))
        target, shared = MAP_STYLE
        rule = fill(read_text(os.path.join(SHARED, shared)), values)
        files.append((target, rule, None))
        files.append((MODELS[0], read_text(MODELS[1]), None))     # as it is: a model has no slots
    except ValueError as error:                      # a slot no one fills
        raise Refused(f"template {template}: {error}") from None
    clash = conflicts(out, [rel for rel, _, _ in files])
    outside = []                                     # (path, content, source) beyond the project folder: the rule in the map folder
    in_map = map_rule_target(tokens)
    if in_map and in_map != os.path.join(os.path.abspath(out), *target.split("/")) and not os.path.lexists(in_map):
        map_folder = os.path.dirname(os.path.dirname(os.path.dirname(in_map)))
        clash += [path for path in conflicts(map_folder, [target]) if path not in clash]      # a file where a folder is needed
        outside.append((in_map, rule, None))
    if clash:
        raise Refused(f"{len(clash)} file(s) exist already, nothing written (scaffold never overwrites):", *[f"  {path}" for path in clash])
    written = []
    try:
        for path, content, source in [(os.path.join(out, *rel.split("/")), content, source) for rel, content, source in files] + outside:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "x", encoding="utf-8", newline="\n") as f:      # "x": fails when the file exists, even if it appeared just now
                f.write(content)
            written.append(path)
            if source:
                shutil.copymode(source, path)
    except OSError as error:
        for path in written:
            os.remove(path)
        raise Refused(f"cannot write the project: {error}", "  nothing is left of this run") from None
    return written


def main(argv: list = None) -> int:
    parser = argparse.ArgumentParser(description="Create a map project from a template (never overwrites).")
    parser.add_argument("--template", required=True, help=f"the template: {', '.join(templates()) or 'none found'}")
    parser.add_argument("--tokens", required=True, help="tokens.json (format 1.0); its brief names the products")
    parser.add_argument("--product", required=True, help="the `name` of a product in tailoring.brief.products")
    parser.add_argument("--name", required=True, help="the slug of the project: <name>.qgz")
    parser.add_argument("--out", required=True, help="the project folder, made when needed")
    parser.add_argument("--crs", default="EPSG:25833", help="the project CRS (default EPSG:25833)")
    parser.add_argument("--format", help="the format instead of the product's (a brief that leaves it open): an assumption")
    parser.add_argument("--scale", help="the scale or zoom range instead of the product's (a brief that leaves it open): an assumption")
    args = parser.parse_args(argv)
    try:
        written = scaffold(args.template, args.tokens, args.out, args.product, args.name, args.crs, args.format, args.scale)
    except Refused as refusal:
        print(f"error: {refusal.lines[0]}")
        for line in refusal.lines[1:]:
            print(line)
        return 1
    except LegacyTokens as legacy:
        return build_assets.refuse(legacy.tokens, args.tokens)
    except (OSError, ValueError) as error:             # json.JSONDecodeError is a ValueError
        print(f"cannot read {args.tokens}: {error}")
        return 2
    except build_assets.SHAPE_ERRORS as error:
        return build_assets.malformed(args.tokens, error)
    for path in written:
        print(f"wrote {os.path.relpath(path, args.out).replace(os.sep, '/')}")
    in_map = map_rule_target(args.tokens)
    if in_map and os.path.lexists(in_map) and in_map not in map(os.path.abspath, written):
        print(f"kept {in_map} (exists)")
    for key in ("format", "scale"):
        if getattr(args, key) is not None:
            print(f"{key} {quoted(getattr(args, key))} from --{key}, not from the brief: record it as an assumption")
    print(f"scaffolded {args.template} for \"{args.product}\" into {args.out}: {len(written)} files")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
