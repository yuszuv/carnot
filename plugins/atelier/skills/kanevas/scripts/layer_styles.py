"""The QML layer styles of a map: one rule-based renderer per data layer of data-sources.yaml, with its labels.

Needs: Python 3, numpy, PyYAML. The functions that make a style (layer_qml, styles_texts) need QGIS's Python; the helpers
(grey_library, stable_ids, neutralise) do not. build_assets.py is the command line that calls them.

    import layer_styles
    qml = layer_styles.layer_qml(T, layer, variables, scale=25000)   # one layer style; greyscale=True for the twin
    texts = layer_styles.styles_texts(T, ds, library, variables)     # {"styles/<id>.qml": text, …} for every layer

A layer style is a rule-based renderer made from the layer's classes (data-sources.yaml, datasources.class_rules): one rule
per mapped value with the symbol of its content class, and last the ELSE rule, drawn as the `else` class, so a value
without a class is seen, never lost. Every colour and width that comes from a token alias is the static value plus a
data-defined override var('tok_…') (the project variable of project-variables.json); a style loaded in a project without
the variable keeps the static value. The greyscale twin has static greys (colorspace.grey_of_hex) and no variables: a theme
can switch to it. Labels come from `labels` of the layer.

For a Ruby reader: a dict is a Hash, a list an Array, `for x in xs:` is `xs.each do |x|`, an f-string f"{x}" is "#{x}",
`x or y` is `x || y`, `def f(x: str) -> int:` only annotates types (nothing is enforced), `re.sub(pattern, fn, text)` is
`text.gsub(pattern) { fn.(Regexp.last_match) }`, a lambda is a one-line block, and a `with … as x:` block is a method that yields.
"""
import contextlib
import os
import re
import sys
import uuid

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import colorspace  # noqa: E402
import map_assets  # noqa: E402
import qgis_run  # noqa: E402
import tokens_io  # noqa: E402
from tokens_io import ALIAS, ext, groups_with, variable_name  # noqa: E402

SHAPE_ERRORS = (AttributeError, TypeError, KeyError, IndexError)   # what a token file of the wrong shape raises

HALO_MM = 0.4                                                # the width of a label buffer: it has no token of its own
SYMBOL_TYPE = {"area": "fill", "line": "line", "point": "marker", "special": "marker"}   # the QGIS type of a symbol form
LAYER_TYPE = {"polygon": "fill", "line": "line", "point": "marker"}                       # … of a layer's geometry
UUID = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")
COLOUR_OPTION = re.compile(r'value="(\d+),(\d+),(\d+),(\d+)"')                # a colour as map_assets.rgba writes it
# a whole attribute value, r,g,b,a[,rgb:…]; in a callout QGIS writes whole symbols as escaped text, where the quote is &quot;
COLOUR_VALUE = re.compile(r'(?:(?<=")|(?<=&quot;))(\d+),(\d+),(\d+),(\d+)(?:,rgb:[^"&]*)?(?="|&quot;)')
NEUTRAL = "0,0,0,0,rgb:0,0,0,0"


def grey_library(xml: str) -> str:
    """The style library XML with every colour option (value="r,g,b,a") turned to its grey, the alpha kept."""
    def swap(match) -> str:
        red, green, blue, alpha = (int(x) for x in match.groups())
        grey = colorspace.grey_of_hex(f"#{red:02x}{green:02x}{blue:02x}")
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


def fits_geometry(layer: dict, name: str, form: str) -> None:
    """ValueError for a content class whose symbol cannot go on the layer's geometry: a line class may go on a polygon layer
    (it draws the boundary), nothing else may differ. A `label` class draws no symbol and fits any layer."""
    if form not in SYMBOL_TYPE:
        return
    have, want = SYMBOL_TYPE[form], LAYER_TYPE[layer["geometry"]]
    if have != want and not (have == "line" and want == "fill"):
        raise ValueError(f"layer {layer['id']}: class {name} is drawn as a {have}, which cannot go on a {layer['geometry']} layer")


def label_only_symbol(geometry: str):
    """The symbol of a `label` class on a layer of `geometry` (polygon, line, point): it draws nothing (no fill, no stroke,
    opacity 0), but its rule takes the features, and QGIS labels only the features a rule draws. A rule without a symbol
    would leave the labels switched on and the map without them."""
    from qgis.core import QgsFillSymbol, QgsLineSymbol, QgsMarkerSymbol
    make = {"polygon": lambda: QgsFillSymbol.createSimple({"style": "no", "outline_style": "no"}),
            "line": lambda: QgsLineSymbol.createSimple({"line_style": "no"}),
            "point": lambda: QgsMarkerSymbol.createSimple({"color": "0,0,0,0", "outline_style": "no"})}[geometry]
    symbol = make()
    symbol.setOpacity(0)
    return symbol


def is_label_only(symbol) -> bool:
    """Whether `symbol` is the symbol of a `label` class (label_only_symbol): one that draws nothing."""
    return symbol is not None and symbol.opacity() == 0


def symbol_for_layer(T, layer: dict, name: str, library: dict, prefix: str, variables: dict, greyscale: bool):
    """The symbol of content class `name` on `layer`: a copy of the library's, line classes on a polygon layer wrapped in
    a fill symbol (the boundary of an area), the colours and widths bound to variables (not in a greyscale style); for a
    `label` class the symbol that draws nothing (label_only_symbol). ValueError for a class that cannot be drawn on this geometry."""
    from qgis.core import QgsFillSymbol
    symbol, pairs, form = content_symbol(T, name, library, prefix)
    if symbol is None:
        return label_only_symbol(layer["geometry"])
    have, want = SYMBOL_TYPE[form], LAYER_TYPE[layer["geometry"]]
    symbol = symbol.clone()
    fits_geometry(layer, name, form)
    if have == "line" and want == "fill":
        symbol = QgsFillSymbol([part.clone() for part in symbol.symbolLayers()])
    if not greyscale:
        if symbol.symbolLayerCount() != len(pairs):          # the library and the tokens disagree: the colours cannot be bound
            raise ValueError(f"layer {layer['id']}: class {name}: its symbol has {symbol.symbolLayerCount()} layers in the style library "
                             f"but {len(pairs)} in tokens.json, so its colours cannot be bound to the project variables")
        for symbol_layer, (token, (layer_class, _)) in zip(symbol.symbolLayers(), pairs):
            bind_symbol_layer(symbol_layer, layer_class, token, variables)
    return symbol


def text_size_pt(T: tokens_io.Tokens, path: str, token: dict) -> float:
    """The print size of a typography token in points (printSize, R8); ValueError when it is not given in pt."""
    found = map_assets.PT_SIZE.match(T.print_size(ext(token).get("printSize")))
    if not found:
        raise ValueError(f"{path}: printSize must be a size in pt like 8pt, as the labels are set in points")
    return float(found.group(1))


def text_format(T: tokens_io.Tokens, path: str, greyscale: bool = False):
    """The QgsTextFormat of the typography token `path`: its first font family and weight, its print size in points (R8), its
    line height, upper case when it says so, the static text colour of the token (`color` of its extension) and a buffer in
    role.text.halo when there is one. Static values only: the caller binds the colours (a label's settings, a layout's format).
    `greyscale` gives the greys (Rec. 709 luma) of the colours. ValueError when the print size is not in pt."""
    from qgis.core import Qgis, QgsTextBufferSettings, QgsTextFormat
    from qgis.PyQt.QtCore import Qt
    from qgis.PyQt.QtGui import QColor, QFont
    token = T.flat[path]
    value = token["$value"]
    size = text_size_pt(T, path, token)
    family = qgis_run.first_family(token)
    weight = qgis_run.font_weight(value.get("fontWeight", 400))
    font = QFont(family) if family else QFont()
    font.setWeight(QFont.Weight(weight))
    tracking = ext(token).get("letterSpacingEm")
    if tokens_io.is_number(tracking) and tracking:
        font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, tracking * size)       # em of the print size, in points
    colour_of = colorspace.grey_of_hex if greyscale else (lambda hex_colour: hex_colour)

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
    ink = ext(token).get("color")
    if isinstance(ink, str) and ink:
        fmt.setColor(QColor(colour_of(T.resolve(ink)[1])))
    if "role.text.halo" in T.flat:
        buffer = QgsTextBufferSettings()
        buffer.setEnabled(True)
        buffer.setSize(HALO_MM)
        buffer.setSizeUnit(Qgis.RenderUnit.Millimeters)
        buffer.setColor(QColor(colour_of(T.resolve("{role.text.halo}")[1])))
        buffer.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        fmt.setBuffer(buffer)
    return fmt


def label_settings(T: tokens_io.Tokens, layer: dict, variables: dict, greyscale: bool):
    """The QgsPalLayerSettings of a layer's `labels`: the typography token as text format (text_format), its colour and the
    buffer colour bound to var('tok_…') (not in a greyscale style)."""
    from qgis.core import Qgis, QgsPalLayerSettings, QgsProperty
    path = layer["labels"]["typography"]
    settings = QgsPalLayerSettings()
    dynamic = settings.dataDefinedProperties()
    ink = ext(T.flat[path]).get("color")
    if isinstance(ink, str) and ink and not greyscale and colour_expression(ink, variables):
        dynamic.setProperty(QgsPalLayerSettings.Property.Color, QgsProperty.fromExpression(colour_expression(ink, variables)))
    if "role.text.halo" in T.flat and not greyscale and variable_call("{role.text.halo}", variables):
        dynamic.setProperty(QgsPalLayerSettings.Property.BufferColor, QgsProperty.fromExpression(variable_call("{role.text.halo}", variables)))
    settings.setFormat(text_format(T, path, greyscale))
    settings.setDataDefinedProperties(dynamic)
    settings.fieldName = layer["labels"]["field"]
    settings.isExpression = False
    if layer["geometry"] == "line":
        settings.placement = Qgis.LabelPlacement.Line
    return settings


def layer_qml(T: tokens_io.Tokens, layer: dict, variables: dict, greyscale: bool = False, *, scale: int, library: str = None) -> str:
    """The QML style of one data layer of data-sources.yaml (needs QGIS's Python), as text.

    A rule-based renderer: one rule per class of `datasources.class_rules`, each with the symbol of its content class from
    the style library, the class's legend text (`legend`, empty when it has none) as label and the content class as
    description (layout_kit reads both), the ELSE rule last. `variables` is project_variables(T);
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
        legend = content.get(name, {}).get("legend") if isinstance(content.get(name), dict) else None
        legend = legend.strip() if isinstance(legend, str) else ""         # no legend text: the sheet's legend refuses the class
        root.appendChild(QgsRuleBasedRenderer.Rule(symbol, 0, 0, expression, legend, name))
        levels = levels or symbol.symbolLayerCount() > 1                             # all edges under all lines (streets)
    renderer = QgsRuleBasedRenderer(root)
    renderer.setUsingSymbolLevels(levels)
    if scale:
        renderer.setReferenceScale(scale)

    data = QgsVectorLayer(datasources.GEOMETRIES[layer["geometry"]], layer["id"], "memory")
    data.dataProvider().addAttributes([QgsField(field, getattr(QMetaType.Type, datasources.FIELD_TYPES[kind])) for field, kind in layer["fields"].items()])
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
    colours = [colorspace.grey_of_hex(hex_colour) for hex_colour in colours] if greyscale else colours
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

