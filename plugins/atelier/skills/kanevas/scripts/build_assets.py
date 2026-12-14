#!/usr/bin/env python3
"""Build the assets a map is made from out of a tokens.json (format 1.0): library, palette, MapLibre, Typst, variables, fonts.

Needs: Python 3, numpy. With --data-sources also PyYAML (QGIS's Python brings both). The portable part needs no QGIS; the layer styles
need PyQGIS (a Python that has none runs the script again with QGIS's, when QGIS is found).

    build_assets.py tokens.json --out design/build [--data-sources data-sources.yaml]
        writes qgis-symbols.xml, palette.gpl, tokens.typ, maplibre-colors.json, maplibre-sizes.json (with a screen zoom rule),
        project-variables.json, fonts.md, and crs.wkt (when project.crs of data-sources.yaml is no EPSG code).
        With QGIS and --data-sources it also writes styles/<layer id>.qml and styles/<layer id>.greyscale.qml.
        Exit 0; 1 when the file is a 0.x file or has errors (nothing is written then); 2 when it cannot be read.

    import build_assets
    written = build_assets.build_portable(T, "design/build")     # the paths written; [] and nothing on disk when T.errors
    qml = build_assets.layer_qml(T, layer, variables, scale=25000)   # one layer style (needs QGIS's Python); greyscale=True for the twin

Everything is checked first and written after: a file in format 0.x (no formatVersion) is refused with a pointer to
*Migrating a project* in imhof's references/tokens-format.md; so is any error of the tokens, the zoom rule, the project variables
or the data-sources file. Without QGIS the line `not built without QGIS: styles/*.qml, sprite` says what is missing.

A layer style is a rule-based renderer made from the layer's classes (data-sources.yaml): one rule per mapped value with the
symbol of its content class, and last the ELSE rule, drawn as the `else` class, so a value without a class is seen, never lost.
Every colour and width that comes from a token alias is the static value plus a data-defined override var('tok_…') (the project
variable of project-variables.json); a style loaded in a project without the variable keeps the static value. The greyscale
twin has static greys (Rec. 709 luma) and no variables: a theme can switch to it. Labels come from `labels` of the layer.

For a Ruby reader: a dict is a Hash, a list an Array, `for x in xs:` is `xs.each do |x|`, an f-string f"{x}" is "#{x}",
`x or y` is `x || y`, `dict.setdefault(k, v)` is `hash[k] ||= v`, `def f(x: str) -> int:` only annotates types (nothing is
enforced), `re.sub(pattern, fn, text)` is `text.gsub(pattern) { fn.(Regexp.last_match) }`, and a `with … as x:` block is a method that yields.
"""
import argparse
import contextlib
import importlib.util
import json
import os
import re
import subprocess
import sys
import uuid

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import colorspace  # noqa: E402
import map_assets  # noqa: E402
import qgis_run  # noqa: E402
import tokens_io  # noqa: E402
from tokens_io import ALIAS, ext, groups_with, variable_name  # noqa: E402

SHAPE_ERRORS = (AttributeError, TypeError, KeyError, IndexError)   # what a token file of the wrong shape raises
REEXEC = "KANEVAS_REEXEC"                                              # set in the child that runs the build again with QGIS's Python
NO_QGIS_LINE = "not built without QGIS: styles/*.qml, sprite"
EPSG_CODE = re.compile(r"\s*EPSG:\d+\s*", re.IGNORECASE)
WKT_START = re.compile(r"\s*[A-Z_]+\[")          # PROJCRS[…, GEOGCS[…, COMPD_CS[…
WEIGHT_NAMES = {100: "Thin", 200: "ExtraLight", 300: "Light", 400: "Regular", 500: "Medium", 600: "Semibold",
                700: "Bold", 800: "ExtraBold", 900: "Black"}


def dumps(data) -> str:
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


def weight_label(weight) -> str:
    """400 → '400 Regular'; a weight without a usual name stays as written."""
    return f"{weight} {WEIGHT_NAMES[weight]}" if weight in WEIGHT_NAMES else str(weight)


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


# ---------------------------------------------------------------- layer styles (QGIS)

HALO_MM = 0.4                                                # the width of a label buffer: it has no token of its own
FIELD_TYPES = {"String": "QString", "Integer": "Int", "Real": "Double"}      # data-sources type → QMetaType.Type member
MEMORY_GEOMETRY = {"polygon": "Polygon", "line": "LineString", "point": "Point"}
SYMBOL_TYPE = {"area": "fill", "line": "line", "point": "marker", "special": "marker"}   # the QGIS type of a symbol form
LAYER_TYPE = {"polygon": "fill", "line": "line", "point": "marker"}                       # … of a layer's geometry
UUID = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")
COLOUR_OPTION = re.compile(r'value="(\d+),(\d+),(\d+),(\d+)"')                # a colour as map_assets.rgba writes it
# a whole attribute value, r,g,b,a[,rgb:…]; in a callout QGIS writes whole symbols as escaped text, where the quote is &quot;
COLOUR_VALUE = re.compile(r'(?:(?<=")|(?<=&quot;))(\d+),(\d+),(\d+),(\d+)(?:,rgb:[^"&]*)?(?="|&quot;)')
NEUTRAL = "0,0,0,0,rgb:0,0,0,0"
WEIGHT_BY_NAME = {name.lower(): weight for weight, name in WEIGHT_NAMES.items()} | {"normal": 400, "regular": 400, "demibold": 600}


def grey_hex(hex_colour: str) -> str:
    """'#8fb8d8' → '#aaaaaa': the grey of its Rec. 709 luma (colorspace.luma), as a hex colour."""
    grey = round(colorspace.luma(hex_colour) * 255)
    return f"#{grey:02x}{grey:02x}{grey:02x}"


def grey_library(xml: str) -> str:
    """The style library XML with every colour option (value="r,g,b,a") turned to its grey, the alpha kept."""
    def swap(match) -> str:
        red, green, blue, alpha = (int(x) for x in match.groups())
        grey = grey_hex(f"#{red:02x}{green:02x}{blue:02x}")
        return f'value="{int(grey[1:3], 16)},{int(grey[3:5], 16)},{int(grey[5:7], 16)},{alpha}"'
    return COLOUR_OPTION.sub(swap, xml)


def stable_ids(text: str) -> str:
    """Every UUID of `text` (QGIS makes a random one per symbol layer and rule) replaced by uuid5(NAMESPACE_URL,
    "kanevas/<n>"), n counting the different UUIDs in the order they first appear; one UUID stays one value, so references hold.
    The same style then comes out byte for byte the same on every run (QGIS writes its elements in a stable order)."""
    seen = {}

    def swap(match) -> str:
        found = match.group(0).lower()
        if found not in seen:
            seen[found] = str(uuid.uuid5(uuid.NAMESPACE_URL, f"kanevas/{len(seen)}"))
        return seen[found]
    return UUID.sub(swap, text)


def neutralise(text: str, allowed: set) -> str:
    """Every colour of the QML that is no token colour set to nothing (0,0,0,0): QGIS writes its default colours (a label
    shadow, a callout, the preview ground, the outline of a fill without one) and they are no part of the design.
    `allowed` is the set of (red, green, blue) of the token colours; a colour with alpha 0 stays as it is."""
    def swap(match) -> str:
        red, green, blue, alpha = (int(x) for x in match.groups())
        return match.group(0) if alpha == 0 or (red, green, blue) in allowed else NEUTRAL
    return COLOUR_VALUE.sub(swap, text)


@contextlib.contextmanager
def quiet(T: tokens_io.Tokens):
    """Reports (T.errors, T.warnings) made inside the block are dropped: a second look at what was reported already."""
    errors, warnings = len(T.errors), len(T.warnings)
    try:
        yield
    finally:
        del T.errors[errors:], T.warnings[warnings:]


def load_symbols(library_xml: str) -> dict:
    """{symbol name: QgsSymbol} of a style library XML (map_assets.qgis_xml). Needs QGIS."""
    from qgis.core import QgsReadWriteContext, QgsSymbolLayerUtils
    from qgis.PyQt.QtXml import QDomDocument
    doc = QDomDocument()
    ok, message, line, column = doc.setContent(library_xml)
    if not ok:
        raise ValueError(f"the style library is not readable: {message} (line {line})")
    symbols = {}
    element = doc.documentElement().firstChildElement("symbols").firstChildElement("symbol")
    while not element.isNull():
        symbol = QgsSymbolLayerUtils.loadSymbol(element, QgsReadWriteContext())
        for symbol_layer in symbol.symbolLayers():
            if hasattr(symbol_layer, "setSeed"):
                symbol_layer.setSeed(1)                      # a point pattern picks a random seed, used only for random offsets
        symbols[element.attribute("name")] = symbol
        element = element.nextSiblingElement("symbol")
    return symbols


def variable_call(value, variables: dict):
    """var('tok_…') for a token alias that has a project variable (a role, a size); None for a number or any other alias."""
    match = ALIAS.match(value) if isinstance(value, str) else None
    name = variable_name(match.group(1)) if match else None
    return f"var('{name}')" if name in variables else None


def colour_expression(value, variables: dict, alpha: float = 1.0):
    """The data-defined colour of an alias: var('tok_…'); with an alpha below 1 set_color_part(…, 'alpha', 0…255) keeps it."""
    call = variable_call(value, variables)
    if call is None or alpha >= 1:
        return call
    return f"set_color_part({call}, 'alpha', {round(alpha * 255)})"


def width_expression(value, variables: dict):
    """The data-defined width of a size alias, var('tok_size_…'); for an edge (the pair (line width, edge per side) that
    map_assets.expand_casing keeps) var(line) + 2 * var(edge). None when nothing in it is a variable."""
    if isinstance(value, tuple):
        calls = [variable_call(part, variables) or (map_assets.number_text(part) if tokens_io.is_number(part) else None)
                 for part in value]
        if None in calls or all(variable_call(part, variables) is None for part in value):
            return None
        return f"{calls[0]} + 2 * {calls[1]}"
    return variable_call(value, variables)


def bind(symbol_layer, property_name, expression) -> None:
    """The data-defined override `expression` for a property of a symbol layer (nothing without an expression)."""
    if expression is not None:
        from qgis.core import QgsProperty, QgsSymbolLayer
        symbol_layer.setDataDefinedProperty(getattr(QgsSymbolLayer.Property, property_name), QgsProperty.fromExpression(expression))


def bind_symbol_layer(symbol_layer, layer_class: str, token: dict, variables: dict) -> None:
    """The overrides of one symbol layer: its colours and widths that come from token aliases are var('tok_…').
    `token` is the layer of the token symbol it was made from (a dict of tokens.json)."""
    alpha = tokens_io.layer_alpha(token)
    colour = lambda key: colour_expression(token.get(key), variables, alpha)       # noqa: E731
    edge = lambda key: colour_expression(token.get(key), variables)                # noqa: E731
    size = lambda key: width_expression(token.get(key), variables)                 # noqa: E731
    if layer_class == "SimpleLine":
        bind(symbol_layer, "StrokeColor", colour("color"))
        bind(symbol_layer, "StrokeWidth", width_expression(token.get("widthParts") or token.get("width"), variables))
    elif layer_class == "SimpleFill":
        if token.get("kind") == "pattern":                                          # the ground of a pattern
            bind(symbol_layer, "FillColor", edge("ground"))
        else:
            bind(symbol_layer, "FillColor", colour("color"))
            bind(symbol_layer, "StrokeColor", edge("outline"))
            bind(symbol_layer, "StrokeWidth", size("outlineWidth"))
    elif layer_class == "SimpleMarker":
        bind(symbol_layer, "FillColor", colour("color"))
        bind(symbol_layer, "StrokeColor", edge("outline"))
        bind(symbol_layer, "Size", size("size"))
        bind(symbol_layer, "StrokeWidth", size("outlineWidth"))
    elif layer_class == "FontMarker":
        bind(symbol_layer, "FillColor", edge("labelColor"))
    elif layer_class == "SvgMarker":                                                # a special symbol
        bind(symbol_layer, "FillColor", edge("color"))
        bind(symbol_layer, "StrokeColor", edge("outline"))
    elif layer_class == "PointPatternFill":                                         # the mark that is repeated
        mark = symbol_layer.subSymbol().symbolLayer(0)
        bind(mark, "FillColor", edge("color"))
        bind(mark, "StrokeColor", edge("color"))
    elif layer_class == "LinePatternFill":                                          # the lines of a hatch
        line = symbol_layer.subSymbol().symbolLayer(0)
        bind(line, "StrokeColor", colour("color"))
        bind(line, "StrokeWidth", size("width"))
    elif layer_class == "MarkerLine":                                               # a tick across the line
        tick, mark = token.get("tick") or {}, symbol_layer.subSymbol().symbolLayer(0)
        bind(mark, "StrokeColor", colour_expression(tick.get("color"), variables))
        bind(mark, "StrokeWidth", width_expression(tick.get("width"), variables))
        bind(mark, "Size", width_expression(tick.get("length"), variables))


def content_symbol(T: tokens_io.Tokens, name: str, library: dict, prefix: str):
    """(QGIS symbol or None, [(token layer, (QGIS layer class, options))], form) of a content class.
    None for the symbol of a `label` class (it draws no symbol, only its labels). ValueError for a class without a symbol."""
    entry = tokens_io.ext(T.data).get("content", {}).get(name, {})
    match = ALIAS.match(entry.get("symbol", "")) if isinstance(entry.get("symbol"), str) else None
    groups = {".".join(path): (path, group) for path, group in groups_with(T.data, "symbol")}
    if match is None or match.group(1) not in groups:
        raise ValueError(f"content class {name} names no symbol of tokens.json")
    path, group = groups[match.group(1)]
    symbol = ext(group)["symbol"]
    form = symbol.get("form")
    if form == "label":
        return None, [], form
    found = library.get(map_assets.symbol_name(prefix, path, group))
    if found is None or form not in SYMBOL_TYPE:
        raise ValueError(f"content class {name}: its symbol {'.'.join(path)} is not in the style library")
    if form == "special":
        pairs = [(symbol, ("SvgMarker", []))]
    else:
        layers = symbol.get("layers") if isinstance(symbol.get("layers"), list) else []
        with quiet(T):                                                   # the warnings were made when the library was
            pairs = list(map_assets.qgis_layers(T, map_assets.expand_casing(T, layers), ".".join(path)))
    return found, pairs, form


def symbol_for_layer(T, layer: dict, name: str, library: dict, prefix: str, variables: dict, greyscale: bool):
    """The symbol of content class `name` on `layer`: a copy of the library's, line classes on a polygon layer wrapped in
    a fill symbol (the boundary of an area), the colours and widths bound to variables (not in a greyscale style).
    ValueError for a class that cannot be drawn on this geometry."""
    from qgis.core import QgsFillSymbol
    symbol, pairs, form = content_symbol(T, name, library, prefix)
    if symbol is None:
        return None
    have, want = SYMBOL_TYPE[form], LAYER_TYPE[layer["geometry"]]
    symbol = symbol.clone()
    if have == "line" and want == "fill":
        symbol = QgsFillSymbol([part.clone() for part in symbol.symbolLayers()])
    elif have != want:
        raise ValueError(f"layer {layer['id']}: class {name} is drawn as a {have}, which cannot go on a {layer['geometry']} layer")
    if not greyscale and symbol.symbolLayerCount() == len(pairs):
        for symbol_layer, (token, (layer_class, _)) in zip(symbol.symbolLayers(), pairs):
            bind_symbol_layer(symbol_layer, layer_class, token, variables)
    return symbol


def text_size_pt(T: tokens_io.Tokens, path: str, token: dict) -> float:
    """The print size of a typography token in points (printSize, R8); ValueError when it is not given in pt."""
    found = map_assets.PT_SIZE.match(T.print_size(ext(token).get("printSize")))
    if not found:
        raise ValueError(f"{path}: printSize must be a size in pt like 8pt, as the labels are set in points")
    return float(found.group(1))


def label_settings(T: tokens_io.Tokens, layer: dict, variables: dict, greyscale: bool):
    """The QgsPalLayerSettings of a layer's `labels`: the typography token as text format (size = printSize in pt), the
    text colour of the token, a buffer in role.text.halo when there is one. Colour overrides are var('tok_…')."""
    from qgis.core import Qgis, QgsPalLayerSettings, QgsProperty, QgsTextBufferSettings, QgsTextFormat
    from qgis.PyQt.QtCore import Qt
    from qgis.PyQt.QtGui import QColor, QFont
    path = layer["labels"]["typography"]
    token = T.flat[path]
    value = token["$value"]
    size = text_size_pt(T, path, token)
    family = qgis_run.first_family(token)
    weight = value.get("fontWeight", 400)
    weight = WEIGHT_BY_NAME.get(weight.lower(), 400) if isinstance(weight, str) else weight
    font = QFont(family) if family else QFont()
    font.setWeight(QFont.Weight(min(WEIGHT_NAMES, key=lambda known: abs(known - weight))))
    tracking = ext(token).get("letterSpacingEm")
    if tokens_io.is_number(tracking) and tracking:
        font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, tracking * size)       # em of the print size, in points
    colour_of = (lambda hex_colour: grey_hex(hex_colour)) if greyscale else (lambda hex_colour: hex_colour)

    fmt = QgsTextFormat()
    fmt.setFont(font)
    fmt.setNamedStyle("")                                                                 # so the weight is the one that counts
    fmt.setSize(size)
    fmt.setSizeUnit(Qgis.RenderUnit.Points)
    if tokens_io.is_number(value.get("lineHeight")) and value["lineHeight"] > 0:
        fmt.setLineHeight(value["lineHeight"])
        fmt.setLineHeightUnit(Qgis.RenderUnit.Percentage)
    if ext(token).get("textTransform") == "uppercase":
        fmt.setCapitalization(Qgis.Capitalization.AllUppercase)
    settings = QgsPalLayerSettings()
    dynamic = settings.dataDefinedProperties()
    ink = ext(token).get("color")
    if isinstance(ink, str) and ink:
        fmt.setColor(QColor(colour_of(T.resolve(ink)[1])))
        if not greyscale and colour_expression(ink, variables):
            dynamic.setProperty(QgsPalLayerSettings.Property.Color, QgsProperty.fromExpression(colour_expression(ink, variables)))
    if "role.text.halo" in T.flat:
        buffer = QgsTextBufferSettings()
        buffer.setEnabled(True)
        buffer.setSize(HALO_MM)
        buffer.setSizeUnit(Qgis.RenderUnit.Millimeters)
        buffer.setColor(QColor(colour_of(T.resolve("{role.text.halo}")[1])))
        buffer.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        fmt.setBuffer(buffer)
        if not greyscale and variable_call("{role.text.halo}", variables):
            dynamic.setProperty(QgsPalLayerSettings.Property.BufferColor, QgsProperty.fromExpression(variable_call("{role.text.halo}", variables)))
    settings.setFormat(fmt)
    settings.setDataDefinedProperties(dynamic)
    settings.fieldName = layer["labels"]["field"]
    settings.isExpression = False
    if layer["geometry"] == "line":
        settings.placement = Qgis.LabelPlacement.Line
    return settings


def layer_qml(T: tokens_io.Tokens, layer: dict, variables: dict, greyscale: bool = False, *, scale: int, library: str = None) -> str:
    """The QML style of one data layer of data-sources.yaml (needs QGIS's Python), as text.

    A rule-based renderer: one rule per class of `datasources.class_rules`, each with the symbol of its content class from
    the style library and the class's legend text as label, the ELSE rule last. `variables` is project_variables(T);
    `scale` (required) the reference scale: `project.scale` of data-sources.yaml, the scale of the map that is made (1:25000 →
    25000), not a scale of tokens.json (R13); 0 asks for none. `library` the text of qgis-symbols.xml
    (made from T when not given). greyscale=True gives the static greys of the Rec. 709 luma and no variables.
    Second line of the text: `<!-- field contract: name:type, … -->`. ValueError for a layer that cannot be drawn."""
    import datasources
    qgis_run.start()
    from qgis.core import QgsField, QgsReadWriteContext, QgsRuleBasedRenderer, QgsMapLayer, QgsVectorLayer, QgsVectorLayerSimpleLabeling
    from qgis.PyQt.QtCore import QMetaType
    from qgis.PyQt.QtXml import QDomDocument
    meta = ext(T.data)
    prefix = meta.get("qgisPrefix") or meta.get("prefix", "ds")
    if library is None:
        with quiet(T):
            library = map_assets.qgis_xml(T, list(groups_with(T.data, "symbol")), prefix)
    symbols = load_symbols(grey_library(library) if greyscale else library)
    content = meta.get("content", {})

    root = QgsRuleBasedRenderer.Rule(None)
    levels = False
    for name, expression in datasources.class_rules(layer):
        symbol = symbol_for_layer(T, layer, name, symbols, prefix, variables, greyscale)
        entry = content.get(name, {})
        root.appendChild(QgsRuleBasedRenderer.Rule(symbol, 0, 0, expression, entry.get("legend") or entry.get("label") or name))
        levels = levels or (symbol is not None and symbol.symbolLayerCount() > 1)    # all edges under all lines (streets)
    renderer = QgsRuleBasedRenderer(root)
    renderer.setUsingSymbolLevels(levels)
    if scale:
        renderer.setReferenceScale(scale)

    data = QgsVectorLayer(MEMORY_GEOMETRY[layer["geometry"]], layer["id"], "memory")
    data.dataProvider().addAttributes([QgsField(field, getattr(QMetaType.Type, FIELD_TYPES[kind])) for field, kind in layer["fields"].items()])
    data.updateFields()
    data.setRenderer(renderer)
    if layer.get("labels"):
        data.setLabeling(QgsVectorLayerSimpleLabeling(label_settings(T, layer, variables, greyscale)))
        data.setLabelsEnabled(True)
    doc = QDomDocument()
    categories = QgsMapLayer.StyleCategory.Symbology | QgsMapLayer.StyleCategory.Labeling | QgsMapLayer.StyleCategory.Rendering
    failed = data.exportNamedStyle(doc, QgsReadWriteContext(), categories)
    if failed:
        raise ValueError(f"layer {layer['id']}: QGIS could not write the style: {failed}")

    colours = [T.resolve("{" + path + "}")[1] for path in {**T.of_type("palette.", "color"), **T.of_type("role.", "color")}]
    colours = [grey_hex(hex_colour) for hex_colour in colours] if greyscale else colours
    allowed = {tuple(int(hex_colour[i:i + 2], 16) for i in (1, 3, 5)) for hex_colour in colours}
    text = neutralise(doc.toString(), allowed)
    contract = ", ".join(f"{field}:{kind}" for field, kind in layer["fields"].items())
    first, _, rest = text.partition("\n")
    text = f"{first}\n<!-- {map_assets.comment_safe('field contract: ' + contract)} -->\n{rest}"
    return stable_ids(text).rstrip("\n") + "\n"


def styles_texts(T: tokens_io.Tokens, ds: dict, library: str, variables: dict) -> dict:
    """{"styles/<id>.qml": text, "styles/<id>.greyscale.qml": text} for every layer of the data-sources file, in its order.
    A layer that cannot be drawn is an error in T.errors (and has no files)."""
    scale = int(ds["project"]["scale"].split(":")[1])
    texts = {}
    for layer in ds["layers"]:
        for greyscale in (False, True):
            try:
                text = layer_qml(T, layer, variables, greyscale, scale=scale, library=library)
            except ValueError as error:
                T.errors.append(str(error))
                continue
            except SHAPE_ERRORS as error:                  # a shape of the layer or the tokens the style build did not expect
                T.errors.append(f"layer {layer.get('id')}: the style could not be built: {type(error).__name__}: {error}")
                continue
            texts[f"styles/{layer['id']}{'.greyscale' if greyscale else ''}.qml"] = text
    return texts


def portable_texts(T: tokens_io.Tokens, ds: dict = None, source: str = "tokens.json", styles: bool = False) -> dict:
    """{file name: text} of the portable assets, in the order they are written. Checks as it goes: whatever is wrong goes
    into T.errors (a token, the palette, the zoom rule, a project variable, the data-sources file) and the caller decides
    whether to write. The zoom rule is read only when it passed its check. With `styles` (and `ds`, QGIS's Python, and no
    error so far) the layer styles are added as "styles/<id>.qml" and "styles/<id>.greyscale.qml"."""
    meta = ext(T.data)
    prefix = meta.get("qgisPrefix") or meta.get("prefix", "ds")
    name = meta.get("name", prefix)
    head = f"generated from {source} — do not edit"
    palette = T.of_type("palette.", "color")
    roles = T.of_type("role.", "color")
    hexes = map_assets.check_palette(T, palette, "")
    errors_before = len(T.errors)
    map_assets.check_screen(T)
    screen_ok = len(T.errors) == errors_before          # maplibre-sizes.json is built only from a rule that passed
    role_hex = {path: T.resolve(token["$value"])[1] for path, token in roles.items()}
    texts = {
        "qgis-symbols.xml": map_assets.qgis_xml(T, list(groups_with(T.data, "symbol")), prefix, head),
        "palette.gpl": map_assets.palette_gpl(palette, hexes, name, head),
        "tokens.typ": map_assets.tokens_typ(T, hexes, roles, role_hex, head),
        "maplibre-colors.json": dumps(map_assets.maplibre_colors(hexes, role_hex)),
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
            texts.update(styles_texts(T, ds, texts["qgis-symbols.xml"], variables))
    return texts


def build_portable(T: tokens_io.Tokens, out: str, ds: dict = None, source: str = "tokens.json", styles: bool = False) -> list:
    """Write the portable assets into `out` and return their paths. With any error in T.errors nothing is written
    (not even `out` is made) and the result is []. `ds` is a loaded data-sources.yaml, `source` the tokens file's name,
    `styles` asks for the layer styles too (they need `ds` and QGIS's Python: see portable_texts)."""
    texts = portable_texts(T, ds, source, styles)
    T.errors = list(dict.fromkeys(T.errors))               # drop duplicates, keep order (like Array#uniq)
    if T.errors:
        return []
    os.makedirs(out, exist_ok=True)
    written = []
    for name, text in texts.items():
        path = os.path.join(out, *name.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        written.append(path)
    return written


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
    try:
        written = build_portable(T, args.out, ds, os.path.basename(args.tokens), styles=with_qgis)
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
    if not with_qgis:
        if hidden:
            print(f"{qgis_run.missing_message()} (the Python that was found cannot import qgis)")
        print(NO_QGIS_LINE)
    else:
        print(f"styles/*.qml: {len(styles) // 2} layers, {len(styles)} files" if ds is not None
              else "styles/*.qml: not built, give --data-sources")
        print("sprite: not part of this build yet")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")   # a Windows pipe defaults to cp1252, which has no "→"
    sys.exit(main())
