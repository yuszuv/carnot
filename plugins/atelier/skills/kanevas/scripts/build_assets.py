#!/usr/bin/env python3
"""Build the assets a map is made from out of a tokens.json (format 1.0): library, palette, MapLibre, Typst, variables, fonts.

Needs: Python 3, numpy. With --data-sources also PyYAML (QGIS's Python brings both). The portable part needs no QGIS; the layer styles
need PyQGIS (a Python that has none runs the script again with QGIS's, when QGIS is found).

    build_assets.py tokens.json --out design/build [--data-sources data-sources.yaml]
        writes qgis-symbols.xml, palette.gpl, tokens.typ, maplibre-colors.json, maplibre-sizes.json (with a screen zoom rule),
        project-variables.json, fonts.md, and crs.wkt (when project.crs of data-sources.yaml is no EPSG code).
        With --data-sources it also writes maplibre-style.json (a MapLibre base style, checked with npx when there is one);
        with QGIS and --data-sources styles/<layer id>.qml and styles/<layer id>.greyscale.qml.
        With QGIS's Python, or else rsvg-convert, and any pattern or special symbol in the tokens: sprite.png, sprite.json,
        sprite@2x.png and sprite@2x.json (sprite.py).
        Labels need glyphs, and glyphs need `build_pbf_glyphs` or `npx` (template web-map, build_glyphs.py): without either the style is
        written without text layers and the line `labels off: no glyph builder` says so. A style that npx could not check is reported as `not checked: npx missing` or `not checked: npx could not run the validator` (offline).
        Exit 0; 1 when the file is a 0.x file or has errors (nothing is written then); 2 when it cannot be read.

    import build_assets
    written = build_assets.build_portable(T, "design/build")     # the paths written; [] and nothing on disk when T.errors
    # the layer styles themselves are made by layer_styles.py (layer_qml, styles_texts); this file is the command line and the flow

Everything is checked first and written after: a file in format 0.x (no formatVersion) is refused with a pointer to
*Migrating a project* in imhof's references/tokens-format.md; so is any error of the tokens, the zoom rule, the project variables
or the data-sources file. Without QGIS the line `not built without QGIS: styles/*.qml, sprite` says what is missing
(only `styles/*.qml` when rsvg-convert made the sprite).

The layer styles (QML) are made by layer_styles.py; this file is the command line and the flow (check everything, then write).

For a Ruby reader: a dict is a Hash, a list an Array, `for x in xs:` is `xs.each do |x|`, an f-string f"{x}" is "#{x}",
`x or y` is `x || y`, `dict.setdefault(k, v)` is `hash[k] ||= v`, `def f(x: str) -> int:` only annotates types (nothing is
enforced), `re.sub(pattern, fn, text)` is `text.gsub(pattern) { fn.(Regexp.last_match) }`, and a `with … as x:` block is a method that yields.
"""
import argparse
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import layer_styles  # noqa: E402
import map_assets  # noqa: E402
import qgis_run  # noqa: E402
import sprite as sprite_module  # noqa: E402  (`sprite` is a parameter name below)
import tokens_io  # noqa: E402
import web_style  # noqa: E402
from tokens_io import ext, groups_with  # noqa: E402

SHAPE_ERRORS = layer_styles.SHAPE_ERRORS                               # what a token file of the wrong shape raises
REEXEC = qgis_run.REEXEC                                               # set in the child that runs the build again with QGIS's Python
NO_QGIS_LINE = "not built without QGIS: styles/*.qml, sprite"            # no QGIS and no rsvg-convert
NO_QGIS_STYLES_LINE = "not built without QGIS: styles/*.qml"             # the sprite was built by rsvg-convert
LABELS_OFF_LINE = "labels off: no glyph builder"                    # no build_pbf_glyphs and no npx: the style has no text layers
EPSG_CODE = re.compile(r"\s*EPSG:\d+\s*", re.IGNORECASE)
WKT_START = re.compile(r"\s*[A-Z_]+\[")          # PROJCRS[…, GEOGCS[…, COMPD_CS[…


def dumps(data) -> str:
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


def weight_label(weight) -> str:
    """400 → '400 Regular'; a weight without a usual name stays as written."""
    return f"{weight} {qgis_run.WEIGHT_NAMES[weight]}" if weight in qgis_run.WEIGHT_NAMES else str(weight)


def fonts_md(T: tokens_io.Tokens, head: str) -> str:
    """The font families the typography tokens name, each with its weights and the tokens that use it, and why they matter."""
    families = {}                                    # family → {"weights": set, "tokens": [paths]}, in order of first use
    for path, token in T.design("typography").items():
        family = qgis_run.first_family(token)
        if family is None:
            continue
        entry = families.setdefault(family, {"weights": set(), "tokens": []})
        weight = token["$value"].get("fontWeight", 400)
        entry["weights"].add(weight if tokens_io.is_number(weight) else str(weight))
        entry["tokens"].append(path)
    lines = [f"<!-- {head} -->", "", "# Fonts", "",
             "The map names these font families. QGIS replaces a font it cannot find silently: there is no error, the labels "
             "are drawn in another face and the map looks wrong. Install every family below, in every weight listed, before "
             "you open or build the project. `qgis_run.py env --tokens tokens.json` lists the ones this machine lacks.", ""]
    if not families:
        return "\n".join(lines + ["No typography token names a font family.", ""])
    lines += ["| family | weights | used by |", "|---|---|---|"]
    for family, entry in families.items():
        weights = sorted(entry["weights"], key=str)      # 400 before 700; a weight written as a word after them
        lines.append(f"| {family} | {', '.join(weight_label(w) for w in weights)} | {', '.join(entry['tokens'])} |")
    return "\n".join(lines + [""])


def crs_wkt(ds: dict, T: tokens_io.Tokens):
    """The WKT text of project.crs when it is no EPSG code, else None. A value that is neither an EPSG code nor WKT is an error
    (a missing project.crs is the data-sources check's to report)."""
    project = ds.get("project") if isinstance(ds.get("project"), dict) else {}
    crs = project.get("crs")
    if not isinstance(crs, str) or not crs.strip() or EPSG_CODE.fullmatch(crs):
        return None
    if not WKT_START.match(crs):
        T.errors.append(f"project.crs {crs!r} is neither an EPSG code (EPSG:25833) nor WKT text (PROJCRS[…])")
        return None
    return crs.strip() + "\n"


def web_texts(T: tokens_io.Tokens, ds, colors: dict, sizes, sprite: bool, labels: bool = True) -> dict:
    """{"maplibre-style.json": text (with `ds`), and with `sprite` the sprite files}; the style names the sprite's images only
    when the sprite is made, and has its label layers only with `labels`. A class that cannot be drawn, two images with one name
    (checked with or without a rasteriser) or a rasteriser that fails is an error in T.errors (and the result {})."""
    try:
        if sprite:
            files = sprite_module.sprite_files(T)          # checks the names first, with or without a rasteriser
        else:
            sprite_module.check_names(T)                   # no sprite is made: the names are checked all the same
            files = None
        images = json.loads(files["sprite.json"]) if files else None
        style = {"maplibre-style.json": dumps(web_style.maplibre_style(T, ds, colors, sizes, images, labels))} if ds is not None else {}
    except ValueError as error:
        T.errors.append(str(error))
        return {}
    return {**style, **(files or {})}


def portable_texts(T: tokens_io.Tokens, ds: dict = None, source: str = "tokens.json", styles: bool = False,
                   sprite: bool = False, labels: bool = True) -> dict:
    """{file name: text or bytes} of the portable assets, in the order they are written. Checks as it goes: whatever is wrong
    goes into T.errors (a token, the palette, the shape of a symbol, the zoom rule, a project variable, the data-sources file) and the caller decides
    whether to write. The zoom rule is read only when it passed its check. With `ds` and no error so far the MapLibre style
    is added; with `sprite` also the sprite (sprite.rasteriser says whether this Python can make it), with `labels` False no label layers; with `styles` (and
    QGIS's Python) the layer styles as "styles/<id>.qml" and "styles/<id>.greyscale.qml"."""
    meta = ext(T.data)
    prefix = meta.get("qgisPrefix") or meta.get("prefix", "ds")
    name = meta.get("name", prefix)
    head = f"generated from {source} — do not edit"
    palette = T.of_type("palette.", "color")
    roles = T.of_type("role.", "color")
    hexes = map_assets.check_palette(T, palette, "")
    map_assets.check_symbol_shapes(T)                   # a symbol the library would leave out is an error, not a gap
    errors_before = len(T.errors)
    map_assets.check_screen(T)
    screen_ok = len(T.errors) == errors_before          # maplibre-sizes.json is built only from a rule that passed
    role_hex = {path: T.resolve(token["$value"])[1] for path, token in roles.items()}
    colors = map_assets.maplibre_colors(hexes, role_hex)
    texts = {
        "qgis-symbols.xml": map_assets.qgis_xml(T, list(groups_with(T.data, "symbol")), prefix, head),
        "palette.gpl": map_assets.palette_gpl(palette, hexes, name, head),
        "tokens.typ": map_assets.tokens_typ(T, hexes, roles, role_hex, head),
        "maplibre-colors.json": dumps(colors),
    }
    sizes = map_assets.maplibre_sizes(T) if screen_ok else None
    if sizes is not None:
        texts["maplibre-sizes.json"] = dumps(sizes)
    variables = map_assets.project_variables(T)
    texts["project-variables.json"] = dumps(variables)
    texts["fonts.md"] = fonts_md(T, head)
    if ds is not None:
        import datasources                                 # needs PyYAML, which a run without --data-sources does not
        try:
            errors, warnings = datasources.validate(ds, T)
            T.errors += errors
            T.warnings += warnings
            wkt = crs_wkt(ds, T)
        except SHAPE_ERRORS as error:                      # the data-sources file has a shape the checks did not expect: not the tokens' fault
            T.errors.append(f"the data-sources file is malformed: {type(error).__name__}: {error}")
            wkt = None
        if wkt is not None:
            texts["crs.wkt"] = wkt
        if styles and not T.errors:
            texts.update(layer_styles.styles_texts(T, ds, texts["qgis-symbols.xml"], variables))
    if not T.errors:
        texts.update(web_texts(T, ds, colors, sizes, sprite, labels))
    return texts


def check_style(T: tokens_io.Tokens, texts: dict):
    """Check the MapLibre style of `texts` with the style spec's validator (web_style.validate_style); its errors go to
    T.errors as `maplibre-style.json: <line>`. None when the check ran (or there is no style to check), else why it did not:
    web_style.NPX_MISSING or web_style.NPX_FAILED."""
    if "maplibre-style.json" not in texts:
        return None
    with tempfile.TemporaryDirectory(prefix="kanevas-style-") as tmp:
        path = os.path.join(tmp, "maplibre-style.json")
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(texts["maplibre-style.json"])
        found = web_style.validate_style(path)
    if isinstance(found, str):
        return found
    prefix = re.compile(re.escape(path) + r":\d+:\s*")                  # the validator writes <path>:<line>: <message>
    T.errors += [f"maplibre-style.json: {prefix.sub('', line)}" for line in found]
    return None


def write_files(out: str, texts: dict) -> list:
    """Write `texts` ({name with / for folders: text or bytes}) into `out`, made when needed, and return the paths. Bytes (a PNG)
    are written as they are, text as UTF-8 with \\n line ends. The one writer of the assets: write_texts, the sprite and the
    layer styles all go through it."""
    os.makedirs(out, exist_ok=True)
    written = []
    for name, content in texts.items():
        path = os.path.join(out, *name.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if isinstance(content, bytes):
            with open(path, "wb") as f:
                f.write(content)
        else:
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(content)
        written.append(path)
    return written


def write_texts(T: tokens_io.Tokens, out: str, texts: dict) -> list:
    """Write `texts` into `out` and return the paths. With any error in T.errors nothing is written (not even `out` is made)
    and the result is []."""
    T.errors = list(dict.fromkeys(T.errors))               # drop duplicates, keep order (like Array#uniq)
    if T.errors:
        return []
    return write_files(out, texts)


def build_portable(T: tokens_io.Tokens, out: str, ds: dict = None, source: str = "tokens.json", styles: bool = False,
                   sprite: bool = False) -> list:
    """Write the portable assets into `out` and return their paths. With any error in T.errors nothing is written
    (not even `out` is made) and the result is []. `ds` is a loaded data-sources.yaml, `source` the tokens file's name,
    `styles` asks for the layer styles too (they need `ds` and QGIS's Python: see portable_texts), `sprite` for the sprite.
    The MapLibre style is not checked with npx here (main does)."""
    return write_texts(T, out, portable_texts(T, ds, source, styles, sprite))


def refuse(T: tokens_io.Tokens, tokens_path: str) -> int:
    """Exit 1 for a file kanevas does not read (format 0.x, or a formatVersion it does not know); nothing is written."""
    if ext(T.data).get("formatVersion") is None:
        print(f"error: {tokens_path} has no formatVersion: it is a 0.x file, and kanevas reads format 1.0 only")
        print("  Migrate it first: see *Migrating a project* in imhof's references/tokens-format.md")
    for line in T.errors:
        print(f"error: {line}")
    print("nothing written")
    return 1


def malformed(path: str, error: Exception) -> int:
    """Exit 1 for a tokens file whose shape the readers cannot take (a root that is no object, a role whose $value is a
    number): one error line instead of a Traceback. Nothing was written: every text is made before any file is."""
    print(f"error: {path} is malformed: {type(error).__name__}: {error}")
    print("nothing written")
    return 1


def main(argv: list = None) -> int:
    parser = argparse.ArgumentParser(description="Build the portable map assets from a tokens.json (format 1.0).")
    parser.add_argument("tokens", help="tokens.json (format 1.0)")
    parser.add_argument("--out", required=True, help="folder for the assets, made when needed")
    parser.add_argument("--data-sources", help="data-sources.yaml: checked against tokens.json; a project CRS that is no EPSG code is written to crs.wkt")
    args = parser.parse_args(argv)
    hidden = qgis_run.qgis_available() and importlib.util.find_spec("qgis") is None    # QGIS is on this machine, not in this Python
    if args.data_sources and hidden and not os.environ.get(REEXEC):
        # the styles are made by QGIS's own Python, which runs this script again; REEXEC stops that from repeating
        # when the Python found (KANEVAS_QGIS_PYTHON) cannot import qgis either
        return subprocess.call([*qgis_run.find_qgis_python(), os.path.abspath(__file__), *(sys.argv[1:] if argv is None else argv)],
                               env={**os.environ, REEXEC: "1"})
    try:
        T = tokens_io.load(args.tokens)
    except (OSError, ValueError) as error:                 # json.JSONDecodeError is a ValueError
        print(f"cannot read {args.tokens}: {error}")
        return 2
    except SHAPE_ERRORS as error:
        return malformed(args.tokens, error)
    if not T.strict:                                       # no formatVersion, or one that is unknown
        return refuse(T, args.tokens)
    ds = None
    if args.data_sources:
        import datasources
        try:
            ds = datasources.load(args.data_sources)
        except (OSError, datasources.yaml.YAMLError) as error:
            print(f"cannot read {args.data_sources}: {error}")
            return 2
    with_qgis = qgis_run.qgis_available() and not (hidden and ds is not None)    # a Python that cannot import qgis makes no styles
    with_sprite = sprite_module.rasteriser() is not None                             # QGIS's QtSvg in this Python, or rsvg-convert
    labels = web_style.glyph_builder() is not None                               # build_pbf_glyphs or npx makes the glyphs the labels need
    try:
        texts = portable_texts(T, ds, os.path.basename(args.tokens), styles=with_qgis, sprite=with_sprite, labels=labels)
        not_checked = check_style(T, texts)
        written = write_texts(T, args.out, texts)
    except SHAPE_ERRORS as error:
        return malformed(args.tokens, error)
    for line in T.errors:
        print(f"error: {line}")
    for line in T.warnings:
        print(f"warning: {line}")
    if T.errors:
        print(f"nothing written — {len(T.errors)} errors, {len(T.warnings)} warnings")
        return 1
    styles = [path for path in written if os.path.basename(os.path.dirname(path)) == "styles"]
    portable = [path for path in written if path not in styles]
    print(f"→ {args.out}: {', '.join(os.path.basename(path) for path in portable)} — 0 errors, {len(T.warnings)} warnings")
    if ds is None:
        print("maplibre-style.json: not built, give --data-sources")
    else:
        print(f"not checked: {not_checked}" if not_checked else "maplibre-style.json: valid (MapLibre style spec)")
        if not labels and any(layer.get("labels") for layer in ds["layers"]):
            print(LABELS_OFF_LINE)
    sprite_files = [path for path in written if os.path.basename(path).startswith("sprite")]
    if sprite_files:
        print(f"sprite: {len(json.loads(texts['sprite.json']))} images at pixel ratio 1 and 2 ({', '.join(os.path.basename(path) for path in sprite_files if path.endswith('.png'))})")
    elif with_sprite:
        print("sprite: nothing to draw, tokens.json has no pattern and no special symbol")
    if not with_qgis:
        if hidden:
            print(f"{qgis_run.missing_message()} (the Python that was found cannot import qgis)")
        print(NO_QGIS_STYLES_LINE if sprite_files or with_sprite else NO_QGIS_LINE)
    else:
        print(f"styles/*.qml: {len(styles) // 2} layers, {len(styles)} files" if ds is not None
              else "styles/*.qml: not built, give --data-sources")
        if not with_sprite:
            print("sprite: not built, no rasteriser (QGIS's QtSvg in this Python, or rsvg-convert)")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")   # a Windows pipe defaults to cp1252, which has no "→"
    sys.exit(main())
