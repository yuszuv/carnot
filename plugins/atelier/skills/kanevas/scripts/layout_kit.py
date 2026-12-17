#!/usr/bin/env python3
"""Lay out a printed sheet in a QGIS print layout: the page, the main map, an inset with its frame, a scale bar placed by
its ink, a legend made from what the map draws, a credit line, and paper panels behind them.

Needs: QGIS's Python (PyQGIS); qgis_run.start() runs before qgis.core is imported here. page_size needs nothing. This
module is a library: the project templates call it (sheet-inset, town-plan and atlas, stage 4), they do not run it.

    import layout_kit
    layout_kit.page_size("A4 landscape")                                    # (297.0, 210.0) mm; "420x297 mm" too
    layout = layout_kit.new_layout(project, "Sheet", "A4 landscape", "unprinted")
    main = layout_kit.add_main_map(layout, extent, 25000, layers, at_mm=(10, 10), theme="print")   # centred without at_mm; follows the theme
    layout_kit.add_panel(layout, (255, 10, 32, 32), "unprinted")            # paper behind what lies on the map
    inset = layout_kit.add_inset(layout, (255, 10, 32, 32), extent, 200000, layers, "role.text.primary")
    layout_kit.add_scale_bar(layout, main, 40, "role.text.primary", at_mm=(235, 177), text=layout_kit.furniture_format(T, project, "legend"))
    entries = layout_kit.legend_entries(project, main)                      # [("wood", "Wood and copse"), …]: only what main draws
    layout_kit.add_legend(layout, entries, (10, 175, 222, 20), T)           # RuntimeError with the shortfall when it does not fit
    layout_kit.place_legend(layout, ordered, (10, 175, 222, 20), fmt)       # the same for entries in their order and a text format;
                                                                            # ids `legend: <class>`, the box and order in LEGEND_PROPERTY
    layout_kit.add_credit(layout, "Data: …", (10, 196, 277, 4), T)          # RuntimeError when the text does not fit
    top = layout_kit.add_page(layout)                                       # a second page of the size of the first: y of its top, mm
    # a series of sheets: the main map is one sheet (its box is the size of a sheet), the grid covers the extent
    coverage = layout_kit.atlas_grid(extent, (120, 80), 25000, 10, crs, "stages/sheets.gpkg")      # 10 mm overlap; layer `sheets`: `page`, n_north …
    layout_kit.enable_atlas(layout, main, coverage, overview_box_mm=(255, 10, 32, 32))   # one PDF page per sheet, "n / total" on each

Every item lives in the layout of the project, so the layout's expression context has the project scope: the var('tok_…')
colours of the layer styles resolve on the sheet as on the map (a bare QgsMapSettings has no project scope, qgis_run.render_map
adds it). The legend is read from the renderer, not from a table beside it: a content class appears when a rule of a layer the
map draws takes a feature inside the map's extent (a label class: when its labels are on), and its patch is that rule's symbol
(a label class: a type specimen, LABEL_SAMPLE in the style of its labels, never a name from the data).
The rule's description is its content class and its label the legend text (layer_styles writes both); a drawn class without a
legend text is a KeyError, so the sheet never shows a class the legend does not explain. The scale bar is placed by its ink:
QGIS's item is larger than what it draws (padding, room for the labels), so the offset of the ink inside the item is measured
on a copy of the bar rendered alone, and the item is moved so the ink's top-left corner lands at `at_mm`. QGIS does not draw
the item an inset is clipped by, so the inset gets a second polygon, drawn on top, as its visible frame. No expression here
uses overlay_*.

The atlas is a sheet grid (grid_cells: the cells of the sheet's map box at the map's scale, overlapping by a width on paper, the
grid centred on the extent, pages numbered along the rows from the top left, each sheet with the pages of its neighbours in
n_north, n_east, n_south and n_west, for a label like `[% attribute(@atlas_feature, 'n_east') %]`) and QGIS's own atlas on it:
the main map is driven by the coverage layer at a fixed scale, the page number is a label of `[% @atlas_featurenumber %] / [% @atlas_totalfeatures %]`, and
the overview is an inset with an overview frame of the main map in it, so it marks the current sheet. The coverage layer joins the
project (kept in the qgz); qgis_run.export_pdf and render_layout write one page per sheet.

For a Ruby reader: a tuple (a, b) is a frozen Array; `class Entry(tuple)` is a pair that carries two more attributes, like a
Struct that still compares equal to [a, b]; `math.ceil` is `Float#ceil`; `divmod(a, b)` is `a.divmod(b)`; a list comprehension `[f(x) for x in xs]` is `xs.map { |x| f(x) }`; `min(xs, key=f)` is `xs.min_by(&f)`; a keyword-only
argument (after `*`) is a Ruby keyword argument; `next(iterator, None)` is `enum.first`.
"""
import json
import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import layer_styles  # noqa: E402
import qgis_project  # noqa: E402
import qgis_run  # noqa: E402
import tokens_io  # noqa: E402
from tokens_io import ALIAS, ext, variable_name  # noqa: E402

PAGE_FORMATS = {"A0": (841, 1189), "A1": (594, 841), "A2": (420, 594), "A3": (297, 420), "A4": (210, 297), "A5": (148, 210),
                "A6": (105, 148)}                                   # ISO 216, portrait, mm
NAMED_FORMAT = re.compile(r"\s*(A[0-6])(?:\s+(portrait|landscape))?\s*", re.I)
SIZE_FORMAT = re.compile(r"\s*(\d+(?:\.\d+)?)\s*x\s*(\d+(?:\.\d+)?)\s*mm\s*", re.I)
UNPRINTED = "#ffffff"           # the colour of paper nobody prints on: a panel on unprinted paper is the paper itself
NICE_STEPS = (1, 2, 2.5, 5)     # round numbers for a scale bar's length and an inset's scale, times a power of ten
SEGMENTS = {1: 2, 2: 2, 2.5: 5, 5: 5}       # segments of a scale bar by the first digits of its length
PATCH_MM = (8.0, 4.0)           # a legend patch: width, height
PATCH_GAP_MM = 2.0              # between a patch and its text
LABEL_SAMPLE = "Aa"             # the patch of a label-only class: a type specimen in its label style, never a data value
ROW_GAP_MM = 1.5                # between two legend rows
COLUMN_GAP_MM = 4.0             # between two legend columns
FRAME_MM = 0.25                 # the stroke of the inset frame
BAR_HEIGHT_MM = 1.5             # the box of the scale bar
INK_DPI = 600                   # the resolution the ink of a scale bar is measured at (0.04 mm)
FIT_MM = 0.01                   # what may stick out of a box or a page and still count as fitting (rounding)
LEGEND_PROPERTY = "kanevas/legend"   # the layout's custom property with the legend's box and classes (place_legend)


# ---------------------------------------------------------------- the page (no QGIS)

def page_size(fmt: str) -> tuple:
    """(width, height) in mm of a sheet format: "A0" … "A6" (portrait), with "portrait" or "landscape" after it, or
    "<width>x<height> mm". ValueError for anything else."""
    named = NAMED_FORMAT.fullmatch(fmt) if isinstance(fmt, str) else None
    if named:
        short, long = PAGE_FORMATS[named.group(1).upper()]
        landscape = (named.group(2) or "portrait").lower() == "landscape"
        return (float(long), float(short)) if landscape else (float(short), float(long))
    sized = SIZE_FORMAT.fullmatch(fmt) if isinstance(fmt, str) else None
    if sized and float(sized.group(1)) > 0 and float(sized.group(2)) > 0:
        return float(sized.group(1)), float(sized.group(2))
    raise ValueError(f"sheet format {fmt!r}: give A0 to A6 (optionally portrait or landscape) or '<width>x<height> mm'")


def nice(value: float, up: bool) -> float:
    """The round number (1, 2, 2.5 or 5 times a power of ten) next to `value`: the next one above (`up`) or below it."""
    if value <= 0:
        raise ValueError(f"no round number for {value}")
    power = 10 ** math.floor(math.log10(value))
    candidates = [step * power * factor for factor in (0.1, 1, 10) for step in NICE_STEPS]
    if up:
        return min(c for c in candidates if c >= value * (1 - 1e-9))
    return max(c for c in candidates if c <= value * (1 + 1e-9))


# ---------------------------------------------------------------- colours of the paper and the furniture

def paper_colour(project, paper: str, ground: str | None = None) -> tuple:
    """(hex, expression or None) of the paper: white on unprinted paper; on printed paper the ground, the project variable
    `ground` (qgis_project.ground_variable). ValueError for another paper, or printed paper without its ground."""
    qgis_project.check_paper(paper)
    if paper == "unprinted":
        return UNPRINTED, None
    if ground is None:
        raise ValueError("printed paper needs its ground colour (print.ground of the tokens)")
    return qgis_project.project_colour(project, ground, "the paper colour")


def stroke(colour: str, expression: str | None, width_mm: float):
    """A line symbol of `colour` and `width_mm`, bound to `expression` when there is one."""
    from qgis.core import QgsLineSymbol, QgsProperty, QgsSymbolLayer
    symbol = QgsLineSymbol.createSimple({"line_color": colour, "line_width": str(width_mm), "line_width_unit": "MM",
                                         "capstyle": "flat", "joinstyle": "miter"})
    if expression:
        symbol.symbolLayer(0).setDataDefinedProperty(QgsSymbolLayer.Property.StrokeColor, QgsProperty.fromExpression(expression))
    return symbol


def outline(colour: str, expression: str | None, width_mm: float):
    """A fill symbol that draws only its outline: `colour`, `width_mm`, bound to `expression` when there is one."""
    from qgis.core import QgsFillSymbol, QgsProperty, QgsSymbolLayer
    symbol = QgsFillSymbol.createSimple({"style": "no", "outline_color": colour, "outline_width": str(width_mm),
                                         "outline_width_unit": "MM", "joinstyle": "miter"})
    if expression:
        symbol.symbolLayer(0).setDataDefinedProperty(QgsSymbolLayer.Property.StrokeColor, QgsProperty.fromExpression(expression))
    return symbol


def type_role(T: tokens_io.Tokens, kind: str) -> str:
    """The typography token the furniture text `kind` (legend, credit) is set in: typography.<kind> when the tokens have it,
    else the first type role with a printSize. ValueError when there is none."""
    wanted = f"typography.{kind}"
    roles = T.design("typography")
    if wanted in roles:
        return wanted
    for path, token in roles.items():
        if ext(token).get("printSize"):
            return path
    raise ValueError(f"no type role for the {kind}: give the tokens typography.{kind} (or any type role with a printSize)")


def furniture_format(T: tokens_io.Tokens, project, kind: str):
    """The QgsTextFormat of the furniture text `kind` (type_role): the type role's font and print size, its colour bound to
    the colour's project variable when the project has it, and never a buffer: the text of the legend, the scale bar, the
    credit line and the page number sits on paper, where a halo would only eat the lines of a neighbour."""
    from qgis.core import QgsExpressionContextUtils, QgsPalLayerSettings, QgsProperty
    path = type_role(T, kind)
    fmt = layer_styles.text_format(T, path, halo=False)
    colour = ext(T.flat[path]).get("color")
    match = ALIAS.match(colour) if isinstance(colour, str) else None
    if match and QgsExpressionContextUtils.projectScope(project).hasVariable(variable_name(match.group(1))):
        properties = fmt.dataDefinedProperties()
        properties.setProperty(QgsPalLayerSettings.Property.Color, QgsProperty.fromExpression(f"var('{variable_name(match.group(1))}')"))
        fmt.setDataDefinedProperties(properties)
    return fmt


# ---------------------------------------------------------------- layout, maps, frame

def mm(x: float, y: float):
    from qgis.core import Qgis, QgsLayoutPoint
    return QgsLayoutPoint(x, y, Qgis.LayoutUnit.Millimeters)


def mm_size(width: float, height: float):
    from qgis.core import Qgis, QgsLayoutSize
    return QgsLayoutSize(width, height, Qgis.LayoutUnit.Millimeters)


def place(item, x: float, y: float, width: float | None = None, height: float | None = None) -> None:
    """Move `item` to (x, y) mm on the first page, and resize it when a size is given."""
    item.attemptMove(mm(x, y))
    if width is not None:
        item.attemptResize(mm_size(width, height))


def new_layout(project, name: str, fmt: str, paper: str, *, ground: str | None = None):
    """A new print layout `name` of one page in `fmt` (page_size), added to the project (one of the same name is replaced).
    The page has no fill on `unprinted` paper (the printer's paper is the paper); on `printed` paper the ground colour
    (paper_colour). ValueError for an unknown format or paper."""
    qgis_run.start()
    from qgis.core import QgsPrintLayout
    width, height = page_size(fmt)
    colour, expression = paper_colour(project, paper, ground)
    manager = project.layoutManager()
    old = manager.layoutByName(name)
    if old is not None:
        manager.removeLayout(old)
    layout = QgsPrintLayout(project)
    layout.initializeDefaults()
    layout.setName(name)
    layout.pageCollection().page(0).setPageSize(mm_size(width, height))
    layout.pageCollection().setPageStyleSymbol(qgis_project.fill_symbol(None if paper == "unprinted" else colour, expression))
    manager.addLayout(layout)
    return layout


def add_page(layout) -> float:
    """Append a page of the size of the first to the layout → the y of its top in layout coordinates, mm (an item on it is
    placed at that y plus its place on the page)."""
    from qgis.core import QgsLayoutItemPage
    pages = layout.pageCollection()
    page = QgsLayoutItemPage(layout)
    page.setPageSize(pages.page(0).pageSize())
    pages.addPage(page)
    return pages.page(pages.pageCount() - 1).pos().y()


def fits_page(page: tuple, box_mm: tuple) -> bool:
    """Whether the box (x, y, width, height) lies on the page (width, height), all in mm, give or take FIT_MM."""
    x, y, width, height = box_mm
    return x >= -FIT_MM and y >= -FIT_MM and x + width <= page[0] + FIT_MM and y + height <= page[1] + FIT_MM


def page_mm(layout) -> tuple:
    size = layout.pageCollection().page(0).pageSize()
    return size.width(), size.height()


def rectangle(extent):
    from qgis.core import QgsRectangle
    return extent if isinstance(extent, QgsRectangle) else QgsRectangle(*extent)


def map_item(layout, item_id: str, box: tuple, extent, scale: float, layers, theme: str | None = None):
    """A map item at `box` (x, y, width, height mm) that shows `layers` (kept, not the layer tree) around the centre of
    `extent` at `scale`, in the project CRS, without frame and background. With a `theme` (the name of a map theme of the
    project) the item follows that theme instead: its layers and their styles are the theme's, so a change of the theme in
    the project is a change of the map."""
    from qgis.core import QgsLayoutItemMap
    item = QgsLayoutItemMap(layout)
    item.setId(item_id)
    layout.addLayoutItem(item)
    place(item, *box)
    item.setCrs(layout.project().crs())
    item.setExtent(rectangle(extent))
    item.setScale(scale)
    item.setFrameEnabled(False)
    item.setBackgroundEnabled(False)
    item.setLayers(list(layers))
    item.setKeepLayerSet(True)
    if theme:
        item.setFollowVisibilityPreset(True)
        item.setFollowVisibilityPresetName(theme)
    return item


def add_main_map(layout, extent, scale: float, layers, *, at_mm: tuple | None = None, theme: str | None = None):
    """The main map: `extent` (a QgsRectangle or [xmin, ymin, xmax, ymax] in the project CRS) at 1:`scale`, as large as that
    is on paper, its top-left corner at `at_mm` (centred on the page without it), following the map theme `theme` when one is
    given (map_item). ValueError when it does not fit the page."""
    qgis_run.start()
    extent = rectangle(extent)
    width, height = extent.width() / scale * 1000, extent.height() / scale * 1000
    page_width, page_height = page_mm(layout)
    x, y = at_mm if at_mm is not None else ((page_width - width) / 2, (page_height - height) / 2)
    if not fits_page((page_width, page_height), (x, y, width, height)):
        raise ValueError(f"the map is {width:.1f} x {height:.1f} mm at 1:{scale:g} and does not fit the page of {page_width:g} x "
                         f"{page_height:g} mm at ({x:g}, {y:g}) mm: make the extent smaller or the sheet larger")
    return map_item(layout, "main map", (x, y, width, height), extent, scale, layers, theme)


def add_panel(layout, box_mm: tuple, paper: str, ground: str | None = None):
    """A rectangle of paper (paper_colour) at `box_mm` (x, y, width, height): what is added after it lies on paper, also where
    it lies over the map. On unprinted paper a panel over nothing prints nothing."""
    qgis_run.start()
    from qgis.core import QgsLayoutItemShape
    colour, expression = paper_colour(layout.project(), paper, ground)
    panel = QgsLayoutItemShape(layout)
    panel.setShapeType(QgsLayoutItemShape.Shape.Rectangle)
    panel.setSymbol(qgis_project.fill_symbol(colour, expression))
    panel.setId("panel")
    layout.addLayoutItem(panel)
    place(panel, *box_mm)
    return panel


def inset_layers(project, layers) -> list:
    """Copies of `layers` for an inset, in the hidden layer tree group `inset`: their symbols in nominal size (reference scale
    −1), where the originals are scaled for the main map, and without labels. Each copy keeps kanevas/layer and is marked
    kanevas/inset."""
    root = project.layerTreeRoot()
    group = root.findGroup("inset")
    if group is None:
        group = root.addGroup("inset")
        group.setItemVisibilityChecked(False)
    copies = []
    for layer in layers:
        copy = layer.clone()
        copy.setName(f"{layer.name()} (inset)")
        copy.setCustomProperty("kanevas/layer", layer.customProperty("kanevas/layer") or layer.name())
        copy.setCustomProperty("kanevas/inset", True)
        if copy.renderer() is not None:
            copy.renderer().setReferenceScale(-1)
        copy.setLabelsEnabled(False)                 # the names of the main map would cover a small inset
        project.addMapLayer(copy, False)
        group.addLayer(copy)
        copies.append(copy)
    return copies


def add_inset(layout, box_mm: tuple, extent, scale: float, layers, frame_role: str):
    """The inset: a map item at `box_mm` (x, y, width, height) that shows copies of `layers` (inset_layers) around the centre
    of `extent` at 1:`scale`, clipped by a polygon of the box (the clip source, which QGIS does not draw) and framed by a
    second polygon on top of both, in the colour of the token `frame_role` (its project variable, bound). ValueError when the
    project does not have that colour."""
    qgis_run.start()
    from qgis.core import QgsLayoutItemPolygon
    from qgis.PyQt.QtCore import QPointF
    from qgis.PyQt.QtGui import QPolygonF
    project = layout.project()
    colour, expression = qgis_project.project_colour(project, variable_name(frame_role), "the inset frame colour")
    item = map_item(layout, "inset", box_mm, extent, scale, inset_layers(project, layers))
    x, y, width, height = box_mm
    corners = QPolygonF([QPointF(x, y), QPointF(x + width, y), QPointF(x + width, y + height), QPointF(x, y + height)])
    clip = QgsLayoutItemPolygon(corners, layout)
    clip.setId("inset clip")
    clip.setSymbol(qgis_project.fill_symbol(None))
    layout.addLayoutItem(clip)
    clipping = item.itemClippingSettings()
    clipping.setEnabled(True)
    clipping.setSourceItem(clip)
    frame = QgsLayoutItemPolygon(corners, layout)
    frame.setId("inset frame")
    frame.setSymbol(outline(colour, expression, FRAME_MM))
    layout.addLayoutItem(frame)
    frame.setZValue(max(item.zValue(), clip.zValue()) + 1)
    return item


# ---------------------------------------------------------------- atlas: a series of sheets

PAGE_NUMBER_MM = (20.0, 4.0)    # the page number "n / total" above the map's right edge: width, height
OVERVIEW_MARGIN = 1.08          # the overview shows the whole grid and this much more around it
NEIGHBOUR_FIELDS = ("n_north", "n_east", "n_south", "n_west")    # of the layer `sheets`: the page of the sheet on that side


def grid_cells(extent, sheet_map_mm: tuple, scale: float, overlap_mm: float) -> tuple:
    """(columns, rows, cells) of the grid of sheets that covers `extent` (xmin, ymin, xmax, ymax): a sheet's map is
    `sheet_map_mm` (width, height) on paper at 1:`scale`, neighbours overlap by `overlap_mm` on paper. A cell is (xmin, ymin,
    xmax, ymax) in the units of the extent; the cells run along the rows, from the top left. The grid has the fewest sheets that
    cover the extent and is centred on it. ValueError for an empty extent, a sheet of no size, or an overlap that is negative
    or leaves no step (as large as the sheet)."""
    xmin, ymin, xmax, ymax = (float(value) for value in extent)
    width, height = (float(value) * scale / 1000 for value in sheet_map_mm)
    overlap = float(overlap_mm) * scale / 1000
    if not (xmin < xmax and ymin < ymax):
        raise ValueError(f"the extent {tuple(extent)} is empty: give xmin, ymin, xmax, ymax with min below max")
    if width <= 0 or height <= 0 or scale <= 0:
        raise ValueError(f"a sheet of {sheet_map_mm[0]:g} x {sheet_map_mm[1]:g} mm at 1:{scale:g} has no size")
    if overlap < 0 or overlap >= min(width, height):
        raise ValueError(f"the overlap of {overlap_mm:g} mm leaves no step on a sheet of {sheet_map_mm[0]:g} x {sheet_map_mm[1]:g} mm: "
                         f"give an overlap of at least 0 and less than the sheet")
    step_x, step_y = width - overlap, height - overlap
    columns = max(1, math.ceil((xmax - xmin - overlap) / step_x - 1e-9))
    rows = max(1, math.ceil((ymax - ymin - overlap) / step_y - 1e-9))
    left = xmin - ((columns - 1) * step_x + width - (xmax - xmin)) / 2
    top = ymax + ((rows - 1) * step_y + height - (ymax - ymin)) / 2
    cells = [(left + column * step_x, top - row * step_y - height, left + column * step_x + width, top - row * step_y)
             for row in range(rows) for column in range(columns)]
    return columns, rows, cells


def neighbours(page: int, columns: int, rows: int) -> dict:
    """{"n_north": page, "n_east": …, "n_south": …, "n_west": …} of the sheets around sheet `page` (1 … columns × rows, along the
    rows from the top left); None where the grid ends."""
    row, column = divmod(page - 1, columns)
    return {"n_north": page - columns if row > 0 else None, "n_east": page + 1 if column < columns - 1 else None,
            "n_south": page + columns if row < rows - 1 else None, "n_west": page - 1 if column > 0 else None}


def atlas_grid(extent, sheet_map_mm: tuple, scale: float, overlap_mm: float, crs, path: str):
    """The grid of sheets (grid_cells) as the layer `sheets` of the GeoPackage `path` (a file of that name is replaced), in
    `crs`, with the field `page` (1 … n, along the rows from the top left) and the pages of its neighbours, `n_north`, `n_east`,
    `n_south` and `n_west` (NULL where the grid ends: see neighbours). The layer carries kanevas/layer = sheets, the id a message
    names it by. ValueError as grid_cells; RuntimeError when the file cannot be written."""
    qgis_run.start()
    from qgis.core import (QgsCoordinateTransformContext, QgsFeature, QgsField, QgsGeometry, QgsRectangle, QgsVectorFileWriter,
                           QgsVectorLayer)
    from qgis.PyQt.QtCore import QMetaType
    area = rectangle(extent)
    columns, rows, cells = grid_cells((area.xMinimum(), area.yMinimum(), area.xMaximum(), area.yMaximum()), sheet_map_mm, scale,
                                      overlap_mm)
    memory = QgsVectorLayer("Polygon", "sheets", "memory")
    memory.setCrs(crs)
    memory.dataProvider().addAttributes([QgsField(name, QMetaType.Type.Int) for name in ("page", *NEIGHBOUR_FIELDS)])
    memory.updateFields()
    features = []
    for page, cell in enumerate(cells, 1):
        feature = QgsFeature(memory.fields())
        feature["page"] = page
        for name, value in neighbours(page, columns, rows).items():
            feature[name] = value
        feature.setGeometry(QgsGeometry.fromRect(QgsRectangle(*cell)))
        features.append(feature)
    memory.dataProvider().addFeatures(features)
    if os.path.exists(path):
        os.remove(path)
    options = QgsVectorFileWriter.SaveVectorOptions()
    options.driverName = "GPKG"
    options.layerName = "sheets"
    options.fileEncoding = "UTF-8"
    error, message, _, _ = QgsVectorFileWriter.writeAsVectorFormatV3(memory, path, QgsCoordinateTransformContext(), options)
    if error != QgsVectorFileWriter.WriterError.NoError:
        raise RuntimeError(f"cannot write the sheet grid {path}: {message}")
    layer = QgsVectorLayer(f"{path}|layername=sheets", "sheets", "ogr")
    layer.setCustomProperty("kanevas/layer", "sheets")
    return layer


def add_page_number(layout, box_mm: tuple, text=None):
    """The label `[% @atlas_featurenumber %] / [% @atlas_totalfeatures %]` in `box_mm` (x, y, width, height), right-aligned, in
    the text format `text` (QGIS's default without). ValueError when the box leaves the page."""
    from qgis.core import QgsLayoutItemLabel
    from qgis.PyQt.QtCore import Qt
    x, y, width, height = box_mm
    page_width, page_height = page_mm(layout)
    if not fits_page((page_width, page_height), box_mm):
        raise ValueError(f"the page number does not fit the page of {page_width:g} x {page_height:g} mm at ({x:g}, {y:g}) mm, "
                         f"{width:g} x {height:g} mm")
    label = QgsLayoutItemLabel(layout)
    label.setId("page number")
    label.setText("[% @atlas_featurenumber %] / [% @atlas_totalfeatures %]")
    if text is not None:
        label.setTextFormat(text)
    label.setMarginX(0)
    label.setMarginY(0)
    label.setHAlign(Qt.AlignmentFlag.AlignRight)
    label.setVAlign(Qt.AlignmentFlag.AlignBottom)
    layout.addLayoutItem(label)
    place(label, *box_mm)
    return label


def enable_atlas(layout, map_item, coverage, overview_box_mm: tuple | None = None, *, frame_role: str = "role.text.primary",
                 page_box_mm: tuple | None = None, text=None) -> None:
    """Turn the layout into an atlas over the layer `coverage` (atlas_grid): one page per feature, in the order of its `page`.
    `map_item` shows each sheet at its fixed scale, centred on the sheet; the layer joins the project (not its layer tree) so
    the qgz keeps it. The page number (add_page_number) goes to `page_box_mm` (x, y, width, height), by default right above the
    right edge of the map, in the text format `text`. With `overview_box_mm` the layout gets an overview in that box: an inset
    (add_inset, of copies of the map's layers, framed in the colour of `frame_role`) of the whole coverage at a round scale,
    with the current sheet outlined in the same colour. ValueError when the page number or the overview does not fit."""
    qgis_run.start()
    from qgis.core import QgsLayoutItemMap, QgsLayoutItemMapOverview
    project = layout.project()
    if project.mapLayer(coverage.id()) is None:
        project.addMapLayer(coverage, False)
    if page_box_mm is None:
        position, size = map_item.positionWithUnits(), map_item.sizeWithUnits()
        page_box_mm = (position.x() + size.width() - PAGE_NUMBER_MM[0], position.y() - PAGE_NUMBER_MM[1] - 1, *PAGE_NUMBER_MM)
    add_page_number(layout, page_box_mm, text)
    if overview_box_mm is not None:
        area = coverage.extent()
        _, _, box_width, box_height = overview_box_mm
        scale = nice(max(area.width() / box_width, area.height() / box_height) * 1000 * OVERVIEW_MARGIN, up=True)
        overview = add_inset(layout, overview_box_mm, area, scale, map_item.layers(), frame_role)
        colour, expression = qgis_project.project_colour(project, variable_name(frame_role), "the overview colour")
        link = QgsLayoutItemMapOverview("current sheet", overview)
        link.setLinkedMap(map_item)
        link.setFrameSymbol(outline(colour, expression, FRAME_MM * 2))
        overview.overviews().addOverview(link)
    atlas = layout.atlas()
    atlas.setCoverageLayer(coverage)
    atlas.setSortFeatures(True)
    atlas.setSortExpression('"page"')
    atlas.setSortAscending(True)
    atlas.setHideCoverage(False)
    atlas.setEnabled(True)
    map_item.setAtlasDriven(True)
    map_item.setAtlasScalingMode(QgsLayoutItemMap.AtlasScalingMode.Fixed)


# ---------------------------------------------------------------- scale bar

def configure_scale_bar(bar, map_item, length_mm: float, colour: str, expression: str | None, text, decimal: str = ".") -> None:
    """A single-box scale bar of the round length (nice) at most `length_mm` long at the map's scale, in m or km, its box,
    line and numbers in `colour` (bound to `expression`), the numbers in the text format `text` (QGIS's default without),
    written with the decimal mark `decimal` and no thousands separator, whatever the machine's locale."""
    from qgis.core import Qgis, QgsBasicNumericFormat
    ground = nice(length_mm / 1000 * map_item.scale(), up=False)
    kilometres = ground >= 1000
    length = ground / 1000 if kilometres else ground
    lead = round(length / 10 ** math.floor(math.log10(length)), 6)
    segments = SEGMENTS[lead]
    bar.setLinkedMap(map_item)
    bar.setStyle("Single Box")
    bar.setUnits(Qgis.DistanceUnit.Kilometers if kilometres else Qgis.DistanceUnit.Meters)
    bar.setUnitLabel(" km" if kilometres else " m")               # QGIS writes it right after the last number: 1 km, not 1km
    bar.setSegmentSizeMode(Qgis.ScaleBarSegmentSizeMode.Fixed)
    bar.setNumberOfSegmentsLeft(0)
    bar.setNumberOfSegments(segments)
    bar.setUnitsPerSegment(length / segments)
    bar.setHeight(BAR_HEIGHT_MM)
    bar.setFillSymbol(qgis_project.fill_symbol(colour, expression))
    bar.setAlternateFillSymbol(qgis_project.fill_symbol(None))
    bar.setLineSymbol(stroke(colour, expression, 0.2))
    bar.setDivisionLineSymbol(stroke(colour, expression, 0.2))
    bar.setSubdivisionLineSymbol(stroke(colour, expression, 0.2))
    if text is not None:
        bar.setTextFormat(text)
    numbers = QgsBasicNumericFormat()
    numbers.setShowThousandsSeparator(False)
    numbers.setDecimalSeparator(decimal)
    bar.setNumericFormat(numbers)
    bar.setBackgroundEnabled(False)
    bar.setFrameEnabled(False)
    bar.refresh()


def ink_box(project, map_item, length_mm: float, colour: str, expression: str | None, text, decimal: str = ".") -> tuple:
    """(left, top, right, bottom) in mm of what a scale bar configured so draws, measured from its item's top-left corner:
    a copy is rendered alone (a layout of no page, a map item of the same scale and nothing else) at INK_DPI and the box of
    its pixels that are not transparent is read. RuntimeError when it draws nothing."""
    from qgis.core import QgsLayout, QgsLayoutExporter, QgsLayoutItemMap, QgsLayoutItemScaleBar
    from qgis.PyQt.QtCore import QSize
    scratch = QgsLayout(project)
    twin = QgsLayoutItemMap(scratch)
    scratch.addLayoutItem(twin)
    place(twin, 0, 0, 10, 10)
    twin.setCrs(map_item.crs())
    twin.setExtent(map_item.extent())
    twin.setScale(map_item.scale())
    twin.setVisibility(False)
    bar = QgsLayoutItemScaleBar(scratch)
    scratch.addLayoutItem(bar)
    place(bar, 20, 20)
    configure_scale_bar(bar, twin, length_mm, colour, expression, text, decimal)
    region = bar.sceneBoundingRect()
    image = QgsLayoutExporter(scratch).renderRegionToImage(region, QSize(), INK_DPI)
    columns, rows = [], []
    for column in range(image.width()):
        for row in range(image.height()):
            if image.pixelColor(column, row).alpha() > 0:
                columns.append(column)
                rows.append(row)
    if not columns:
        raise RuntimeError("the scale bar draws nothing")
    per_pixel = region.width() / image.width()
    return (min(columns) * per_pixel, min(rows) * per_pixel, (max(columns) + 1) * per_pixel, (max(rows) + 1) * per_pixel)


def add_scale_bar(layout, map_item, length_mm: float, role: str, *, at_mm: tuple, text=None, decimal: str = "."):
    """A scale bar for `map_item` (configure_scale_bar: a round length of at most `length_mm`), in the colour of the token
    `role`, placed by its ink: the top-left corner of what it draws (the first number, the box) lands at `at_mm`, not the
    corner of QGIS's larger item. `text` is the QgsTextFormat of its numbers (furniture_format), `decimal` their decimal
    mark ("," for a German sheet). ValueError when the project does not have the colour."""
    qgis_run.start()
    from qgis.core import QgsLayoutItemScaleBar
    project = layout.project()
    colour, expression = qgis_project.project_colour(project, variable_name(role), "the scale bar colour")
    left, top, _, _ = ink_box(project, map_item, length_mm, colour, expression, text, decimal)
    bar = QgsLayoutItemScaleBar(layout)
    bar.setId("scale bar")
    layout.addLayoutItem(bar)
    configure_scale_bar(bar, map_item, length_mm, colour, expression, text, decimal)
    place(bar, at_mm[0] - left, at_mm[1] - top)
    return bar


# ---------------------------------------------------------------- legend from what is drawn

class Entry(tuple):
    """A legend entry: the pair (content class, legend text), which also carries what add_legend draws its patch from:
    `symbol` (a copy of the rule's symbol; None for a label class) and `label` (the text format of a label class's labels,
    which its type specimen LABEL_SAMPLE is set in; else None). A label class shows no data value: no name of the map stands
    in the legend for it."""
    def __new__(cls, content_class: str, text: str, symbol=None, label=None):
        entry = super().__new__(cls, (content_class, text))
        entry.symbol, entry.label = symbol, label
        return entry


def label_format(layer):
    """A copy of the text format of the layer's labels with the colour bindings of its label settings: the text colour and the
    buffer colour live in the settings' data-defined properties (var('tok_…'), E1), not in the format, so a bare
    settings.format() would keep the static colours."""
    from qgis.core import QgsPalLayerSettings, QgsTextFormat
    settings = layer.labeling().settings()
    fmt = QgsTextFormat(settings.format())
    bound = fmt.dataDefinedProperties()
    for key in (QgsPalLayerSettings.Property.Color, QgsPalLayerSettings.Property.BufferColor):
        if settings.dataDefinedProperties().isActive(key):
            bound.setProperty(key, settings.dataDefinedProperties().property(key))
    fmt.setDataDefinedProperties(bound)
    return fmt


def legend_entries(project, map_item, extent=None) -> list:
    """[Entry(content class, legend text)] of the classes `map_item` draws (inside `extent` when one is given, a QgsRectangle
    in the map's CRS, instead of the map's own: the classes of every sheet of an atlas): for each layer it draws (bottom first), each
    active rule of its rule-based renderer that holds at the map's scale and takes a feature that lies in the map's extent
    (the else rule: a feature no other rule takes). A rule of a label class (its symbol draws nothing) counts only when the
    layer's labels are on. A class drawn by two rules (its own and the else rule) is listed once.
    KeyError for a drawn rule without a content class (its description) or without a legend text (its label)."""
    qgis_run.start()
    from qgis.core import (Qgis, QgsCoordinateTransform, QgsExpression, QgsFeatureRequest, QgsRuleBasedRenderer,
                           QgsVectorLayer)
    extent, crs, scale = extent or map_item.extent(), map_item.crs(), map_item.scale()
    entries, seen = [], set()
    for layer in reversed(map_item.layersToRender()):
        renderer = layer.renderer() if isinstance(layer, QgsVectorLayer) else None
        if not isinstance(renderer, QgsRuleBasedRenderer):
            continue
        name = qgis_run.layer_id(layer)
        area = extent if layer.crs() == crs else QgsCoordinateTransform(crs, layer.crs(), project).transformBoundingBox(extent)
        rules = [rule for rule in renderer.rootRule().children() if rule.active()]
        for rule in rules:
            label_only = layer_styles.is_label_only(rule.symbol())
            if not rule.isScaleOK(scale) or (label_only and not (layer.labelsEnabled() and layer.labeling() is not None)):
                continue
            request = QgsFeatureRequest(QgsExpression(qgis_project.rule_filter(rules, rule)))
            request.setFilterRect(area)
            request.setFlags(Qgis.FeatureRequestFlag.ExactIntersect)
            if next(iter(layer.getFeatures(request)), None) is None:
                continue
            content_class, text = rule.description(), rule.label()
            if not content_class:
                raise KeyError(f"layer {name}: the rule {text or rule.filterExpression()!r} is drawn but names no content class")
            if not text:
                raise KeyError(f"layer {name}: class {content_class} is drawn but has no legend text "
                               f"(content.{content_class}.legend of the tokens)")
            if content_class in seen:
                continue
            seen.add(content_class)
            if label_only:
                entries.append(Entry(content_class, text, label=label_format(layer)))
            else:
                entries.append(Entry(content_class, text, symbol=rule.symbol().clone()))
    return entries


def legend_order(T: tokens_io.Tokens, entries: list) -> list:
    """`entries` in the order of the catalogue: the `order` of the symbol each content class names (classes without one last,
    in the order given)."""
    groups = {".".join(path): group for path, group in tokens_io.groups_with(T.data, "symbol")}
    content = ext(T.data).get("content", {})

    def order(entry):
        alias = content.get(entry[0], {}).get("symbol") if isinstance(content.get(entry[0]), dict) else None
        match = ALIAS.match(alias) if isinstance(alias, str) else None
        symbol = ext(groups.get(match.group(1), {})).get("symbol", {}) if match else {}
        value = symbol.get("order") if isinstance(symbol, dict) else None
        return (0, value) if tokens_io.is_number(value) else (1, 0)
    return sorted(entries, key=order)


def text_item(layout, text: str, fmt):
    """A label item of `text` in the text format `fmt`, without margins, sized to its text (not added to the layout yet)."""
    from qgis.core import QgsLayoutItemLabel
    item = QgsLayoutItemLabel(layout)
    item.setText(text)
    item.setTextFormat(fmt)
    item.setMarginX(0)
    item.setMarginY(0)
    item.adjustSizeToText()
    return item


def item_mm(item) -> tuple:
    size = item.sizeWithUnits()
    return size.width(), size.height()


def patch_item(layout, entry: Entry, x: float, y: float, width: float, height: float):
    """The patch of an entry in the box (x, y, width, height) mm: a rectangle of an area symbol, a line through the middle
    of a line symbol, a marker in the middle of a marker symbol (not added to the layout yet)."""
    from qgis.core import (QgsFillSymbol, QgsLayoutItem, QgsLayoutItemMarker, QgsLayoutItemPolyline, QgsLayoutItemShape,
                           QgsLineSymbol)
    from qgis.PyQt.QtCore import QPointF
    from qgis.PyQt.QtGui import QPolygonF
    symbol = entry.symbol.clone()
    if isinstance(symbol, QgsFillSymbol):
        item = QgsLayoutItemShape(layout)
        item.setShapeType(QgsLayoutItemShape.Shape.Rectangle)
        item.setSymbol(symbol)
        place(item, x, y, width, height)
    elif isinstance(symbol, QgsLineSymbol):
        item = QgsLayoutItemPolyline(QPolygonF([QPointF(x, y + height / 2), QPointF(x + width, y + height / 2)]), layout)
        item.setSymbol(symbol)
    else:
        item = QgsLayoutItemMarker(layout)
        item.setSymbol(symbol)
        item.setReferencePoint(QgsLayoutItem.ReferencePoint.Middle)
        item.attemptMove(mm(x + width / 2, y + height / 2), useReferencePoint=True)
    return item


def legend_columns(rows: list, height: float, width: float) -> tuple:
    """(entries per column, needed width, needed height) of the fewest columns, filled top to bottom, that fit `width` ×
    `height`. `rows` is [(patch column width, text width, row height)] in order. When none fit, the entries per column are
    None and the sizes those of the fewest columns that fit the height (the width is short), or of one row (the height is)."""
    count = len(rows)
    sizes = []
    for columns in range(1, count + 1):
        per = math.ceil(count / columns)
        chunks = [rows[i:i + per] for i in range(0, count, per)]
        need_width = sum(max(r[0] for r in chunk) + PATCH_GAP_MM + max(r[1] for r in chunk) for chunk in chunks)
        need_width += COLUMN_GAP_MM * (len(chunks) - 1)
        need_height = max(sum(r[2] for r in chunk) + ROW_GAP_MM * (len(chunk) - 1) for chunk in chunks)
        if need_height <= height + FIT_MM and need_width <= width + FIT_MM:
            return per, need_width, need_height
        sizes.append((need_width, need_height))
    low_enough = [size for size in sizes if size[1] <= height + FIT_MM]
    return (None, *(low_enough[0] if low_enough else sizes[-1]))


def add_legend(layout, entries: list, box_mm: tuple, T: tokens_io.Tokens) -> None:
    """The legend as layout items, a patch and a text per entry, in the catalogue's order (legend_order), in as few columns
    as fit `box_mm` (x, y, width, height), filled top to bottom. The text is set in the type role of the legend (type_role).
    The patch of a label class is a type specimen: LABEL_SAMPLE in the style of its labels (font, size, colour, and the halo
    when the labels have one), never a name from the data. RuntimeError with what is missing when the entries do not fit;
    nothing is added then."""
    qgis_run.start()
    if not entries:
        return
    place_legend(layout, legend_order(T, entries), box_mm, furniture_format(T, layout.project(), "legend"))


def place_legend(layout, ordered: list, box_mm: tuple, fmt) -> None:
    """The work of add_legend for entries already in their order, the texts in the text format `fmt`. Each text has the id
    `legend: <class>`, each patch or type specimen `legend patch: <class>`, and the layout keeps the box and the classes in
    their order as JSON in its custom property LEGEND_PROPERTY: so a legend can be laid out again in the same place with
    fewer entries (tutorial.py does, for a picture without a layer)."""
    x, y, width, height = box_mm
    texts = [text_item(layout, entry[1], fmt) for entry in ordered]
    samples = [None if entry.label is None else text_item(layout, LABEL_SAMPLE, entry.label) for entry in ordered]
    rows = []
    for text, sample in zip(texts, samples):
        patch_width, patch_height = item_mm(sample) if sample is not None else PATCH_MM
        rows.append((max(PATCH_MM[0], patch_width), item_mm(text)[0], max(PATCH_MM[1], patch_height, item_mm(text)[1])))
    per, need_width, need_height = legend_columns(rows, height, width)
    if per is None:
        short = [f"{need_width - width:.1f} mm in width"] if need_width > width + FIT_MM else []
        short += [f"{need_height - height:.1f} mm in height"] if need_height > height + FIT_MM else []
        raise RuntimeError(f"the legend does not fit: {len(ordered)} entries need {need_width:.1f} x {need_height:.1f} mm, "
                           f"the box is {width:.1f} x {height:.1f} mm ({' and '.join(short)} short)")
    left = x
    for start in range(0, len(ordered), per):
        chunk = range(start, min(start + per, len(ordered)))
        patch_column = max(rows[i][0] for i in chunk)
        top = y
        for i in chunk:
            row_height = rows[i][2]
            if samples[i] is not None:
                patch = samples[i]
                place(patch, left, top + (row_height - item_mm(patch)[1]) / 2)
            else:
                patch = patch_item(layout, ordered[i], left, top + (row_height - PATCH_MM[1]) / 2, *PATCH_MM)
            patch.setId(f"legend patch: {ordered[i][0]}")
            layout.addLayoutItem(patch)
            texts[i].setId(f"legend: {ordered[i][0]}")
            place(texts[i], left + patch_column + PATCH_GAP_MM, top + (row_height - item_mm(texts[i])[1]) / 2)
            layout.addLayoutItem(texts[i])
            top += row_height + ROW_GAP_MM
        left += patch_column + PATCH_GAP_MM + max(rows[i][1] for i in chunk) + COLUMN_GAP_MM
    layout.setCustomProperty(LEGEND_PROPERTY, json.dumps({"box": list(box_mm), "classes": [entry[0] for entry in ordered]}))


def add_credit(layout, text: str, box_mm: tuple, T: tokens_io.Tokens):
    """The credit line: `text` as it is, set in the type role of the credit (type_role), at the bottom left of `box_mm`
    (x, y, width, height). RuntimeError when it does not fit the box; nothing is added then."""
    qgis_run.start()
    x, y, width, height = box_mm
    item = text_item(layout, text, furniture_format(T, layout.project(), "credit"))
    need_width, need_height = item_mm(item)
    if need_width > width + FIT_MM or need_height > height + FIT_MM:
        raise RuntimeError(f"the credit line does not fit: it needs {need_width:.1f} x {need_height:.1f} mm, "
                           f"the box is {width:.1f} x {height:.1f} mm")
    item.setId("credit")
    place(item, x, y + height - need_height)
    layout.addLayoutItem(item)
    return item
