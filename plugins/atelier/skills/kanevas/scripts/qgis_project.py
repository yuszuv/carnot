#!/usr/bin/env python3
"""Assemble a QGIS project: token variables, data layers in order, their two named styles, a ground layer, three map themes.

Needs: QGIS's Python (PyQGIS); qgis_run.start() runs before qgis.core is imported here. This module is a library: the
project templates call it, they do not run it.

    import qgis_project
    qgis_project.apply_variables(project, variables)       # project-variables.json → tok_* project variables
    layers = qgis_project.add_layers(project, ds, root)    # {id: QgsVectorLayer}, the first layer of ds at the bottom
    qgis_project.load_styles(layers, "styles")             # styles <id>.qml and <id>.greyscale.qml → named styles
    ground = qgis_project.add_ground(project, extent, "EPSG:25833", "ground.gpkg",
                                     variable=qgis_project.ground_variable(T))
    qgis_project.make_themes(project, layers, ground, paper)   # print, screen, greyscale
    qgis_project.knockout_count(layers)                    # the layers whose labels are knocked out in print
    qgis_project.else_counts(layers["landcover"])          # features that fall into the else rule
    qgis_project.rule_filter(rules, rule)                  # the expression of what a rule takes (the else rule: what no other does)
    qgis_project.pin_datum_shift(project, src_crs, dst_crs)  # the PROJ string pinned, or None
    qgis_project.project_colour(project, "tok_role_map_water", "the water")   # ("#8fb8d8", "var('tok_role_map_water')")
    qgis_project.fill_symbol("#8fb8d8", "var('tok_role_map_water')")         # a fill without outline, bound

`project` is any QgsProject, not only QgsProject.instance(): the styles read their colours with var('tok_…'), and a
project's variables resolve in every render that has the project's scope (qgis_run.render_map and a print layout have it).
Nothing here prints or writes beside the ground file; the build that calls it reports (R4: `else: 1 feature(s) in landcover`).

Every data layer has a fixed id, layer_styles.layer_id of its id in data-sources.yaml: the label mask of a print knockout
(layer_styles) names the layers it masks by that id, and a copy of the project (meine-<name>.qgz) keeps it.

The ground layer is one polygon over the map extent, coloured by the token the file names in `print.ground` and marked with
the custom property kanevas/layer = ground. It is visible in the theme `screen`; in `print` and `greyscale` only when the
paper is printed (`print.paper` = printed), else the paper stays white (E2). No expression here uses overlay_*.

For a Ruby reader: a dict is a Hash; `str | None` says "String or nil"; a QGIS "enum" is a namespaced constant like
`Qgis::RenderUnit::Millimeters`; `for x in xs:` is `xs.each do |x|`; a keyword-only argument (after `*`) is a Ruby keyword.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import colorspace  # noqa: E402
import layer_styles  # noqa: E402
import qgis_run  # noqa: E402
from tokens_io import ALIAS, ext, variable_name  # noqa: E402

DEFAULT, GREYSCALE = "default", "greyscale"      # the two named styles of every layer
GROUND = "ground"                                # the kanevas/layer of the ground layer
THEMES = ("print", "screen", "greyscale")
PAPERS = ("printed", "unprinted")


def ground_variable(T) -> str | None:
    """The project variable of the token that `print.ground` names ('{role.surface.ground}' → 'tok_role_surface_ground'),
    or None when the tokens have no ground."""
    printing = ext(T.data).get("print")
    ground = printing.get("ground") if isinstance(printing, dict) else None
    match = ALIAS.match(ground) if isinstance(ground, str) else None
    return variable_name(match.group(1)) if match else None


def check_paper(paper: str) -> None:
    """ValueError unless `paper` is one of PAPERS (the token print.paper)."""
    if paper not in PAPERS:
        raise ValueError(f"print.paper must be one of {', '.join(PAPERS)}, not {paper!r}")


def project_colour(project, variable: str, what: str) -> tuple:
    """(the '#rrggbb' the project variable `variable` has now, "var('<variable>')"): a static colour and its binding (E1).
    ValueError, naming `what` ("the ground colour"), when the project does not have the variable as a colour."""
    from qgis.core import QgsExpressionContextUtils
    value = QgsExpressionContextUtils.projectScope(project).variable(variable)
    if not isinstance(value, str) or not value.startswith("#"):
        raise ValueError(f"{what} is the project variable {variable}, which the project does not have as a colour")
    return value, f"var('{variable}')"


def fill_symbol(colour: str | None, expression: str | None = None):
    """A fill symbol without outline in `colour` ('#rrggbb'; None: no fill at all), its colour bound to `expression` when given."""
    from qgis.core import QgsFillSymbol, QgsProperty, QgsSymbolLayer
    if colour is None:
        return QgsFillSymbol.createSimple({"style": "no", "outline_style": "no"})
    symbol = QgsFillSymbol.createSimple({"color": colour, "outline_style": "no"})
    if expression:
        symbol.symbolLayer(0).setDataDefinedProperty(QgsSymbolLayer.Property.FillColor, QgsProperty.fromExpression(expression))
    return symbol


def apply_variables(project, variables: dict) -> None:
    """Set every variable of project-variables.json ({name: {"token", "value", "unit"}}) as a project variable.

    A colour is its '#rrggbb' text, a size its number. Variables the project has besides these (the user's own, a stale
    tok_*) stay as they are."""
    qgis_run.start()
    from qgis.core import QgsExpressionContextUtils
    for name, entry in variables.items():
        QgsExpressionContextUtils.setProjectVariable(project, name, entry["value"])


def add_layers(project, ds: dict, root: str) -> dict:
    """Add the data layers of a loaded data-sources.yaml to the project and return {id: QgsVectorLayer} in the order of the file.

    The first layer of the file lies at the bottom of the layer tree and is drawn first. `root` is the folder `file:` is
    relative to. Each layer has the fixed id layer_styles.layer_id(<id>), the one a label mask names, and carries the custom
    property kanevas/layer = its id (qgis_run.check_layers names it by that).
    A file that cannot be opened gives a layer that is not valid: it is added all the same, and the export refuses it by name."""
    qgis_run.start()
    from qgis.core import QgsVectorLayer
    tree = project.layerTreeRoot()
    layers = {}
    for entry in ds["layers"]:
        path = os.path.join(root, entry["file"])
        layer = QgsVectorLayer(f"{path}|layername={entry['layer']}", entry["id"], "ogr")
        layer.setId(layer_styles.layer_id(entry["id"]))   # before the project owns it: QGIS refuses a new id after that
        layer.setCustomProperty("kanevas/layer", entry["id"])
        project.addMapLayer(layer, False)           # False: not into the tree by itself, the order is set here
        tree.insertLayer(0, layer)                  # each later layer goes on top of the ones before
        layers[entry["id"]] = layer
    return layers


def style_from_file(layer, path: str):
    """The QgsMapLayerStyle of the QML at `path` as `layer` reads it. The layer is left with that style loaded.

    Only symbology, labeling and rendering are read: a QML saved from QGIS also carries the layer's custom properties,
    and reading those would wipe kanevas/layer. RuntimeError when the file is missing or QGIS cannot read it."""
    from qgis.core import QgsMapLayer, QgsMapLayerStyle
    if not os.path.isfile(path):
        raise RuntimeError(f"layer {layer.customProperty('kanevas/layer')}: style file {path} not found")
    categories = QgsMapLayer.StyleCategory.Symbology | QgsMapLayer.StyleCategory.Labeling | QgsMapLayer.StyleCategory.Rendering
    message, ok = layer.loadNamedStyle(path, categories=categories)
    if not ok:
        raise RuntimeError(f"layer {layer.customProperty('kanevas/layer')}: cannot read style {path}: {message}")
    style = QgsMapLayerStyle()
    style.readFromLayer(layer)
    return style


def load_styles(layers: dict, styles_dir: str) -> None:
    """Give every layer the named styles `default` (styles/<id>.qml) and `greyscale` (styles/<id>.greyscale.qml); `default` is active.

    RuntimeError for a QML that is missing or unreadable (layers before it are styled already)."""
    qgis_run.start()
    for layer_id, layer in layers.items():
        manager = layer.styleManager()
        grey = style_from_file(layer, os.path.join(styles_dir, f"{layer_id}.greyscale.qml"))
        style_from_file(layer, os.path.join(styles_dir, f"{layer_id}.qml"))     # the layer's own style: `default`
        manager.addStyle(GREYSCALE, grey)
        manager.setCurrentStyle(DEFAULT)


def add_ground(project, extent, crs, path: str, *, variable: str | None):
    """Write one polygon over `extent` into the GeoPackage `path` (replaced when there) and add it as the layer `ground`, at
    the bottom of the tree. `extent` is a QgsRectangle or [xmin, ymin, xmax, ymax], `crs` an authid or a QgsCoordinateReferenceSystem.

    Its fill is the colour of the project variable `variable` (the token of print.ground, see ground_variable): the static
    value the variable has now, bound to var('…') so a changed variable changes the ground. The `greyscale` style is its grey
    (Rec. 709 luma), static. `variable` is a required keyword: the caller decides, None for tokens that have no ground
    (the ground is then white and bound to nothing). ValueError for a variable the
    project does not have (set apply_variables first)."""
    qgis_run.start()
    from qgis.core import (QgsCoordinateReferenceSystem, QgsFeature, QgsGeometry, QgsMapLayerStyle, QgsProject, QgsRectangle,
                           QgsSingleSymbolRenderer, QgsVectorFileWriter, QgsVectorLayer)
    if not isinstance(crs, QgsCoordinateReferenceSystem):
        crs = QgsCoordinateReferenceSystem(crs)
    if not isinstance(extent, QgsRectangle):
        extent = QgsRectangle(*extent)
    colour, expression = project_colour(project, variable, "the ground colour") if variable is not None else ("#ffffff", None)

    memory = QgsVectorLayer(f"Polygon?crs={crs.authid() or crs.toWkt()}", GROUND, "memory")
    feature = QgsFeature()
    feature.setGeometry(QgsGeometry.fromRect(extent))
    memory.dataProvider().addFeature(feature)
    options = QgsVectorFileWriter.SaveVectorOptions()
    options.driverName = "GPKG"
    options.layerName = GROUND
    options.actionOnExistingFile = QgsVectorFileWriter.ActionOnExistingFile.CreateOrOverwriteFile
    result = QgsVectorFileWriter.writeAsVectorFormatV3(memory, path, QgsProject.instance().transformContext(), options)
    if result[0] != QgsVectorFileWriter.WriterError.NoError:
        raise RuntimeError(f"cannot write {path}: {result[1]}")

    layer = QgsVectorLayer(f"{path}|layername={GROUND}", GROUND, "ogr")
    layer.setCustomProperty("kanevas/layer", GROUND)

    layer.setRenderer(QgsSingleSymbolRenderer(fill_symbol(colorspace.grey_of_hex(colour))))
    grey = QgsMapLayerStyle()
    grey.readFromLayer(layer)
    layer.setRenderer(QgsSingleSymbolRenderer(fill_symbol(colour, expression)))
    layer.styleManager().addStyle(GREYSCALE, grey)
    layer.styleManager().setCurrentStyle(DEFAULT)

    project.addMapLayer(layer, False)
    project.layerTreeRoot().addLayer(layer)         # appended: the last node is the bottom of the drawing order
    return layer


def knockout_count(layers: dict) -> int:
    """How many of `layers` knock out their labels in print: their labeling's text format has a mask on (layer_styles writes
    it into both named styles for a type role with `knockout: true`)."""
    count = 0
    for layer in layers.values():
        labeling = layer.labeling()
        if labeling is None or not hasattr(labeling, "settings"):
            continue
        fmt = labeling.settings().format()          # held here: mask() is a reference into it
        count += fmt.mask().enabled()
    return count


def make_themes(project, layers: dict, ground, paper: str) -> None:
    """Make the map themes print, screen and greyscale (E2).

    print and screen draw every layer in its style `default`, greyscale in its style `greyscale`. The ground is in screen;
    in print and greyscale only when `paper` is "printed" (the token print.paper): unprinted paper is the paper of the
    printer. ValueError for any other paper. A theme of the same name is replaced."""
    qgis_run.start()
    from qgis.core import QgsMapThemeCollection
    check_paper(paper)

    def theme(style: str, with_ground: bool):
        record = QgsMapThemeCollection.MapThemeRecord()
        records = []
        for layer in [*layers.values(), *([ground] if with_ground else [])]:
            entry = QgsMapThemeCollection.MapThemeLayerRecord(layer)
            entry.usingCurrentStyle = True
            entry.currentStyle = style
            records.append(entry)
        record.setLayerRecords(records)
        return record

    on_paper = paper == "printed"
    themes = project.mapThemeCollection()
    for name, style, with_ground in (("print", DEFAULT, on_paper), ("screen", DEFAULT, True), ("greyscale", GREYSCALE, on_paper)):
        themes.insert(name, theme(style, with_ground))


def rule_filter(rules: list, rule) -> str:
    """The expression of the features `rule` takes, one of the active top-level `rules` of a rule-based renderer: its filter
    (TRUE for none); for the else rule, the features none of the others takes, with a NULL counting as no match."""
    if not rule.isElse():
        return rule.filterExpression() or "TRUE"
    taken = " OR ".join(f"coalesce(({other.filterExpression() or 'TRUE'}), false)" for other in rules if not other.isElse())
    return f"NOT ({taken or 'false'})"


def else_counts(layer) -> int:
    """How many features fall into the else rule of the layer's rule-based renderer: those that none of the other rules take.

    Counted with a feature request without geometry. A NULL in the rule's field counts as no match. 0 for a layer without an
    else rule, and for one whose else rule is not active (it draws nothing, so nothing falls into it). ValueError when a rule's expression is not valid."""
    qgis_run.start()
    from qgis.core import Qgis, QgsExpression, QgsFeatureRequest, QgsRuleBasedRenderer
    renderer = layer.renderer()
    if not isinstance(renderer, QgsRuleBasedRenderer):
        return 0
    rules = [rule for rule in renderer.rootRule().children() if rule.active()]
    else_rule = next((rule for rule in rules if rule.isElse()), None)
    if else_rule is None:
        return 0
    for rule in (other for other in rules if not other.isElse()):
        expression = QgsExpression(rule_filter(rules, rule))
        if expression.hasParserError():
            raise ValueError(f"layer {layer.customProperty('kanevas/layer') or layer.name()}: rule {rule.filterExpression()!r}: "
                             f"{expression.parserErrorString()}")
    request = QgsFeatureRequest(QgsExpression(rule_filter(rules, else_rule)))
    request.setFlags(Qgis.FeatureRequestFlag.NoGeometry)
    return sum(1 for _ in layer.getFeatures(request))


def pin_datum_shift(project, src_crs, dst_crs) -> str | None:
    """Pin one coordinate operation from `src_crs` to `dst_crs` in the project and return its PROJ string; None when QGIS knows
    only one operation (or none) and there is nothing to choose.

    With several, QGIS would ask or pick by what the machine has. The choice here is the same on every machine: among the
    operations that are available here and need no grid file, the most accurate one (an unknown accuracy last); the first in
    QGIS's order breaks a tie. So a machine with the more accurate grid draws the same as one without it. None too when
    every one of them needs a grid this machine lacks."""
    qgis_run.start()
    from qgis.core import QgsCoordinateReferenceSystem, QgsDatumTransform
    src, dst = (c if isinstance(c, QgsCoordinateReferenceSystem) else QgsCoordinateReferenceSystem(c) for c in (src_crs, dst_crs))
    operations = QgsDatumTransform.operations(src, dst)
    if len(operations) < 2:
        return None
    usable = [o for o in operations if o.isAvailable and not o.grids]
    if not usable:
        return None
    best = min(usable, key=lambda o: o.accuracy if o.accuracy >= 0 else float("inf"))      # min keeps the first of equals
    context = project.transformContext()
    context.addCoordinateOperation(src, dst, best.proj)
    project.setTransformContext(context)
    return best.proj
