"""The web side of a map: a MapLibre base style (style spec 8) and a sprite, both made from tokens.json and data-sources.yaml.

Needs: Python 3, numpy, PyYAML. The style needs no QGIS. The sprite is rastered by QGIS's QtSvg when this Python has PyQGIS,
else by the optional command `rsvg-convert` (qgis_run.tool); with neither there is no sprite (build_sprite returns None).
`validate_style` runs the optional `npx` (the MapLibre style spec's own validator).

    import web_style
    style = web_style.maplibre_style(T, ds, colors, sizes)       # a dict, ready for json.dumps; warnings go to T.warnings
    web_style.build_sprite(T, "design/build")                    # → ["…/sprite.png", "…/sprite.json", "…/sprite@2x.png", "…/sprite@2x.json"]
    web_style.validate_style("design/build/maplibre-style.json") # → [] (valid), error lines, or None when npx is missing

`colors` and `sizes` are maplibre-colors.json and maplibre-sizes.json (map_assets.maplibre_colors, maplibre_sizes; `sizes` is
None without a screen zoom rule). The style has one source, `kanevas`, a PMTiles archive tiles/<project.name>.pmtiles whose
source layers are named like the data layers (their `id`), one MapLibre layer for each symbol layer of each class of each
data layer, in the order of data-sources.yaml (one source of the order for QGIS and the web); labels come last, on top.
The filters come from datasources.class_conditions, the same rules the QML styles are made from, the ELSE class last
(`["!", ["any", …]]`): a value without a class is drawn as the else class, never lost.

Sizes: a width is the zoom rule's expression of its size alias (`sizes`); a number of mm gets the same rule (size_stops);
without a zoom rule a width is mm × pxPerMm, fixed (warning `no zoom rule: fixed px`). A road's edge is its own line below
the band, as wide as band + 2 × edge: the stops of both are added, because MapLibre allows `zoom` only at the top of an
expression. A pattern is a `fill-pattern` of the sprite (its ground a fill of its own below); a `special` symbol an icon.
Labels use the print size of the typography token (printSize, pt → mm) through the same zoom rule.

For a Ruby reader: a dict is a Hash, a list an Array, `for x in xs:` is `xs.each do |x|`, an f-string f"{x}" is "#{x}",
`x or y` is `x || y`, `def f(x: str) -> int:` only annotates types (nothing is enforced), `yield` makes a lazy Enumerator,
`{**a, "k": v}` is `a.merge("k" => v)`, and `with … as x:` is a method that yields.
"""
import importlib.util
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import layer_styles  # noqa: E402
import map_assets  # noqa: E402
import qgis_run  # noqa: E402
import tokens_io  # noqa: E402
from tokens_io import ALIAS, ext, groups_with  # noqa: E402

SPEC_VERSION = 8
SOURCE = "kanevas"
GLYPHS = "glyphs/{fontstack}/{range}.pbf"
CSS_PX_PER_MM = 96 / 25.4                    # a CSS pixel is 1/96 inch: the size of a mm without a zoom rule
DEFAULT_OUTLINE_MM = 0.15                    # QGIS's default outline of a fill and of a marker (map_assets.qgis_layer)
DEFAULT_MARKER_OUTLINE_MM = 0.2
CAPS = {"flat": "butt", "square": "square", "round": "round"}      # QGIS cap style → MapLibre line-cap
JOINS = {"miter": "miter", "bevel": "bevel", "round": "round"}
SPRITE_GAP = 1                               # px between two images of the sprite at pixel ratio 1
VALIDATOR = ("-p", "@maplibre/maplibre-gl-style-spec", "gl-style-validate")


# ---------------------------------------------------------------- sizes as zoom expressions

def zoom_rule(T: tokens_io.Tokens):
    """screen.zoom of the tokens (check_screen has passed it), or None."""
    screen = ext(T.data).get("screen")
    zoom = screen.get("zoom") if isinstance(screen, dict) else None
    return zoom if isinstance(zoom, dict) else None


def px_per_mm(T: tokens_io.Tokens) -> float:
    """The px of one mm at the reference zoom: screen.zoom.pxPerMm, or CSS_PX_PER_MM without a zoom rule."""
    zoom = zoom_rule(T)
    return zoom["pxPerMm"] if zoom else CSS_PX_PER_MM


def warn(T: tokens_io.Tokens, text: str) -> None:
    """A warning, once."""
    if text not in T.warnings:
        T.warnings.append(text)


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


def sprite_name(path: tuple, index: int = 0) -> str:
    """The name of a symbol's image in the sprite: its path without the leading `symbol`, joined by -; a second pattern
    layer of one symbol gets -2, -3 …"""
    parts = path[1:] if path[0] == "symbol" and len(path) > 1 else path
    return "-".join(parts) + (f"-{index + 1}" if index else "")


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
    Without the image it is not drawn, and a warning says so."""
    name = sprite_name(path)
    if name not in b.sprite:
        b.warn(f"special {name}: no sprite, not drawn")
        return {}
    image = b.sprite[name]
    mm = symbol.get("size", 5)
    size = b.px(mm, "point")
    longer = max(image["width"], image["height"]) / image["pixelRatio"]       # the px the image has at its own ratio
    return {"type": "symbol", "layout": {"icon-image": name, "icon-size": scaled(size, 1 / longer),
                                         "icon-allow-overlap": True, "icon-ignore-placement": True}, "paint": {}}


# ---------------------------------------------------------------- labels

def font_stack(token: dict):
    """['Family Weight'] for the glyphs of a typography token, 'Family Italic' for an italic regular; None without a family."""
    family = qgis_run.first_family(token)
    if family is None:
        return None
    value = token["$value"]
    weight = qgis_run.font_weight(value.get("fontWeight", 400))
    face = qgis_run.WEIGHT_NAMES[weight]
    if str(value.get("fontStyle", "")).lower() == "italic":
        face = "Italic" if weight == 400 else f"{face} Italic"
    return [f"{family} {face}"]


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
        if "role.text.halo" in b.T.flat:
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


def maplibre_style(T: tokens_io.Tokens, ds: dict, colors: dict, sizes, sprite: dict = None) -> dict:
    """The MapLibre style of a project (see the module text). `sprite` is the content of sprite.json (name → {width, height,
    x, y, pixelRatio}) when a sprite is built, else None. ValueError for a class that cannot be drawn on its layer's geometry."""
    b = Build(T, colors, sizes, sprite)
    layers = []
    ground = ext(T.data).get("print", {}).get("ground") if isinstance(ext(T.data).get("print"), dict) else None
    if isinstance(ground, str) and ground:
        layers.append({"id": "ground", "type": "background", "paint": {"background-color": b.colour(ground)}})
    layers += data_layers(b, ds)
    layers += label_layers(b, ds)
    style = {"version": SPEC_VERSION, "name": ds["project"]["name"],
             "sources": {SOURCE: {"type": "vector", "url": f"pmtiles://tiles/{ds['project']['name']}.pmtiles"}},
             "glyphs": GLYPHS}
    if sprite:
        style["sprite"] = "sprite"
    style["layers"] = layers
    return style


def validate_style(path: str):
    """The errors of a style file, found by the MapLibre style spec's validator (`npx`, which fetches the package on its first
    run and keeps it in npm's cache): [] when it is valid, else one line each, `<path>:<line>: <message>`. None when npx is
    missing or cannot run the validator (offline without the package): the check is skipped, never a failure."""
    npx = qgis_run.tool("npx")
    if npx is None:
        return None
    try:
        result = subprocess.run([npx, "--yes", *VALIDATOR, path], capture_output=True, timeout=180)
    except (OSError, subprocess.SubprocessError):
        return None
    lines = [line for line in result.stdout.decode("utf-8", "replace").splitlines() if line.strip()]
    if result.returncode == 0:
        return []
    return lines or None


# ---------------------------------------------------------------- the sprite

class Image:
    """One image of the sprite at pixel ratio 1: its name, its size in px and the SVG nodes (inside `box`) that draw it."""

    def __init__(self, name: str, width: int, height: int, drawing: str):
        self.name, self.width, self.height, self.drawing = name, width, height, drawing


def placed(node, prefix: str, x: float, y: float, width: float, height: float) -> str:
    """The drawing `node` (map_assets.read_drawing) scaled to fit width × height px and put at x, y: the markup of a group.
    What the <svg> root itself carries (a fill for all) stays on an inner group; ids get `prefix`, so images do not collide."""
    name, attributes, children = node
    min_x, min_y, box_w, box_h = map_assets.view_box(attributes)
    scale = min(width / box_w, height / box_h)
    shift_x, shift_y = x + (width - box_w * scale) / 2 - min_x * scale, y + (height - box_h * scale) / 2 - min_y * scale
    rest = {key: value for key, value in attributes.items() if key not in ("viewBox", "width", "height", "transform", "xmlns")}
    inner = map_assets.node_markup(("g", rest, children), map_assets.node_ids(node), prefix)
    return f'<g transform="translate({shift_x:.4f} {shift_y:.4f}) scale({scale:.6f})">{inner}</g>'


def read_node(T, where: str, relative, colours: dict):
    """The drawing of a tile or special file with the colours put in, or None (a warning names what is left out)."""
    node = map_assets.read_drawing(os.path.join(T.base_dir, relative), colours) if isinstance(relative, str) and relative else None
    if node is None:
        warn(T, f"{where}: drawing {relative} not readable — not in the sprite")
    return node


def sprite_images(T: tokens_io.Tokens) -> list:
    """The Images of the sprite, in the order of the symbols of tokens.json: every pattern (one cell: `spacing` mm square, its
    mark in the middle, the ground left out, the ground is a fill of the style) and every special symbol, in px of the
    screen zoom rule (pxPerMm). A cell is a whole number of px, so the repeat is exact; its mm are scaled to it."""
    ppm = px_per_mm(T)
    images = []
    for path, group in groups_with(T.data, "symbol"):
        symbol = ext(group)["symbol"]
        where = ".".join(path)
        if not isinstance(symbol, dict):
            continue
        if symbol.get("form") == "special":
            colour, outline = (tokens_io.colour_of(T, symbol.get(key)) for key in ("color", "outline"))
            relative = tokens_io.special_file(symbol, path[-1], T.base_dir)
            node = read_node(T, where, relative, {"fill": colour or "#000000", "outline": outline or colour or "#000000"}) if relative else None
            if node is None:
                continue
            box_w, box_h = map_assets.view_box(node[1])[2:]
            longer = max(1, round(T.number(symbol["size"] if "size" in symbol else 5) * ppm))
            width, height = (longer, max(1, round(longer * box_h / box_w))) if box_w >= box_h else (max(1, round(longer * box_w / box_h)), longer)
            images.append(Image(sprite_name(path), width, height, placed(node, f"i{len(images)}", 0, 0, width, height)))
            continue
        index = 0
        for layer in map_assets.expand_casing(T, symbol.get("layers") if isinstance(symbol.get("layers"), list) else []):
            if not isinstance(layer, dict) or layer.get("kind") != "pattern" or tokens_io.missing_keys(layer):
                continue
            name = sprite_name(path, index)
            index += 1
            colour = tokens_io.colour_of(T, layer["color"])
            node = read_node(T, where, layer.get("tile"), {"fill": colour, "outline": colour})
            if node is None:
                continue
            if tokens_io.is_number(layer.get("angle")) and layer["angle"] % 360:
                warn(T, f"pattern {name}: angle {layer['angle']} is not drawn on the web (a sprite cell repeats square)")
            spacing, mark = T.number(layer["spacing"]), T.number(layer["size"])
            cell = max(1, round(spacing * ppm))
            mark_w = mark * cell / spacing                                           # the mark's width in px, as the cell is scaled
            box_w, box_h = map_assets.view_box(node[1])[2:]
            mark_h = mark_w * box_h / box_w
            images.append(Image(name, cell, cell, placed(node, f"i{len(images)}", (cell - mark_w) / 2, (cell - mark_h) / 2, mark_w, mark_h)))
    return images


def sprite_layout(images: list, ratio: int) -> tuple:
    """(index, atlas width, atlas height): {name: {width, height, x, y, pixelRatio}} for sprite.json at `ratio`, one image under
    the other, the sizes in px at that ratio."""
    index, y = {}, 0
    for image in images:
        index[image.name] = {"height": image.height * ratio, "pixelRatio": ratio, "width": image.width * ratio,
                             "x": 0, "y": y * ratio}
        y += image.height + SPRITE_GAP
    return index, max(image.width for image in images) * ratio, max(0, y - SPRITE_GAP) * ratio


def atlas_svg(images: list, ratio: int) -> str:
    """One SVG for the whole sprite at `ratio`: each image in its own clipped group, the drawing in px of ratio 1 and the
    whole scaled by width and height (the viewBox is ratio 1)."""
    width = max(image.width for image in images)
    height = sum(image.height for image in images) + SPRITE_GAP * (len(images) - 1)
    clips, groups, y = [], [], 0
    for number, image in enumerate(images):
        clips.append(f'<clipPath id="clip{number}"><rect x="0" y="{y}" width="{image.width}" height="{image.height}"/></clipPath>')
        groups.append(f'<g clip-path="url(#clip{number})"><g transform="translate(0 {y})">{image.drawing}</g></g>')
        y += image.height + SPRITE_GAP
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width * ratio}" height="{height * ratio}" '
            f'viewBox="0 0 {width} {height}"><defs>{"".join(clips)}</defs>{"".join(groups)}</svg>')   # a clipPath outside defs is drawn by QtSvg


def rasteriser():
    """'qtsvg' when this Python has PyQGIS (QGIS's QtSvg), else 'rsvg' when rsvg-convert is found, else None."""
    if qgis_run.qgis_available() and importlib.util.find_spec("qgis") is not None:
        return "qtsvg"
    return "rsvg" if qgis_run.tool("rsvg-convert") else None


def render_png(svg: str, width: int, height: int, how: str) -> bytes:
    """The PNG (transparent ground, no timestamp or text chunk: the same bytes every run) of an SVG at width × height px."""
    if how == "rsvg":
        result = subprocess.run([qgis_run.tool("rsvg-convert"), "-f", "png", "-w", str(width), "-h", str(height)],
                                input=svg.encode("utf-8"), capture_output=True)
        if result.returncode != 0:
            raise ValueError(f"rsvg-convert failed: {result.stderr.decode('utf-8', 'replace').strip()}")
        return result.stdout
    qgis_run.start()
    from qgis.PyQt.QtCore import QBuffer, QByteArray, QIODevice
    from qgis.PyQt.QtCore import Qt
    from qgis.PyQt.QtGui import QImage, QPainter
    from qgis.PyQt.QtSvg import QSvgRenderer
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    if not renderer.isValid():
        raise ValueError("QtSvg cannot read the sprite drawing")
    image = QImage(width, height, QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    renderer.render(painter)
    painter.end()
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(buffer, "PNG")
    return bytes(buffer.data())


def sprite_files(T: tokens_io.Tokens):
    """{file name: bytes or text} of the sprite at pixel ratio 1 and 2, in the order sprite.png, sprite.json, sprite@2x.png,
    sprite@2x.json; {} when tokens.json has no pattern and no special symbol; None without a rasteriser (rasteriser()).
    A drawing that cannot be read is left out with a warning in T.warnings. ValueError when the rasteriser fails."""
    how = rasteriser()
    if how is None:
        return None
    images = sprite_images(T)
    if not images:
        return {}
    files = {}
    for ratio, suffix in ((1, ""), (2, "@2x")):
        index, width, height = sprite_layout(images, ratio)
        files[f"sprite{suffix}.png"] = render_png(atlas_svg(images, ratio), width, height, how)
        files[f"sprite{suffix}.json"] = json.dumps(index, indent=2, ensure_ascii=False) + "\n"
    return files


def build_sprite(T: tokens_io.Tokens, out: str):
    """Write the sprite into `out` (made when needed) and return the paths; [] when there is nothing to draw; None without
    a rasteriser (QGIS's QtSvg or rsvg-convert)."""
    files = sprite_files(T)
    if files is None:
        return None
    written = []
    for name, content in files.items():
        os.makedirs(out, exist_ok=True)
        path = os.path.join(out, name)
        with open(path, "wb" if isinstance(content, bytes) else "w", **({} if isinstance(content, bytes) else {"encoding": "utf-8", "newline": "\n"})) as f:
            f.write(content)
        written.append(path)
    return written
