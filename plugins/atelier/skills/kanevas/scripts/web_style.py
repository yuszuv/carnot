#!/usr/bin/env python3
"""The web side of a map: a MapLibre base style (style spec 8), made from tokens.json and data-sources.yaml. Its sprite is sprite.py's.

Needs: Python 3, numpy, PyYAML. The style needs no QGIS. `validate_style` runs the optional `npx` (the MapLibre style spec's own
validator).

    import web_style
    style = web_style.maplibre_style(T, ds, colors, sizes)       # a dict, ready for json.dumps; warnings go to T.warnings
    web_style.validate_style("design/build/maplibre-style.json") # → [] (valid), error lines, or NPX_MISSING / NPX_FAILED (not checked)
    web_style.glyph_builder()                                    # ("build_pbf_glyphs" or "npx", path), or None: the labels' glyphs need one
    web_style.zoom_range("zoom 12 to 16")                        # → (12, 16); None for anything else

`colors` and `sizes` are maplibre-colors.json and maplibre-sizes.json (map_assets.maplibre_colors, maplibre_sizes; `sizes` is
None without a screen zoom rule). `labels=False` leaves the label layers and the `glyphs` URL out: build_assets does that when
`glyph_builder()` finds none (R6: it prints `labels off: no glyph builder`).

The style has one source, `kanevas`, a PMTiles archive tiles/<project.name>.pmtiles whose
source layers are named like the data layers (their `id`), one MapLibre layer for each symbol layer of each class of each
data layer, in the order of data-sources.yaml (one source of the order for QGIS and the web); labels come last, on top.
The filters come from datasources.class_conditions, the same rules the QML styles are made from, the ELSE class last
(`["!", ["any", …]]`): a value without a class is drawn as the else class, never lost.

Sizes: a width is the zoom rule's expression of its size alias (`sizes`); a number of mm gets the same rule (size_stops);
without a zoom rule a width is mm × pxPerMm, fixed (warning `no zoom rule: fixed px`). A road's edge is its own line below
the band, as wide as band + 2 × edge: the stops of both are added, because MapLibre allows `zoom` only at the top of an
expression. A pattern is a `fill-pattern` of the sprite (its ground a fill of its own below); a `special` symbol an icon.
Labels use the print size of the typography token (printSize, pt → mm) through the same zoom rule. They get the halo of
role.text.halo when its media include screen (tokens_io.halo_media); a print knockout has no part here.

For a Ruby reader: a dict is a Hash, a list an Array, `for x in xs:` is `xs.each do |x|`, an f-string f"{x}" is "#{x}",
`x or y` is `x || y`, `def f(x: str) -> int:` only annotates types (nothing is enforced), `yield` makes a lazy Enumerator,
`{**a, "k": v}` is `a.merge("k" => v)`, and `with … as x:` is a method that yields.
"""
import html
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import layer_styles  # noqa: E402
import map_assets  # noqa: E402
import qgis_run  # noqa: E402
import tokens_io  # noqa: E402
from sprite import CSS_PX_PER_MM, px_per_mm, sprite_name, warn, zoom_rule  # noqa: E402,F401  (web_style.CSS_PX_PER_MM and the others stay reachable)
from tokens_io import ALIAS, ext, groups_with  # noqa: E402

SPEC_VERSION = 8
SOURCE = "kanevas"
GLYPHS = "glyphs/{fontstack}/{range}.pbf"
DEFAULT_OUTLINE_MM = 0.15                    # QGIS's default outline of a fill and of a marker (map_assets.qgis_layer)
DEFAULT_MARKER_OUTLINE_MM = 0.2
CAPS = {"flat": "butt", "square": "square", "round": "round"}      # QGIS cap style → MapLibre line-cap
JOINS = {"miter": "miter", "bevel": "bevel", "round": "round"}
# The npm packages npx fetches on its first run, pinned to an exact version: no other code runs than the one asked for (SKILL.md, stage 3)
VALIDATOR = ("-p", "@maplibre/maplibre-gl-style-spec@27.4.0", "gl-style-validate")    # the style validator
FONTNIK = ("-p", "fontnik@0.7.7", "build-glyphs")                                    # the glyph builder when build_pbf_glyphs is missing
NPX_MISSING = "npx missing"                  # validate_style: not checked, there is no npx
NPX_FAILED = "npx could not run the validator"          # … npx is there but could not fetch or start the package (offline)
ZOOM_RANGE = re.compile(r"zoom (\d{1,2}) to (\d{1,2})")
MAX_ZOOM = 22
ZOOM_HINT = f"a zoom range like 'zoom 12 to 16' (0 to {MAX_ZOOM}, low to high)"     # what a refusal says a zoom range is


# ---------------------------------------------------------------- sizes as zoom expressions

def is_stops(expression) -> bool:
    return isinstance(expression, list) and expression[:1] == ["interpolate"]


def mapped(expression, change):
    """`expression` (a px number, or an interpolate over the zoom) with `change` applied to every px value."""
    if not is_stops(expression):
        return change(expression)
    stops = expression[3:]
    return [*expression[:3], *(value if index % 2 == 0 else change(value) for index, value in enumerate(stops))]


def scaled(expression, factor: float):
    return mapped(expression, lambda px: round(px * factor, 3))


def added(first, second):
    """The sum of two widths. Two zoom expressions have the same zoom steps (one rule made them), so their stops add up."""
    if not is_stops(first) and not is_stops(second):
        return round(first + second, 3)
    if not is_stops(first):
        return mapped(second, lambda px: round(px + first, 3))
    if not is_stops(second):
        return mapped(first, lambda px: round(px + second, 3))
    px = iter(second[4::2])
    return [*first[:3], *(value if index % 2 == 0 else round(value + next(px), 3) for index, value in enumerate(first[3:]))]


class Build:
    """What the layers of one style are made with: tokens, colours, sizes and the sprite; their warnings go to T."""

    def __init__(self, T, colors: dict, sizes, sprite):
        self.T, self.colors, self.sizes, self.sprite = T, colors, sizes, sprite or {}

    def warn(self, text: str) -> None:
        warn(self.T, text)

    def colour(self, value) -> str:
        """The hex of a colour given as an alias: the table of maplibre-colors.json, else the tokens."""
        return self.colors.get(value) or self.T.resolve(value)[1]

    def px(self, value, kind: str = None):
        """A size in px: the expression of its alias in `sizes`; for a number (or an alias `sizes` does not have) mm go
        through the zoom rule too; without a rule it is mm × pxPerMm and fixed."""
        if isinstance(value, str) and self.sizes and value in self.sizes:
            return self.sizes[value]
        mm = self.T.number(value)
        zoom = zoom_rule(self.T) if self.sizes is not None else None
        if zoom:
            return ["interpolate", ["exponential", zoom["perZoom"]], ["zoom"], *map_assets.size_stops(mm, zoom, kind)]
        self.warn("no zoom rule: fixed px")
        return round(mm * px_per_mm(self.T), 2)


# ---------------------------------------------------------------- symbols → MapLibre layers

def symbol_of(T: tokens_io.Tokens, name: str):
    """(path, symbol dict) of the symbol content class `name` draws, or None."""
    entry = ext(T.data).get("content", {}).get(name, {})
    match = ALIAS.match(entry.get("symbol", "")) if isinstance(entry.get("symbol"), str) else None
    for path, group in groups_with(T.data, "symbol"):
        if match and ".".join(path) == match.group(1):
            return path, ext(group)["symbol"]
    return None


def opacity(paint: dict, key: str, layer: dict) -> dict:
    """`paint` with the layer's opacity as `key` when it is below 1."""
    alpha = tokens_io.layer_alpha(layer)
    return {**paint, key: round(alpha, 3)} if alpha < 1 else paint


def symbol_layers(b: Build, path: tuple, symbol: dict) -> list:
    """The MapLibre layers of one symbol, bottom to top: [{"type", "layout", "paint"}]. What the web cannot draw (a hatch, a
    label in a marker, an offset) is left out with a warning that names the symbol."""
    T, where = b.T, ".".join(path)
    form = symbol.get("form")
    if form == "special":
        return [special_layer(b, path, symbol)]
    drawn = []
    pattern_index = 0
    for layer in map_assets.expand_casing(T, symbol.get("layers") if isinstance(symbol.get("layers"), list) else []):
        if not isinstance(layer, dict) or tokens_io.missing_keys(layer):
            continue
        kind = layer.get("kind", "line")
        if kind == "fill":
            drawn.append({"type": "fill", "paint": opacity({"fill-color": b.colour(layer["color"])}, "fill-opacity", layer)})
            if layer.get("outline"):
                drawn.append({"type": "line", "paint": {"line-color": b.colour(layer["outline"]),
                                                        "line-width": b.px(layer.get("outlineWidth", DEFAULT_OUTLINE_MM), "line")}})
        elif kind == "line":
            drawn.append(line_layer(b, where, layer))
        elif kind == "ticks":
            drawn.append(ticks_layer(b, layer))
        elif kind == "marker":
            drawn.append(marker_layer(b, where, layer))
        elif kind == "pattern":
            drawn += pattern_layers(b, where, path, layer, pattern_index)
            pattern_index += 1
        else:                                                                  # hatch
            b.warn(f"{where}: a {kind} layer is not drawn on the web (use a pattern for hatching)")
    return drawn


def line_layer(b: Build, where: str, layer: dict) -> dict:
    width_mm = b.T.number(layer["width"])
    parts = layer.get("widthParts")
    if parts:                                                                  # a casing: the band and the edge on each side
        width = added(b.px(parts[0], "line"), scaled(b.px(parts[1], "line"), 2))
    else:
        width = b.px(layer["width"], "line")
    layout = {"line-cap": CAPS.get(layer.get("cap", "flat"), "butt"), "line-join": JOINS.get(layer.get("join", "miter"), "miter")}
    paint = opacity({"line-color": b.colour(layer["color"]), "line-width": width}, "line-opacity", layer)
    if isinstance(layer.get("dash"), list) and layer["dash"] and width_mm > 0:
        # MapLibre counts a dash in line widths; the mm of the token over the width in mm is the same at every zoom
        paint["line-dasharray"] = [round(b.T.number(part) / width_mm, 3) for part in layer["dash"]]
    if layer.get("offset"):
        b.warn(f"{where}: a line offset is not drawn on the web")
    return {"type": "line", "layout": layout, "paint": paint}


def ticks_layer(b: Build, layer: dict) -> dict:
    """Ties across a line (railway sleepers): a line as wide as a tie is long, drawn dashed, each dash as long as a tie is thick."""
    T, tick = b.T, layer["tick"]
    length, thickness, interval = T.number(tick["length"]), T.number(tick["width"]), T.number(layer["interval"])
    paint = {"line-color": b.colour(tick["color"]), "line-width": b.px(tick["length"], "line")}
    if length > 0 and interval > thickness:
        paint["line-dasharray"] = [round(thickness / length, 3), round((interval - thickness) / length, 3)]
    return {"type": "line", "layout": {"line-cap": "butt"}, "paint": paint}


def marker_layer(b: Build, where: str, layer: dict) -> dict:
    if layer.get("shape", "circle") != "circle":
        b.warn(f"{where}: marker shape {layer['shape']} is drawn as a circle on the web")
    if layer.get("label"):
        b.warn(f"{where}: the label {layer['label']!r} in a marker is not drawn on the web")
    paint = opacity({"circle-radius": scaled(b.px(layer["size"], "point"), 0.5), "circle-color": b.colour(layer["color"])},
                    "circle-opacity", layer)
    if layer.get("outline"):
        paint["circle-stroke-color"] = b.colour(layer["outline"])
        paint["circle-stroke-width"] = b.px(layer.get("outlineWidth", DEFAULT_MARKER_OUTLINE_MM), "line")
    return {"type": "circle", "paint": paint}


def pattern_layers(b: Build, where: str, path: tuple, layer: dict, index: int) -> list:
    """A pattern: its ground as a fill, over it a `fill-pattern` of the sprite; without the image only the ground, and a warning."""
    drawn = []
    if layer.get("ground"):
        drawn.append({"type": "fill", "paint": {"fill-color": b.colour(layer["ground"])}})
    name = sprite_name(path, index)
    if name in b.sprite:
        drawn.append({"type": "fill", "paint": {"fill-pattern": name}})
    else:
        b.warn(f"pattern {name}: no sprite, ground colour only")
    return drawn


def special_layer(b: Build, path: tuple, symbol: dict) -> dict:
    """A special symbol: an icon of the sprite, at the size of the symbol through the zoom rule (relative to the image).
    Without the image (no rasteriser, or a drawing that cannot be read) a circle of its size in its colour, so a point of an ELSE
    class is never missing from the map, and a warning says so."""
    name = sprite_name(path)
    mm = symbol.get("size", 5)
    size = b.px(mm, "point")
    if name not in b.sprite:
        b.warn(f"special {name}: no sprite, drawn as a circle")
        colour = tokens_io.colour_of(b.T, symbol.get("color")) or tokens_io.colour_of(b.T, symbol.get("outline")) or "#000000"
        return {"type": "circle", "paint": {"circle-radius": scaled(size, 0.5), "circle-color": colour}}
    image = b.sprite[name]
    longer = max(image["width"], image["height"]) / image["pixelRatio"]       # the px the image has at its own ratio
    return {"type": "symbol", "layout": {"icon-image": name, "icon-size": scaled(size, 1 / longer),
                                         "icon-allow-overlap": True, "icon-ignore-placement": True}, "paint": {}}


# ---------------------------------------------------------------- labels

def font_face(token: dict):
    """(family, weight, italic) of the font a typography token asks for, weight one of the nine steps 100 … 900; None without a
    family. The style names the glyphs by it (font_stack) and build_glyphs.py looks the font file up by it."""
    family = qgis_run.first_family(token)
    if family is None:
        return None
    value = token["$value"]
    return family, qgis_run.font_weight(value.get("fontWeight", 400)), str(value.get("fontStyle", "")).lower() == "italic"


def face_name(family: str, weight: int, italic: bool) -> str:
    """The name of a font's glyphs, which is the name of their folder in glyphs/: 'DejaVu Sans Bold Italic', 'Lato Italic' (an
    italic regular), 'Lato Regular'."""
    face = qgis_run.WEIGHT_NAMES[weight]
    if italic:
        face = "Italic" if weight == 400 else f"{face} Italic"
    return f"{family} {face}"


def font_stack(token: dict):
    """['Family Weight'] for the glyphs of a typography token, 'Family Italic' for an italic regular; None without a family."""
    face = font_face(token)
    return [face_name(*face)] if face else None


def label_layers(b: Build, ds: dict) -> list:
    """The label layers of all data layers that have `labels`, in the order of the layers: one `symbol` layer each. They are
    the top of the style and live here alone (a later option can leave them out). Along a line the text follows the line
    and has no offset."""
    found = []
    for layer in ds["layers"]:
        labels = layer.get("labels")
        if not labels:
            continue
        path = labels["typography"]
        token = b.T.flat[path]
        value, extension = token["$value"], ext(token)
        key = "{" + path + "}"
        size = b.px(key if b.sizes and key in b.sizes else text_mm(b.T, path, token), "text")
        layout = {"symbol-placement": "line" if layer["geometry"] == "line" else "point",
                  "text-field": ["get", labels["field"]], "text-size": size}
        stack = font_stack(token)
        if stack:
            layout["text-font"] = stack
        if extension.get("textTransform") == "uppercase":
            layout["text-transform"] = "uppercase"
        if tokens_io.is_number(extension.get("letterSpacingEm")) and extension["letterSpacingEm"]:
            layout["text-letter-spacing"] = extension["letterSpacingEm"]
        if tokens_io.is_number(value.get("lineHeight")) and value["lineHeight"] > 0:
            layout["text-line-height"] = value["lineHeight"]
        paint = {}
        if isinstance(extension.get("color"), str) and extension["color"]:
            paint["text-color"] = b.colour(extension["color"])
        if "screen" in tokens_io.halo_media(b.T):                 # a web map is for the screen
            paint["text-halo-color"] = b.colour("{role.text.halo}")
            paint["text-halo-width"] = b.px(layer_styles.HALO_MM, None)
        found.append({"id": f"{layer['id']}.label", "type": "symbol", "source": SOURCE, "source-layer": layer["id"],
                      "layout": layout, "paint": paint, "metadata": {"kanevas:layer": layer["id"], "kanevas:class": "label"}})
    return found


def text_mm(T: tokens_io.Tokens, path: str, token: dict) -> float:
    """The print size of a typography token in mm (printSize in pt): the size of the text on paper. ValueError without pt."""
    return round(layer_styles.text_size_pt(T, path, token) * map_assets.MM_PER_PT, 4)


# ---------------------------------------------------------------- the style

def class_filter(conditions: list, current: tuple):
    """The MapLibre filter of one class: None for a layer drawn by one class, `["==", ["get", field], value]` for a mapped
    value, `["!", ["any", …]]` of all mapped values for the else class."""
    _, kind, field, value = current
    if kind == "all":
        return None
    equals = lambda found: ["==", ["get", found[2]], found[3]]                   # noqa: E731
    if kind == "equals":
        return equals(current)
    return ["!", ["any", *(equals(other) for other in conditions if other[1] == "equals")]]


def data_layers(b: Build, ds: dict) -> list:
    """The layers of every data layer: per data layer its classes' symbol layers, the pass (symbol layer) index first so the
    edges of all roads lie under all their bands as in QGIS (symbol levels), the else class last."""
    import datasources
    found = []
    for layer in ds["layers"]:
        conditions = datasources.class_conditions(layer)
        pieces = []
        for rule, current in enumerate(conditions):
            name = current[0]
            symbol = symbol_of(b.T, name)
            if symbol is None:                                                    # datasources.validate refuses it too
                raise ValueError(f"layer {layer['id']}: content class {name} names no symbol of tokens.json")
            layer_styles.fits_geometry(layer, name, symbol[1].get("form"))
            for pass_index, piece in enumerate(symbol_layers(b, *symbol)):
                if piece:
                    pieces.append((current[1] == "else", pass_index, rule, name, current, piece))
        for _, pass_index, rule, name, current, piece in sorted(pieces, key=lambda item: item[:3]):
            entry = {"id": f"{layer['id']}.{rule}.{name}.{pass_index}", "type": piece["type"], "source": SOURCE,
                     "source-layer": layer["id"]}
            filter_ = class_filter(conditions, current)
            if filter_ is not None:
                entry["filter"] = filter_
            for key in ("layout", "paint"):
                if piece.get(key):
                    entry[key] = piece[key]
            entry["metadata"] = {"kanevas:layer": layer["id"], "kanevas:class": name}
            found.append(entry)
    return found


def maplibre_style(T: tokens_io.Tokens, ds: dict, colors: dict, sizes, sprite: dict = None, labels: bool = True) -> dict:
    """The MapLibre style of a project (see the module text). `sprite` is the content of sprite.json (name → {width, height,
    x, y, pixelRatio}) when a sprite is built, else None. `labels` False leaves out the label layers and the glyphs URL: a style
    without text layers needs no glyphs. The source carries the attributions of the data layers. ValueError for a class that
    cannot be drawn on its layer's geometry."""
    b = Build(T, colors, sizes, sprite)
    layers = []
    ground = ext(T.data).get("print", {}).get("ground") if isinstance(ext(T.data).get("print"), dict) else None
    if isinstance(ground, str) and ground:
        layers.append({"id": "ground", "type": "background", "paint": {"background-color": b.colour(ground)}})
    layers += data_layers(b, ds)
    if labels:
        layers += label_layers(b, ds)
    source = {"type": "vector", "url": f"pmtiles://tiles/{ds['project']['name']}.pmtiles"}
    credits = list(dict.fromkeys(layer["attribution"].strip() for layer in ds["layers"] if isinstance(layer.get("attribution"), str) and layer["attribution"].strip()))
    if credits:
        source["attribution"] = " | ".join(html.escape(credit, quote=False) for credit in credits)
    style = {"version": SPEC_VERSION, "name": ds["project"]["name"], "sources": {SOURCE: source}}
    if labels:
        style["glyphs"] = GLYPHS
    if sprite:
        style["sprite"] = "sprite"
    style["layers"] = layers
    return style


def glyph_builder():
    """(name, path) of the tool that makes glyph PBFs: `build_pbf_glyphs`, else `npx` (which runs fontnik, FONTNIK); None without one.
    The one place that decides it, for build_assets (labels on or off) and the web-map template's build_glyphs.py."""
    for name in ("build_pbf_glyphs", "npx"):
        found = qgis_run.tool(name)
        if found:
            return name, found
    return None


def zoom_range(text: str):
    """(minzoom, maxzoom) of a screen product's scale like "zoom 12 to 16" (0 to MAX_ZOOM, the first not above the second), else None."""
    match = ZOOM_RANGE.fullmatch(text.strip()) if isinstance(text, str) else None
    low, high = (int(number) for number in match.groups()) if match else (1, 0)
    return (low, high) if low <= high <= MAX_ZOOM else None


def validate_style(path: str):
    """The errors of a style file, found by the MapLibre style spec's validator (`npx`, which fetches the package, pinned in
    VALIDATOR, on its first run and keeps it in npm's cache): [] when it is valid, else one line each,
    `<path>:<line>: <message>`. NPX_MISSING when there is no npx, NPX_FAILED when npx is there but could not run the validator
    (offline without the package): the check is skipped, never a failure, and the two say so in their own words."""
    npx = qgis_run.tool("npx")
    if npx is None:
        return NPX_MISSING
    try:
        result = subprocess.run([npx, "--yes", *VALIDATOR, path], capture_output=True, timeout=180)
    except (OSError, subprocess.SubprocessError):
        return NPX_FAILED
    lines = [line for line in result.stdout.decode("utf-8", "replace").splitlines() if line.strip()]
    if result.returncode == 0:
        return []
    return lines or NPX_FAILED
