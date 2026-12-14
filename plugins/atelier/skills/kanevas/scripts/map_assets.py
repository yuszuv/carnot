# shared with imhof/kanevas — maintained in kanevas; tests/test_shared_copies.py keeps the copies equal
"""Writing what a map tool takes from a token file: the QGIS style library, a GIMP palette, MapLibre colours, Typst tokens.

Needs: Python 3, numpy (through colorspace.py and tokens_io.py next to it).

    import tokens_io, map_assets
    T = tokens_io.load("tokens.json")
    xml = map_assets.qgis_xml(T, symbols, "ds")      # symbols: list(tokens_io.groups_with(T.data, "symbol"))

Every function takes the already checked Tokens and returns text (or a dict); none of them writes a file or checks a
token. A layer QGIS cannot take is left out: the checks that report it are build_tokens.py in imhof. This module is
shared by imhof and kanevas; kanevas is where it is maintained.

For a Ruby reader: a dict is a Hash, a list an Array, `for x in xs:` is `xs.each do |x|`, an
f-string f"{x}" is "#{x}", a generator (`yield`) is a lazy Enumerator, and `def f(x: str) -> int:` only annotates
types (nothing is enforced).
"""
from xml.sax.saxutils import quoteattr

from colorspace import normalise_hex
from tokens_io import Tokens, colour_of, ext, layer_alpha, missing_keys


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
        for key in ("cap", "join", "dash"):
            if key in above and key not in line:
                line[key] = above[key]
        concrete.append(line)
    return concrete


def qgis_layer(T: Tokens, layer: dict):
    """One symbol layer → (QGIS layer class, list of <Option> lines), or None.

    None for a layer QGIS cannot take: an unknown kind, a colour that is no alias, a ticks layer without a tick colour,
    a pattern without a ground (check_symbols has reported what is wrong). A pattern comes out as its ground only."""
    kind = layer.get("kind", "line")
    colour = colour_of(T, layer.get("color"))
    n = T.number   # widths and sizes may be numbers or aliases to size steps
    alpha = layer_alpha(layer)
    if kind == "pattern":
        ground = colour_of(T, layer.get("ground"))
        if ground is None:
            return None
        return "SimpleFill", [opt("color", rgba(ground)), opt("style", "solid"), opt("outline_style", "no")]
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


def qgis_layers(T: Tokens, layers: list):
    """(token layer, QGIS layer) pairs, bottom to top; a marker with a label gets a FontMarker above it.

    A layer of an unknown kind or without its required keys is skipped: check_symbols has reported it."""
    for layer in layers:
        if not isinstance(layer, dict) or missing_keys(layer):
            continue
        qgis = qgis_layer(T, layer)
        if qgis is None:
            continue
        yield layer, qgis
        if layer.get("kind") == "marker" and layer.get("label"):
            yield layer, font_marker(T, layer)


def qgis_xml(T: Tokens, symbols: list, prefix: str) -> str:
    """QGIS style library XML for all line, area and point symbols.

    A `pattern` layer is left out with a warning (only its `ground` is written, as a plain fill): kanevas builds it."""
    qgis_type = {"line": "line", "area": "fill", "point": "marker"}
    out = ['<!DOCTYPE qgis_style>', '<qgis_style version="2">', ' <symbols>']
    for path, group in symbols:
        symbol = ext(group)["symbol"]
        if not isinstance(symbol, dict) or symbol.get("form") not in qgis_type:
            continue
        layers = symbol.get("layers") if isinstance(symbol.get("layers"), list) else []
        for layer in layers:
            if isinstance(layer, dict) and layer.get("kind") == "pattern" and not missing_keys(layer):
                T.warnings.append(f"{'.'.join(path)}: pattern layer not in qgis-symbols.xml — kanevas builds it (0.10)")
        drawn = list(qgis_layers(T, expand_casing(T, layers)))
        if not drawn:
            continue   # nothing QGIS can take (a pattern without ground, only malformed layers): no empty symbol
        name = group.get("$description") or path[-1]
        legend_group = symbol.get("group")   # a malformed group is reported by check_symbols; leave it out of the tags
        tags = ",".join(x for x in (prefix, legend_group if isinstance(legend_group, str) else "") if x)
        out.append(f'  <symbol name={quoteattr(prefix + " · " + name)} type="{qgis_type[symbol["form"]]}" alpha="1" '
                   f'clip_to_extent="1" force_rhr="0" tags={quoteattr(tags)}>')
        for index, (layer, (layer_class, options)) in enumerate(drawn):
            out.append(f'   <layer class="{layer_class}" enabled="1" locked="0" pass="{index}">')
            out.append('    <Option type="Map">')
            out += options
            out.append('    </Option>')
            if layer_class == "MarkerLine":
                tick = layer["tick"]
                tick_colour = T.resolve(tick["color"])[1]
                out += [f'    <symbol name="@0@{index}" type="marker" alpha="1" clip_to_extent="1" force_rhr="0">',
                        '     <layer class="SimpleMarker" enabled="1" locked="0" pass="0">', '      <Option type="Map">',
                        opt("name", "line"), opt("angle", 90), opt("size", T.number(tick["length"])), opt("size_unit", "MM"),
                        opt("outline_color", rgba(tick_colour)), opt("outline_width", T.number(tick["width"])),
                        opt("outline_width_unit", "MM"), '      </Option>', '     </layer>', '    </symbol>']
            out.append('   </layer>')
        out.append('  </symbol>')
    out += [' </symbols>', '</qgis_style>', '']
    return "\n".join(out)


# ---------------------------------------------------------------- palette, MapLibre, Typst

def palette_gpl(palette: dict, hexes: dict, name: str) -> str:
    lines = ["GIMP Palette", f"Name: {name}", "Columns: 4", "#"]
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
