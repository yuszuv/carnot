# shared with imhof/kanevas — maintained in kanevas; tests/test_shared_copies.py keeps the copies equal
"""Writing what a map tool takes from a token file: the QGIS style library, a GIMP palette, MapLibre colours, Typst tokens.
Also the allowlist that cleans an SVG (a pattern tile, a special symbol) before it is embedded in a library or a page,
the MapLibre sizes from the screen zoom rule, and the token project variables.

Needs: Python 3, numpy (through colorspace.py and tokens_io.py next to it).

    import tokens_io, map_assets
    T = tokens_io.load("tokens.json")
    xml = map_assets.qgis_xml(T, symbols, "ds")      # symbols: list(tokens_io.groups_with(T.data, "symbol"))

Every function takes the Tokens and returns text (or a dict); none of them writes a file. Three checks live here because
what is written depends on them: check_palette (the hex of every tone), check_screen (the zoom rule that maplibre_sizes
reads) and check_symbol_shape (a symbol the library and the styles can draw: its form, its layers, their kinds and keys).
A layer QGIS cannot take is left out of what is written; check_symbol_shape reports it (imhof's build_tokens.py --check and
kanevas's build_assets.py both run it). This module is shared by imhof and kanevas; kanevas is where it is maintained.

The library holds line, area and point symbols, a `pattern` layer as a point-pattern fill over its ground, and a `special`
symbol as an SVG marker. The SVGs are embedded as `base64:` in the symbol, cleaned by `clean_svg` first.

For a Ruby reader: a dict is a Hash, a list an Array, `for x in xs:` is `xs.each do |x|`, an
f-string f"{x}" is "#{x}", a generator (`yield`) is a lazy Enumerator, and `def f(x: str) -> int:` only annotates
types (nothing is enforced).
"""
import base64
import html
import math
import os
import re
import xml.etree.ElementTree as ET
from xml.sax.saxutils import quoteattr

from colorspace import delta_e_ok, hex_to_oklch, hex_to_rgb, luma, normalise_hex, oklch_to_oklab, rgb_to_hex
from tokens_io import (ALIAS, LAYER_KEYS, Tokens, colour_hex, colour_of, ext, groups_with, is_number, layer_alpha, missing_keys,
                       special_file, variable_name)

STATUS = ("measured", "derived", "assumed", "adopted")
FORMS = ("line", "area", "point", "special", "label")
ZOOM_MIN_KEYS = ("line", "point", "text")


# ---------------------------------------------------------------- QGIS

def rgba(hex_colour: str, alpha: float = 1.0) -> str:
    """'#3c3955' → '60,57,85,255' (QGIS colour string)."""
    digits = normalise_hex(hex_colour)[1:]
    red = int(digits[0:2], 16)
    green = int(digits[2:4], 16)
    blue = int(digits[4:6], 16)
    return f"{red},{green},{blue},{int(round(alpha * 255))}"


def opt(name: str, value) -> str:
    return f'      <Option name="{name}" type="QString" value={quoteattr(str(value))}/>'


def expand_casing(T: Tokens, layers: list) -> list:
    """Turn every `casing` layer into a concrete line: width = the line above + 2 × the casing width.

    A casing is the edge of a street: it belongs to the line it lies under, so its width is stated
    per side (usually a hairline step) instead of as a total that has to be kept in sync by hand."""
    concrete = []
    for index, layer in enumerate(layers):
        if not isinstance(layer, dict):
            continue   # check_symbols reports it
        if layer.get("kind") != "casing":
            concrete.append(layer)
            continue
        above = layers[index + 1] if index + 1 < len(layers) else None
        if not isinstance(above, dict) or above.get("kind", "line") != "line":
            T.errors.append("a casing layer must lie directly under a line layer")
            continue
        if "width" not in above or "width" not in layer:
            continue   # check_symbols reports the missing width
        line = dict(layer)
        line["kind"] = "line"
        line["width"] = round(T.number(above["width"]) + 2 * T.number(layer["width"]), 3)
        line["widthParts"] = (above["width"], layer["width"])   # where the sum came from: a style can bind both to variables
        for key in ("cap", "join", "dash"):
            if key in above and key not in line:
                line[key] = above[key]
        concrete.append(line)
    return concrete


def comment_safe(text: str) -> str:
    """`text` fit for an XML comment, which may not hold `--`: each hyphen that is followed by one gets a space after it
    (a tokens file named a--b.json is written a- -b.json)."""
    return re.sub(r"-(?=-)", "- ", text)


def symbol_name(prefix: str, path: tuple, group: dict) -> str:
    """The name of a symbol in the library: the prefix, a dot, the group's description (the last path part without one)."""
    return prefix + " · " + (group.get("$description") or path[-1])


def qgis_layer(T: Tokens, layer: dict):
    """One symbol layer → (QGIS layer class, list of <Option> lines), or None.

    None for a layer QGIS cannot take: an unknown kind, a colour that is no alias, a ticks layer without a tick colour
    (check_symbols has reported what is wrong). A `pattern` is more than one layer: see pattern_layers."""
    kind = layer.get("kind", "line")
    colour = colour_of(T, layer.get("color"))
    n = T.number   # widths and sizes may be numbers or aliases to size steps
    alpha = layer_alpha(layer)
    if kind == "pattern":
        return None
    if kind == "ticks":
        if not isinstance(layer.get("tick"), dict) or colour_of(T, layer["tick"].get("color")) is None:
            return None
    elif colour is None:
        return None
    if kind == "line":
        options = [opt("line_color", rgba(colour, alpha)), opt("line_width", n(layer["width"])),
                   opt("line_width_unit", "MM"), opt("capstyle", layer.get("cap", "flat")),
                   opt("joinstyle", layer.get("join", "miter"))]
        if isinstance(layer.get("dash"), list) and layer["dash"]:
            dash = ";".join(str(n(v)) for v in layer["dash"])
            options += [opt("use_custom_dash", 1), opt("customdash", dash), opt("customdash_unit", "MM")]
        if layer.get("offset"):
            options += [opt("offset", n(layer["offset"])), opt("offset_unit", "MM")]
        return "SimpleLine", options
    if kind == "fill":
        options = [opt("color", rgba(colour, alpha)), opt("style", "solid")]
        outline = colour_of(T, layer.get("outline"))
        if outline is not None:
            options += [opt("outline_color", rgba(outline)), opt("outline_width", n(layer.get("outlineWidth", 0.15))),
                        opt("outline_width_unit", "MM"), opt("outline_style", "solid"), opt("joinstyle", "miter")]
        else:
            options += [opt("outline_style", "no")]
        return "SimpleFill", options
    if kind == "hatch":
        options = [opt("color", rgba(colour, alpha)), opt("lineangle", layer.get("angle", 45)),
                   opt("distance", n(layer.get("spacing", 1.5))), opt("distance_unit", "MM"),
                   opt("line_width", n(layer.get("width", 0.15))), opt("line_width_unit", "MM")]
        return "LinePatternFill", options
    if kind == "marker":
        options = [opt("name", layer.get("shape", "circle")), opt("color", rgba(colour, alpha)),
                   opt("size", n(layer["size"])), opt("size_unit", "MM")]
        outline = colour_of(T, layer.get("outline"))
        if outline is not None:
            options += [opt("outline_color", rgba(outline)), opt("outline_width", n(layer.get("outlineWidth", 0.2))),
                        opt("outline_width_unit", "MM"), opt("outline_style", "solid")]
        else:
            options += [opt("outline_style", "no")]
        return "SimpleMarker", options
    if kind == "ticks":   # cross ties along the line (railway sleepers)
        options = [opt("interval", n(layer["interval"])), opt("interval_unit", "MM"),
                   opt("placements", "Interval"), opt("rotate", 1)]
        return "MarkerLine", options
    return None


def font_marker(T: Tokens, layer: dict) -> tuple:
    """The content of a marker (a digit, "i", "P") as a QGIS FontMarker layer on top of it."""
    size = T.number(layer["labelSize"]) if layer.get("labelSize") else round(0.7 * T.number(layer["size"]), 3)
    colour = colour_of(T, layer.get("labelColor")) or "#ffffff"
    return "FontMarker", [opt("chr", layer["label"]), opt("font", layer.get("labelFont", "Sans Serif")),
                          opt("font_style", "Bold"), opt("size", size), opt("size_unit", "MM"),
                          opt("color", rgba(colour)), opt("outline_width", 0)]


def number_text(value) -> str:
    """3.0 → '3', 1.2 → '1.2' (six digits at most): a number as QGIS options carry it."""
    return f"{value:g}"


def pattern_marker(T: Tokens, layer: dict, base_dir: str):
    """The SvgMarker (class, option lines) a `pattern` layer repeats, or None when its tile cannot be read.

    The cleaned tile is embedded as `base64:`; param(fill) and param(outline) in it take the layer's `color`."""
    tile = layer.get("tile")
    svg = clean_svg(os.path.join(base_dir, tile)) if isinstance(tile, str) and tile else None
    colour = colour_of(T, layer.get("color"))
    if svg is None or colour is None:
        return None
    return svg_marker(svg, T.number(layer["size"]), colour, colour)


def pattern_layers(T: Tokens, layer: dict, base_dir: str, where: str = "") -> list:
    """A `pattern` layer → [(QGIS layer class, <Option> lines)], bottom to top: its `ground` as a SimpleFill (when set),
    then a PointPatternFill whose sub-symbol is pattern_marker (qgis_xml writes it, see marker_symbol).

    `spacing` is the distance between marks in both directions (QGIS: distance X and Y, centre to centre), `angle` turns
    the grid. A tile that cannot be read leaves only the ground and puts a warning, led by `where`, into T.warnings."""
    layers = []
    ground = colour_of(T, layer.get("ground"))
    if ground is not None:
        layers.append(("SimpleFill", [opt("color", rgba(ground)), opt("style", "solid"), opt("outline_style", "no")]))
    if pattern_marker(T, layer, base_dir) is None:
        lead = f"{where}: " if where else ""
        T.warnings.append(f"{lead}pattern tile {layer.get('tile')} not readable — marks left out of qgis-symbols.xml")
        return layers
    spacing = number_text(T.number(layer["spacing"]))
    angle = number_text(layer["angle"]) if is_number(layer.get("angle")) else "0"
    layers.append(("PointPatternFill", [opt("distance_x", spacing), opt("distance_y", spacing),
                                        opt("distance_x_unit", "MM"), opt("distance_y_unit", "MM"), opt("angle", angle)]))
    return layers


def svg_marker(svg: str, size: float, colour: str, outline: str = None, ratio: float = None) -> tuple:
    """(QGIS layer class, <Option> lines) of an SvgMarker for the cleaned `svg`: `size` mm wide, its fill `colour` and its
    outline `outline` (hex; both left to the drawing's own when None), and a fixed height-to-width `ratio` when given."""
    options = [opt("name", "base64:" + base64.b64encode(svg.encode("utf-8")).decode("ascii")),
               opt("size", number_text(size)), opt("size_unit", "MM")]
    if ratio is not None:
        options.append(opt("fixedAspectRatio", number_text(ratio)))
    if colour is not None:
        options.append(opt("color", rgba(colour)))
    if outline is not None:
        options.append(opt("outline_color", rgba(outline)))
    return "SvgMarker", options


def marker_symbol(name: str, layer_class: str, options: list) -> list:
    """The lines of the <symbol type="marker"> a layer carries below its options (a tick, the mark of a pattern)."""
    return [f'    <symbol name="{name}" type="marker" alpha="1" clip_to_extent="1" force_rhr="0">',
            f'     <layer class="{layer_class}" enabled="1" locked="0" pass="0">', '      <Option type="Map">',
            *options, '      </Option>', '     </layer>', '    </symbol>']


def qgis_layers(T: Tokens, layers: list, where: str = ""):
    """(token layer, QGIS layer) pairs, bottom to top; a marker with a label gets a FontMarker above it, a pattern its ground.

    A layer of an unknown kind or without its required keys is skipped: check_symbols has reported it. `where`
    ("symbol.heath") leads a warning about a pattern tile that cannot be read."""
    base_dir = T.base_dir
    for layer in layers:
        if not isinstance(layer, dict) or missing_keys(layer):
            continue
        if layer.get("kind") == "pattern":
            for qgis in pattern_layers(T, layer, base_dir, where):
                yield layer, qgis
            continue
        qgis = qgis_layer(T, layer)
        if qgis is None:
            continue
        yield layer, qgis
        if layer.get("kind") == "marker" and layer.get("label"):
            yield layer, font_marker(T, layer)


def layer_lines(index: int, layer_class: str, options: list, sub: list = None) -> list:
    """One <layer> of a symbol: its options, then the sub-symbol (the lines of marker_symbol) when it has one."""
    return [f'   <layer class="{layer_class}" enabled="1" locked="0" pass="{index}">', '    <Option type="Map">',
            *options, '    </Option>', *(sub or []), '   </layer>']


def symbol_lines(name: str, qgis_type: str, tags: str, layer_blocks: list) -> list:
    return [f'  <symbol name={quoteattr(name)} type="{qgis_type}" alpha="1" clip_to_extent="1" force_rhr="0" tags={quoteattr(tags)}>',
            *layer_blocks, '  </symbol>']


def special_symbol(T: Tokens, symbol_id: str, symbol: dict, base_dir: str, name: str = None, tags: str = ""):
    """A `special` symbol as a <symbol type="marker"> with one SvgMarker, or None without a drawing that can be read.

    The drawing is the cleaned SVG. `size` (default 5 mm) is its longer side; QGIS reads the size as the width, so the
    ratio height ÷ width is fixed from the viewBox (the aspect rule of the specimens) and a tall drawing gets the
    shorter width. `color` and `outline` are the ink of param(fill) and param(outline). `name` (default the id) and
    `tags` are those of the library entry."""
    path = special_file(symbol, symbol_id, base_dir)
    node = read_drawing(os.path.join(base_dir, path), QGIS_PARAMS) if path else None
    if node is None:
        return None
    width, height = view_box(node[1])[2:]
    size = T.number(symbol["size"]) if "size" in symbol else 5
    shown = size if width >= height else size * width / height   # the width on the page
    layer_class, options = svg_marker(drawing_svg(node), shown, colour_of(T, symbol.get("color")),
                                      colour_of(T, symbol.get("outline")), height / width)
    return "\n".join(symbol_lines(name or symbol_id, "marker", tags, layer_lines(0, layer_class, options)))


def qgis_xml(T: Tokens, symbols: list, prefix: str, head: str = None) -> str:
    """QGIS style library XML for all line, area, point and special symbols; `head` (when given) is written as a comment
    inside <qgis_style>.

    A `--` in `head` (a tokens file named a--b.json) is written as `- -`: XML does not allow it inside a comment (comment_safe).

    A `pattern` layer is a PointPatternFill over its `ground` (a SimpleFill), a `special` symbol an SvgMarker: both
    embed their SVG, read from beside tokens.json (T.base_dir). A drawing that cannot be read is left out with a warning."""
    qgis_type = {"line": "line", "area": "fill", "point": "marker"}
    head = comment_safe(head) if head else head
    out = ['<!DOCTYPE qgis_style>', '<qgis_style version="2">', *([f' <!-- {head} -->'] if head else []), ' <symbols>']
    for path, group in symbols:
        symbol = ext(group)["symbol"]
        if not isinstance(symbol, dict) or symbol.get("form") not in (*qgis_type, "special"):
            continue
        name = symbol_name(prefix, path, group)
        legend_group = symbol.get("group")   # a malformed group is reported by check_symbols; leave it out of the tags
        tags = ",".join(x for x in (prefix, legend_group if isinstance(legend_group, str) else "") if x)
        if symbol["form"] == "special":
            written = special_symbol(T, path[-1], symbol, T.base_dir, name, tags)
            if written:
                out.append(written)
            elif special_file(symbol, path[-1], T.base_dir):
                T.warnings.append(f"{'.'.join(path)}: special drawing {special_file(symbol, path[-1], T.base_dir)} not readable — "
                                  "not in qgis-symbols.xml")
            continue
        layers = symbol.get("layers") if isinstance(symbol.get("layers"), list) else []
        drawn = list(qgis_layers(T, expand_casing(T, layers), ".".join(path)))
        if not drawn:
            continue   # nothing QGIS can take (only malformed layers): no empty symbol
        blocks = []
        for index, (layer, (layer_class, options)) in enumerate(drawn):
            sub = None
            if layer_class == "MarkerLine":
                tick = layer["tick"]
                tick_colour = T.resolve(tick["color"])[1]
                sub = marker_symbol(f"@0@{index}", "SimpleMarker",
                                    [opt("name", "line"), opt("angle", 90), opt("size", T.number(tick["length"])),
                                     opt("size_unit", "MM"), opt("outline_color", rgba(tick_colour)),
                                     opt("outline_width", T.number(tick["width"])), opt("outline_width_unit", "MM")])
            elif layer_class == "PointPatternFill":
                mark_class, mark_options = pattern_marker(T, layer, T.base_dir)
                sub = marker_symbol(f"@0@{index}", mark_class, mark_options)
            blocks += layer_lines(index, layer_class, options, sub)
        out += symbol_lines(name, qgis_type[symbol["form"]], tags, blocks)
    out += [' </symbols>', '</qgis_style>', '']
    return "\n".join(out)


# ---------------------------------------------------------------- SVG: the allowlist

SVG_PARAM = re.compile(r"param\((fill|outline)\)(?:\s+#[0-9a-fA-F]{3,8})?")   # QGIS: param(fill) or param(fill) #default
URL_REFERENCE = re.compile(r"""url\(\s*(["']?)#([^)"'\s]+)\1\s*\)""", re.IGNORECASE)
SAFE_CALL = re.compile(r"""url\(\s*["']?#[^"')\s]+["']?\s*\)|(?:rgb|rgba|hsl|hsla)\([\d\s.,%/-]*\)""", re.IGNORECASE)
TRANSFORM = re.compile(r"(?:\s*(?:translate|rotate|scale|skewX|skewY|matrix)\([\d\s.,eE+-]*\)[\s,]*)+")
LENGTH = re.compile(r"\s*(\d+(?:\.\d*)?(?:[eE][+-]?\d+)?|\.\d+)\s*(?:px|mm|cm|in|pt|pc)?\s*")   # an SVG width, unit dropped
SVG_NS = "{http://www.w3.org/2000/svg}"
XLINK_HREF = "{http://www.w3.org/1999/xlink}href"
# The user's tile files are embedded in the page, so only drawing is let through: these elements and attributes, nothing
# else (no script, style, foreignObject, a, on… attribute, no reference that leaves the file).
DRAWING_ELEMENTS = frozenset(("svg", "g", "path", "circle", "ellipse", "rect", "line", "polyline", "polygon", "use", "defs", "symbol"))
DRAWING_ATTRIBUTES = frozenset((
    "d", "cx", "cy", "r", "rx", "ry", "x", "y", "x1", "y1", "x2", "y2", "width", "height", "points", "transform", "viewBox",
    "fill", "stroke", "stroke-width", "stroke-linecap", "stroke-linejoin", "stroke-dasharray", "opacity", "fill-opacity",
    "stroke-opacity", "fill-rule", "id", "href"))


def safe_value(key: str, value: str) -> bool:
    """May this attribute value go onto the page? A browser reads it as CSS, where `u\\72l(` is a `url(`, so no backslash at all,
    and no function call but url(#…) into the file and plain colours (rgb, hsl); a transform is only its own functions.

    `value` is what the page gets, param() already replaced (drawing_node does that with a plain colour first): a
    param(fill) inside url( would be url(currentColor#a) there, a call that is no reference into the file."""
    if "\\" in value:
        return False
    if key == "transform":
        return bool(TRANSFORM.fullmatch(value))
    return "(" not in SAFE_CALL.sub("", value)


def drawing_node(element, colours: dict):
    """(name, attributes, children) of an element and what is allowed below it, or None for an element that is not drawing.

    A dropped element takes its whole subtree with it. An attribute stays when it is on the list, its value is `safe_value`,
    and an href is local (#…); xlink:href becomes href. param(fill) and param(outline) are replaced by `colours` here, in the values."""
    tag = element.tag
    name = tag[len(SVG_NS):] if isinstance(tag, str) and tag.startswith(SVG_NS) else tag
    if not isinstance(name, str) or name not in DRAWING_ELEMENTS:        # also an element of another namespace: "{…}script"
        return None
    attributes = {}
    for key, value in element.attrib.items():
        key = "href" if key == XLINK_HREF else key
        if key not in DRAWING_ATTRIBUTES:
            continue
        if key == "href":
            if not value.startswith("#") or "\\" in value:
                continue
        elif not safe_value(key, SVG_PARAM.sub("currentColor", value)):   # checked as the page gets it: a plain colour stands for param()
            continue
        attributes[key] = SVG_PARAM.sub(lambda m: colours[m.group(1)], value)
    children = [node for node in (drawing_node(child, colours) for child in element) if node]
    return name, attributes, children


def node_ids(node) -> set:
    name, attributes, children = node
    found = {attributes["id"]} if "id" in attributes else set()
    return found.union(*(node_ids(child) for child in children))


def node_markup(node, ids: set, prefix: str) -> str:
    """The node as markup, its ids (and the url(#…) and href="#…" pointing at them) prefixed so tiles do not collide."""
    name, attributes, children = node
    out = []
    for key, value in attributes.items():
        if key == "id":
            value = f"{prefix}-{value}"
        elif key == "href":
            value = f"#{prefix}-{value[1:]}" if value[1:] in ids else value
        else:
            value = URL_REFERENCE.sub(lambda m: f"url(#{prefix}-{m.group(2)})" if m.group(2) in ids else m.group(0), value)
        out.append(f' {key}="{html.escape(value, quote=True)}"')
    inner = "".join(node_markup(child, ids, prefix) for child in children)
    return f"<{name}{''.join(out)}>{inner}</{name}>" if inner else f"<{name}{''.join(out)}/>"


def view_box_numbers(attributes: dict) -> tuple:
    """The numbers of an SVG root's viewBox as written (inf and nan included), () when it has none or they are no numbers."""
    try:
        return tuple(float(n) for n in re.split(r"[\s,]+", attributes.get("viewBox", "").strip()))
    except ValueError:
        return ()


def view_box_finite(attributes: dict) -> bool:
    """False for a viewBox that names a number that is not finite (inf, nan, 1e999): view_box then falls back, the specimens
    refuse the drawing."""
    return all(math.isfinite(n) for n in view_box_numbers(attributes))


def view_box(attributes: dict) -> tuple:
    """(min-x, min-y, width, height) of an SVG root: its viewBox; without a usable one its width and height (unit dropped)
    from the origin; without those 0 0 10 10."""
    box = view_box_numbers(attributes)
    if len(box) == 4 and all(math.isfinite(n) for n in box) and box[2] > 0 and box[3] > 0:
        return box
    sides = [LENGTH.fullmatch(attributes.get(key, "")) for key in ("width", "height")]
    if all(sides) and all(float(side.group(1)) > 0 for side in sides):
        return (0, 0, float(sides[0].group(1)), float(sides[1].group(1)))
    return (0, 0, 10, 10)


QGIS_PARAMS = {"fill": "param(fill)", "outline": "param(outline)"}   # QGIS puts the symbol's colours in at these


def read_drawing(path: str, colours: dict):
    """The drawing node of the SVG file `path` (drawing_node of its root, `colours` for param(fill) and param(outline)),
    or None for a file that is missing, does not parse, declares entities or is no <svg>."""
    try:
        with open(path, "rb") as f:
            return read_drawing_bytes(f.read(), colours)
    except OSError:
        return None


def read_drawing_bytes(data: bytes, colours: dict):
    """What read_drawing makes of a file, for the bytes of an SVG already in hand (one embedded in a symbol library)."""
    try:
        if b"<!ENTITY" in data:
            return None
        node = drawing_node(ET.fromstring(data), colours)
    except ET.ParseError:
        return None
    return node if node and node[0] == "svg" else None


def drawing_svg(node) -> str:
    """The text of a drawing node (an <svg> root) as a standalone SVG: its viewBox settled by view_box, width and height
    dropped, so the viewBox alone says the aspect."""
    name, attributes, children = node
    box = view_box(attributes)
    root = {"xmlns": "http://www.w3.org/2000/svg", "viewBox": " ".join(f"{n:g}" for n in box),
            **{key: value for key, value in attributes.items() if key not in ("viewBox", "width", "height")}}
    return node_markup((name, root, children), node_ids(node), "svg")


def clean_svg(path: str):
    """The SVG file `path` with only drawing kept (the allowlist of the specimens: no script, style, image, foreignObject,
    on… attribute or reference that leaves the file), as a standalone SVG. param(fill) and param(outline) stay as QGIS
    reads them. None for a file that is missing or unreadable."""
    node = read_drawing(path, QGIS_PARAMS)
    return drawing_svg(node) if node else None


# ---------------------------------------------------------------- the greyscale rule (imhof's check and kanevas' report)

LUMA_TINT_MAX = 0.88    # a tint that carries meaning must not be lighter (office print drops it)
LUMA_STEP_MIN = 0.05    # two touching areas must differ by at least this much in luma
FORM_FEATURES = ("hatch", "pattern")   # layer kinds that tell an area apart by form, not by tone


PAPERS = ("unprinted", "printed")


def print_settings(T: Tokens) -> dict:
    """The optional print object, with its defaults: {"paper", "ground_hex", "greyscale"}.

    paper: unprinted (the paper is the ground) or printed (the ground is an ink tone). ground: a colour alias,
    default {role.surface.ground} if that role exists, else None. greyscale: whether the style must read in grey
    (default True). An unknown paper, a ground that does not resolve or a greyscale that is no bool is an error."""
    given = ext(T.data).get("print")
    if given is None:
        given = {}
    if not isinstance(given, dict):
        T.errors.append("print: must be an object with paper, ground and greyscale")
        given = {}
    paper = given.get("paper", "unprinted")
    if paper not in PAPERS:
        T.errors.append(f"print.paper: {paper!r} is not one of {PAPERS}")
        paper = "unprinted"
    ground = given.get("ground")
    if ground is None and "role.surface.ground" in T.flat:
        ground = "{role.surface.ground}"
    ground_hex = None
    if ground is not None:
        if isinstance(ground, str) and ALIAS.match(ground):
            path, found = T.resolve(ground)
            ground_hex = found if path else None
        else:
            T.errors.append(f"print.ground: {ground!r} is not a colour alias such as {{role.surface.ground}}")
    greyscale = given.get("greyscale", True)
    if not isinstance(greyscale, bool):
        T.errors.append(f"print.greyscale: {greyscale!r} must be true or false")
        greyscale = True
    return {"paper": paper, "ground_hex": ground_hex, "greyscale": greyscale}


def mix_hex(top: str, ground: str, alpha: float) -> str:
    """`top` laid over `ground` at opacity `alpha`, mixed on the gamma-coded values the way QGIS blends."""
    return rgb_to_hex(alpha * hex_to_rgb(top) + (1 - alpha) * hex_to_rgb(ground))


def usable_layers(symbol: dict) -> list:
    """The layers of a symbol that are dicts of a known kind with every required key; [] if `layers` is no list."""
    layers = symbol.get("layers")
    if not isinstance(layers, list):
        return []
    return [layer for layer in layers
            if isinstance(layer, dict) and layer.get("kind", "line") in LAYER_KEYS and not missing_keys(layer)]


def area_facts(T: Tokens, symbol: dict, ground: str) -> dict:
    """What the greyscale check needs of an area symbol.

    fills: [(fill hex, that fill mixed with the ground by its opacity)] · tone: the mix of the top fill, or None ·
    outlines: the luma of each outline colour · form: a hatch or pattern layer, also of a kind this build does not
    know yet (a `pattern` layer counts by its name)."""
    fills, outlines = [], []
    for layer in usable_layers(symbol):
        if layer.get("kind") != "fill":
            continue
        colour = colour_of(T, layer.get("color"))
        if colour is None:
            continue
        fills.append((colour, mix_hex(colour, ground, layer_alpha(layer))))
        outline = colour_of(T, layer.get("outline"))
        if outline is not None:
            outlines.append(luma(outline))
    raw = symbol.get("layers") if isinstance(symbol.get("layers"), list) else []
    form = any(isinstance(layer, dict) and layer.get("kind") in FORM_FEATURES for layer in raw)
    return {"fills": fills, "tone": fills[-1][1] if fills else None, "outlines": outlines, "form": form}


def tells_apart(area: dict, tones: tuple) -> bool:
    """True if the area has a form feature: a hatch or pattern, or an outline that differs from every tone in luma."""
    return area["form"] or any(all(abs(outline - luma(tone)) >= LUMA_STEP_MIN - 1e-9 for tone in tones)
                               for outline in area["outlines"])


def areas_distinguishable(first: dict, second: dict) -> tuple:
    """(True if two touching areas read apart in greyscale print, their luma gap). Facts come from `area_facts`.

    They do when the tones differ by LUMA_STEP_MIN in luma, or one of them has a form feature: a hatch or pattern,
    or an outline that differs from both tones. The one rule imhof checks in the tokens and kanevas in the data."""
    tones = (first["tone"], second["tone"])
    gap = abs(luma(tones[0]) - luma(tones[1]))
    return gap >= LUMA_STEP_MIN - 1e-9 or tells_apart(first, tones) or tells_apart(second, tones), gap


def too_light(colour: str, mixed: str, ground: str) -> bool:
    """True if a fill other than the ground itself, mixed with the ground, is lighter than LUMA_TINT_MAX."""
    return colour != ground and luma(mixed) > LUMA_TINT_MAX + 1e-9


def declared_pairs(T: Tokens, areas: dict, known: set) -> set:
    """The pairs named in `touches`, as frozensets of two symbol ids. A malformed entry is an error in every format.

    `touches` lists symbol ids written "meadow", "symbol.meadow" or "{symbol.meadow}"; `areas` is {id: symbol
    object} of the area symbols, `known` every symbol id."""
    pairs = set()
    for where, symbol in areas.items():
        touches = symbol.get("touches")
        if touches is None:
            continue
        if not isinstance(touches, list):
            T.errors.append(f"{where}: touches must be a list of symbol ids")
            continue
        for ref in touches:
            if not isinstance(ref, str):
                T.errors.append(f"{where}: touches entries must be symbol ids (strings), not {ref!r}")
                continue
            other = ref.strip("{}")
            other = other if other.startswith("symbol.") else f"symbol.{other}"
            if other in areas:
                if other != where:
                    pairs.add(frozenset((where, other)))
            elif other in known:
                T.errors.append(f"{where}: touches {ref!r} is not an area symbol")
            else:
                T.errors.append(f"{where}: touches {ref!r} points at no symbol")
    return pairs


# ---------------------------------------------------------------- checks the outputs rely on

def check_palette(T: Tokens, palette: dict, where: str) -> dict:
    """Status and hex/OKLCH agreement of palette tones. Returns {path: hex}."""
    hexes = {}
    for path, token in palette.items():
        status = ext(token).get("status")
        if status not in STATUS:
            T.errors.append(f"{path}: status missing or unknown ({status}); one of {STATUS}")
        value = token["$value"]
        if isinstance(value, str) and ALIAS.match(value):   # a tone kept from the source: {source.palette.x}
            hexes[path] = T.resolve(value)[1]
            continue
        try:
            hexes[path] = colour_hex(value)
        except ValueError as e:
            T.errors.append(f"{where}{path}: {e}")
            hexes[path] = "#ff00ff"
            continue
        if isinstance(value, dict) and value.get("hex") and value.get("colorSpace") == "oklch":
            from_components = oklch_to_oklab(value["components"])
            from_hex = oklch_to_oklab(hex_to_oklch(hexes[path]))
            distance = delta_e_ok(from_components, from_hex)
            if distance > 0.01:
                T.errors.append(f"{where}{path}: hex {value['hex']} disagrees with its OKLCH components (ΔE_OK {distance:.3f})")
    return hexes


def check_symbol_shape(T: Tokens, path: tuple, symbol) -> list | None:
    """The shape of one symbol (`path`: where it is, `symbol`: its $extensions symbol): an object with a form of FORMS and a
    list of layers, each of a kind of LAYER_KEYS with its required keys; a point draws only markers. What is wrong goes to
    T.errors (an unknown key to T.warnings); a layer that fails here is left out of every library and style, so this is the
    check that says so. Returns [(kind, layer)] of the layers of a known kind ([] when layers is no list), None when the
    symbol is no object."""
    where = ".".join(path)
    if not isinstance(symbol, dict):
        T.errors.append(f"{where}: symbol must be an object with form and layers")
        return None
    if symbol.get("form") not in FORMS:
        T.errors.append(f"{where}: form {symbol.get('form')!r} is not one of {FORMS}")
    layers = symbol.get("layers", [])
    if not isinstance(layers, list):
        T.errors.append(f"{where}: layers must be a list")
        return []
    known = []
    for layer in layers:
        kind = layer.get("kind", "line") if isinstance(layer, dict) else None
        if kind not in LAYER_KEYS:
            T.errors.append(f"{where}: unknown layer kind {kind}")
            continue
        if symbol.get("form") == "point" and kind != "marker":
            T.errors.append(f"point symbol {path[-1]}: layer kind {kind} is not drawn in a point")
        for key in missing_keys(layer):
            T.errors.append(f"{where}: {kind} layer needs {key}")
        allowed = LAYER_KEYS[kind]["required"] + LAYER_KEYS[kind]["optional"] + ("kind",)
        for key in layer:
            if key not in allowed:
                T.warnings.append(f"{where}: {kind} layer has unknown key {key}")
        known.append((kind, layer))
    return known


def check_symbol_shapes(T: Tokens) -> None:
    """check_symbol_shape for every symbol of the tokens (the catalogue, not the source's)."""
    for path, group in groups_with(T.data, "symbol"):
        check_symbol_shape(T, path, ext(group)["symbol"])


def check_screen(T: Tokens) -> None:
    """The optional screen zoom rule, screen.zoom: how sizes grow with the zoom level.

    {reference: zoom 0–24 at which the print sizes hold, pxPerMm: px per mm there, perZoom: factor per zoom step,
    minPx: {line, point, text: the least size in px}}. A wrong type is an error. maplibre_sizes() builds the sizes."""
    screen = ext(T.data).get("screen")
    if screen is None:
        return
    zoom = screen.get("zoom") if isinstance(screen, dict) else None
    if not isinstance(screen, dict):
        T.errors.append("screen: must be an object with zoom")
        return
    if zoom is None:
        return
    if not isinstance(zoom, dict):
        T.errors.append("screen.zoom: must be an object with reference, pxPerMm, perZoom and minPx")
        return
    reference = zoom.get("reference")
    if not (is_number(reference) and 0 <= reference <= 24):
        T.errors.append(f"screen.zoom.reference: {reference!r} must be a zoom level from 0 to 24")
    for key in ("pxPerMm", "perZoom"):
        if not (is_number(zoom.get(key)) and zoom[key] > 0):
            T.errors.append(f"screen.zoom.{key}: {zoom.get(key)!r} must be a number above 0")
    min_px = zoom.get("minPx")
    if min_px is None:
        return
    if not isinstance(min_px, dict):
        T.errors.append(f"screen.zoom.minPx: must be an object with {', '.join(ZOOM_MIN_KEYS)}")
        return
    for key, value in min_px.items():
        if key not in ZOOM_MIN_KEYS:
            T.warnings.append(f"screen.zoom.minPx: unknown key {key} (one of {ZOOM_MIN_KEYS})")
        if not (is_number(value) and value > 0):
            T.errors.append(f"screen.zoom.minPx.{key}: {value!r} must be a number above 0")


# ---------------------------------------------------------------- palette, MapLibre, Typst

def palette_gpl(palette: dict, hexes: dict, name: str, head: str = None) -> str:
    """A GIMP palette; `head` (when given) is the comment line that ends the header."""
    lines = ["GIMP Palette", f"Name: {name}", "Columns: 4", f"# {head}" if head else "#"]
    for path, token in palette.items():
        h = hexes[path]
        red, green, blue = int(h[1:3], 16), int(h[3:5], 16), int(h[5:7], 16)
        lines.append(f"{red:3d} {green:3d} {blue:3d}\t{path.removeprefix('palette.')} ({ext(token).get('status')})")
    return "\n".join(lines) + "\n"


def maplibre_colors(hexes: dict, role_hex: dict) -> dict:
    """The flat table of a MapLibre style template: "{palette.violet}" → "#3c3955", palette tones first, then roles."""
    colors = {}
    for path, h in list(hexes.items()) + list(role_hex.items()):
        colors["{" + path + "}"] = h
    return colors


def tokens_typ(T: Tokens, hexes: dict, roles: dict, role_hex: dict, head: str) -> str:
    lines = [f"// {head}", "#let palette = ("]
    for path, h in hexes.items():
        lines.append(f'  "{path.removeprefix("palette.")}": rgb("{h}"),')
    lines += [")", "#let role = ("]
    for path, token in roles.items():
        tones = [x for x in T.chain(token["$value"]) if x.startswith("palette.")]
        if tones:   # a palette tone in the chain: point at it
            lines.append(f'  "{path.removeprefix("role.")}": palette.at("{tones[0].removeprefix("palette.")}"),')
        else:       # the chain ends in the source (or a plain colour): write the resolved colour
            lines.append(f'  "{path.removeprefix("role.")}": rgb("{role_hex[path]}"),')
    lines.append(")")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------- sizes by zoom, project variables

MM_PER_PT = 25.4 / 72
ZOOM_SPAN = 6                 # stops run this many zoom levels each way of the reference
PT_SIZE = re.compile(r"^\s*([\d.]+)\s*pt\s*$")


def zoom_kind(path: str, unit: str) -> str:
    """The floor a size is held to by the zoom rule's minPx: 'line', 'point', 'text', or None (no floor)."""
    if path.startswith(("size.stroke.", "size.clearance.")):
        return "line"
    if path.startswith("size.symbol."):
        return "point"
    return "text" if unit == "pt" else None


def size_stops(mm: float, zoom: dict, kind: str) -> list:
    """The interpolation stops [z, px, z, px, …] of a size in mm: mm × pxPerMm × perZoom ** (z − reference), never
    below minPx[kind], rounded to 0.01; from reference − 6 to reference + 6, kept inside 0 … 24."""
    reference, per_zoom = zoom["reference"], zoom["perZoom"]
    floor = (zoom.get("minPx") or {}).get(kind)
    first = math.ceil(max(0, reference - ZOOM_SPAN))
    last = math.floor(min(24, reference + ZOOM_SPAN))
    stops = []
    for z in range(first, last + 1):
        px = mm * zoom["pxPerMm"] * per_zoom ** (z - reference)
        stops += [z, round(max(px, floor) if floor else px, 2)]
    return stops


def maplibre_sizes(T: Tokens):
    """The MapLibre sizes of the screen zoom rule: {"{size.stroke.thin}": ["interpolate", ["exponential", perZoom],
    ["zoom"], z, px, …]}, one per size token (size.*, in mm, or in pt as text) and one per type role with a printSize
    ({typography.label}); None without screen.zoom.

    A type role is sized by its printSize (pt), the print size the zoom rule scales; its fontSize is already a screen
    size in px. A role without a printSize in pt is left out."""
    screen = ext(T.data).get("screen")
    zoom = screen.get("zoom") if isinstance(screen, dict) else None
    if not isinstance(zoom, dict):
        return None
    sizes = {}
    for path, token in T.design("number").items():
        if not path.startswith("size."):
            continue
        unit = ext(token).get("unit", "mm")
        value = T.number(token["$value"], unit)
        if unit in ("mm", "pt"):
            mm = value if unit == "mm" else value * MM_PER_PT
            sizes["{" + path + "}"] = ["interpolate", ["exponential", zoom["perZoom"]], ["zoom"],
                                       *size_stops(mm, zoom, zoom_kind(path, unit))]
    for path, token in T.design("typography").items():
        match = PT_SIZE.match(T.print_size(ext(token).get("printSize")))
        if match:
            sizes["{" + path + "}"] = ["interpolate", ["exponential", zoom["perZoom"]], ["zoom"],
                                       *size_stops(float(match.group(1)) * MM_PER_PT, zoom, "text")]
    return sizes


def project_variables(T: Tokens) -> dict:
    """What a QGIS project carries as variables: every role and every size, as
    {variable_name(path): {"token": path, "value": "#rrggbb" | number, "unit": "mm" | "pt" | None}}.
    A role has the colour it resolves to (unit None); a size has its number and the unit its token names ("mm", "pt"),
    so a reader that has only this file (tokens_diff) can write a value the way the token does. Type roles have no variable.

    Two token paths can give one name (`size.a-b` and `size.a.b` are both tok_size_a_b): that is an error in T.errors,
    and the first path keeps the variable."""
    variables = {}

    def add(path: str, value, unit) -> None:
        name = variable_name(path)
        if name in variables:
            T.errors.append(f"{variables[name]['token']} and {path} are both the project variable {name}; rename one")
            return
        variables[name] = {"token": path, "value": value, "unit": unit}

    for path, token in T.of_type("role.", "color").items():
        add(path, T.resolve(token["$value"])[1], None)
    for path, token in T.design("number").items():
        if path.startswith("size."):
            unit = ext(token).get("unit", "mm")
            add(path, T.number(token["$value"], unit), unit)
    return variables
