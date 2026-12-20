#!/usr/bin/env python3
"""The grid of a printed map and its name index: square cells over the map, letters across (A, B, … Z, AA …) and numbers
down (1, 2, …) in the margin, and an index of the names of the features with their cells ("Am Quellsee  B3, C3"), sorted
by DIN 5007-1, that flows in columns over as many pages as it needs.

Needs: QGIS's Python (PyQGIS) for index_entries, add_grid, add_index and placed_labels; qgis_run.start() runs before
qgis.core is imported here. Grid, grid_for, column_label, cell_id, cells_for_bbox, sort_key, summary, unlabelled and
unlabelled_line need nothing. This module is a library: the project templates call it (town-plan and atlas, stage 4), they do
not run it.

    import grid_index
    grid = grid_index.grid_for((400000, 5800000, 406000, 5804000), (240, 160), 40)    # Grid(extent, 6, 4, 40): 6 x 4 cells
    grid_index.cell_id(2, 3)                                                           # "C4": column C, row 4 (both from 0 here)
    grid_index.cells_for_bbox((400050, 5803050, 400060, 5803060), grid)               # [(0, 0)]: A1, the top-left cell
    entries, unnamed = grid_index.index_entries([(streets, "name"), (places, "name")], grid, crs=project.crs())
    grid_index.summary(entries, unnamed)                       # "37 names (1 feature without a name)": the log line
    grid_index.add_grid(layout, main, grid, fmt, "#555555", "var('tok_role_text_secondary')", 0.2, 5)
    pages = grid_index.add_index(layout, entries, (10, 230, 277, 180), fmt, columns=3, title="Streets")   # 2: one page added
    layout.customProperty(grid_index.INDEX_PROPERTY)          # the record of the index: its sources, box, columns, grid, pages
    found = grid_index.unlabelled(entries, grid_index.placed_labels(main, 150))    # [("Öhrchenstraße", "streets")]
    grid_index.unlabelled_line(found)                         # "not labelled on the map: Öhrchenstraße (streets)", None for []

The cells fill the map frame exactly: grid_for takes as many cells as fit best (rounded, half a cell up), so a cell is
about `cell_mm` and nearly square. Rows count from the top, columns from the left; a point on the line between two cells
belongs to the cell to its right or below it, the last column and row keep the right and bottom edge of the extent. A line
or an area is in every cell it has length or area in, so a street that only touches a cell is not listed there. The grid
is drawn as layout items (polylines and text items), not as QGIS's map grid: every line and every label is an item of its
own, placed in mm.

The index takes the features of the layers that lie in the grid's extent, merges equal names (the cells of all their
features, sorted by column, then row) and sorts the names by DIN 5007-1 (sort_key: case folded, accents dropped, ä as a,
ö as o, ü as u, ß as ss; the text itself breaks a tie). A feature without a name is counted, not listed. add_index sets
the index in columns, a name on the left and its cells on the right; cells that do not fit beside the name go on lines of
their own below it. Nothing is ever cut off: a name wider than a column is a RuntimeError with the name and the missing mm.
Grid labels and index text sit on paper, so they never get a buffer, whatever the text format says (E3).

index_entries returns an IndexEntries: a list of the entries that also knows where they came from (the layers and their name
fields, the grid, the features of each name). add_index keeps that as JSON in the layout's custom property INDEX_PROPERTY, so
the index can be set again from its sources (tutorial.py does, for a picture without a private layer); a plain list (the
atlas's register, put together from the entries of each sheet) or the entries of one page (`prefix`) leave no record. The
same features tell which names the map leaves without a label: placed_labels renders the map item once and collects the
labels the labeling engine placed, unlabelled compares them with the index by layer and feature id (not by text: a label
expression may shape the text).

For a Ruby reader: `class Grid(NamedTuple)` is a Struct with typed, read-only members that still compares equal to a tuple;
`class IndexEntries(list)` is a subclass of Array with a few attr_accessors, still equal to an Array of the same entries;
`divmod(a, b)` is `a.divmod(b)`; `sorted(xs, key=f)` is `xs.sort_by(&f)`; `found.setdefault(k, set())` is
`found[k] ||= Set.new`; a keyword-only argument (after `*`) is a Ruby keyword argument; `math.floor`/`math.ceil` are
`Float#floor`/`Float#ceil`.
"""
import json
import math
import os
import sys
import unicodedata
from typing import NamedTuple

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import layout_kit  # noqa: E402
import qgis_run  # noqa: E402

INDEX_COLUMN_GAP_MM = 4.0       # between two columns of the index
INDEX_CELL_GAP_MM = 2.0         # at least between a name and its cells on the same line
INDEX_ROW_GAP_MM = 0.5          # between two lines of the index
INDEX_TITLE_GAP_MM = 2.0        # below the title of the index
FIT_MM = layout_kit.FIT_MM      # what may stick out and still count as fitting (rounding)
INDEX_PROPERTY = "kanevas/index"   # the layout's custom property with the record of its index (add_index)


class Grid(NamedTuple):
    extent: tuple               # (xmin, ymin, xmax, ymax) in map coordinates
    columns: int
    rows: int
    cell_mm: float              # the cell size asked for; the cells are the map's width / columns by its height / rows


class IndexEntry(NamedTuple):
    name: str
    cells: tuple                # ("B3", "C3"), or with a page in front ("12 B3")


class IndexEntries(list):
    """The entries of an index (IndexEntry, in their order) and where they came from: `sources` [(kanevas layer id, name
    field)] in the order index_entries took them, `grid` the Grid, `prefix` the page in front of each cell (None for none),
    `features` {name: {(QGIS layer id, feature id)}} and `layer_ids` {QGIS layer id: kanevas layer id}. It is a list: it
    compares equal to a list of the same entries, and code that takes a list takes it."""

    def __init__(self, entries=(), *, sources=(), grid: Grid | None = None, prefix=None, features: dict | None = None,
                 layer_ids: dict | None = None):
        super().__init__(entries)
        self.sources = [tuple(source) for source in sources]
        self.grid = grid
        self.prefix = prefix
        self.features = {} if features is None else features
        self.layer_ids = {} if layer_ids is None else layer_ids


# ---------------------------------------------------------------- the grid (no QGIS)

def grid_for(extent: tuple, map_mm: tuple, cell_mm: float) -> Grid:
    """The grid of a map that shows `extent` (xmin, ymin, xmax, ymax) on `map_mm` (width, height): as many cells of about
    `cell_mm` as fit best, at least one each way. Half a cell rounds up (4.5 cells are 5), not to the even number as Python's
    round does: 180 mm in cells of 40 mm are 5 rows of 36 mm, nearer the square than 4 of 45 mm. ValueError when cell_mm is
    not positive."""
    if not cell_mm > 0:
        raise ValueError(f"a grid cell of {cell_mm} mm: give a size above 0")
    columns, rows = (max(1, math.floor(size / cell_mm + 0.5)) for size in map_mm)
    return Grid(tuple(float(v) for v in extent), columns, rows, cell_mm)


def column_label(i: int) -> str:
    """The letters of column `i` (from 0): A … Z, AA … AZ, BA … ZZ, AAA …. ValueError below 0."""
    if i < 0:
        raise ValueError(f"no column {i}: columns count from 0")
    label, i = "", i + 1
    while i:
        i, rest = divmod(i - 1, 26)
        label = chr(ord("A") + rest) + label
    return label


def cell_id(col: int, row: int) -> str:
    """The name of a cell on paper, its column and row counted from 0: cell_id(2, 3) is "C4"."""
    return f"{column_label(col)}{row + 1}"


def span(low: float, high: float, size: float, count: int) -> range:
    """The cells along one axis that the stretch low … high (measured from the grid's start) covers: an end on a cell line
    does not reach into the next cell, a point on one lies in the cell after it; cut to 0 … count - 1."""
    first = math.floor(low / size)
    last = max(first, math.ceil(high / size) - 1)
    return range(min(max(first, 0), count - 1), min(max(last, 0), count - 1) + 1)


def cells_for_bbox(bbox: tuple, grid: Grid) -> list:
    """The cells (column, row), both from 0 and the row from the top, that the box (xmin, ymin, xmax, ymax) in map
    coordinates covers, sorted by column, then row; [] when it lies outside the grid's extent."""
    xmin, ymin, xmax, ymax = grid.extent
    left, bottom, right, top = bbox
    if right < xmin or left > xmax or top < ymin or bottom > ymax:
        return []
    width, height = (xmax - xmin) / grid.columns, (ymax - ymin) / grid.rows
    columns = span(left - xmin, right - xmin, width, grid.columns)
    rows = span(ymax - top, ymax - bottom, height, grid.rows)
    return [(col, row) for col in columns for row in rows]


def cell_extent(col: int, row: int, grid: Grid) -> tuple:
    """(xmin, ymin, xmax, ymax) of a cell in map coordinates."""
    xmin, ymin, xmax, ymax = grid.extent
    width, height = (xmax - xmin) / grid.columns, (ymax - ymin) / grid.rows
    return xmin + col * width, ymax - (row + 1) * height, xmin + (col + 1) * width, ymax - row * height


def sort_key(name: str) -> tuple:
    """The key that sorts names by DIN 5007-1: case folded (ß is ss), accents dropped (ä is a, ö is o, ü is u, é is e), and
    the name itself to break a tie."""
    folded = unicodedata.normalize("NFD", name.casefold())
    return "".join(c for c in folded if not unicodedata.combining(c)), name


def summary(entries: list, unnamed: int) -> str:
    """The log line of an index: "37 names", and "(1 feature without a name)" after it when there are such features."""
    text = f"{len(entries)} name{'' if len(entries) == 1 else 's'}"
    if unnamed:
        text += f" ({unnamed} feature{'' if unnamed == 1 else 's'} without a name)"
    return text


def unlabelled(entries: IndexEntries, placed: set) -> list:
    """[(name, kanevas layer id)] of the names of the index the map leaves without a label: a name counts once per layer it
    is in, and is labelled there when one of its features in that layer is in `placed` ({(QGIS layer id, feature id)}, see
    placed_labels). In the order of the index, the layers of a name in the order of `entries.layer_ids`."""
    order = {layer: i for i, layer in enumerate(entries.layer_ids)}
    found = []
    for entry in entries:
        features = entries.features.get(entry.name, set())
        for layer in sorted({layer for layer, _ in features}, key=lambda layer: (order.get(layer, len(order)), layer)):
            if not any((layer, fid) in placed for other, fid in features if other == layer):
                found.append((entry.name, entries.layer_ids.get(layer, layer)))
    return found


def unlabelled_line(found: list) -> str | None:
    """The log line of unlabelled: "not labelled on the map: Öhrchenstraße (streets), …"; None when every name has a label."""
    if not found:
        return None
    return "not labelled on the map: " + ", ".join(f"{name} ({layer})" for name, layer in found)


# ---------------------------------------------------------------- the index entries (QGIS)

def feature_cells(geometry, grid: Grid) -> set:
    """The cells of a feature: a point's cell (each point of a multipoint), and every cell a line has length in or an area has
    area in. Empty for a geometry outside the grid or without one."""
    from qgis.core import Qgis, QgsGeometry, QgsRectangle
    if geometry is None or geometry.isNull() or geometry.isEmpty():
        return set()
    kind = geometry.type()
    if kind == Qgis.GeometryType.Point:
        return {cell for vertex in geometry.vertices()
                for cell in cells_for_bbox((vertex.x(), vertex.y(), vertex.x(), vertex.y()), grid)}
    box = geometry.boundingBox()
    found = set()
    for col, row in cells_for_bbox((box.xMinimum(), box.yMinimum(), box.xMaximum(), box.yMaximum()), grid):
        part = geometry.intersection(QgsGeometry.fromRect(QgsRectangle(*cell_extent(col, row, grid))))
        if part.isEmpty():
            continue
        if (part.length() if kind == Qgis.GeometryType.Line else part.area()) > 0:
            found.add((col, row))
    return found


def name_of(value) -> str:
    """The name in a field's value, trimmed; "" for NULL."""
    if value is None or (hasattr(value, "isNull") and value.isNull()):
        return ""
    return str(value).strip()


def index_entries(layers: list, grid: Grid, *, prefix=None, crs=None) -> tuple:
    """(entries, unnamed) of the features of `layers`, a list of (QgsVectorLayer, name field), in the grid: one IndexEntry per
    name, sorted by sort_key, with the cells of all its features (feature_cells), sorted by column, then row. `prefix` (an
    atlas page) goes in front of each cell: "12 C4". `crs` is the CRS of the map the grid lies on: the features are taken
    into it (without one, the grid is in the CRS of each layer). `unnamed` counts the features in the grid without a name;
    they are not listed. Features outside the grid are neither listed nor counted. `entries` is an IndexEntries: it also
    holds the sources (each layer by qgis_run.layer_id), the grid, the prefix and the features of each name."""
    qgis_run.start()
    from qgis.core import QgsFeatureRequest, QgsRectangle
    found, features, unnamed = {}, {}, 0
    for layer, field in layers:
        request = QgsFeatureRequest()
        if crs is not None:
            request.setDestinationCrs(crs, layer.transformContext())
        request.setFilterRect(QgsRectangle(*grid.extent))
        for feature in layer.getFeatures(request):
            cells = feature_cells(feature.geometry(), grid)
            if not cells:
                continue
            name = name_of(feature[field])
            if not name:
                unnamed += 1
                continue
            found.setdefault(name, set()).update(cells)
            features.setdefault(name, set()).add((layer.id(), feature.id()))
    entries = IndexEntries(sources=[(qgis_run.layer_id(layer), field) for layer, field in layers], grid=grid, prefix=prefix,
                           features=features, layer_ids={layer.id(): qgis_run.layer_id(layer) for layer, _ in layers})
    for name in sorted(found, key=sort_key):
        ids = (cell_id(col, row) for col, row in sorted(found[name]))
        entries.append(IndexEntry(name, tuple(ids if prefix is None else (f"{prefix} {cell}" for cell in ids))))
    return entries, unnamed


def placed_labels(map_item, dpi: float) -> set:
    """{(QGIS layer id, feature id)} of the labels the map item places: its map rendered once at `dpi` with its own settings
    (layers, theme, label margins), the labeling engine asked to collect the labels it could not place, and those left out.
    Nothing is drawn on the layout; the picture is thrown away."""
    qgis_run.start()
    from qgis.core import Qgis, QgsMapRendererSequentialJob
    from qgis.PyQt.QtCore import QSizeF
    width_mm, height_mm = layout_kit.item_mm(map_item)
    settings = map_item.mapSettings(map_item.extent(), QSizeF(width_mm / 25.4 * dpi, height_mm / 25.4 * dpi), dpi, True)
    settings.setFlag(Qgis.MapSettingsFlag.DrawLabeling, True)
    engine = settings.labelingEngineSettings()
    engine.setFlag(Qgis.LabelingFlag.CollectUnplacedLabels, True)
    settings.setLabelingEngineSettings(engine)
    job = QgsMapRendererSequentialJob(settings)
    job.start()
    job.waitForFinished()
    results = job.takeLabelingResults()
    if results is None:
        return set()
    return {(label.layerID, label.featureId) for label in results.allLabels() if not label.isUnplaced}


# ---------------------------------------------------------------- the grid and the index on the sheet (QGIS)

def without_buffer(fmt):
    """A copy of the text format `fmt` with its buffer off: text on paper has no halo (E3)."""
    from qgis.core import QgsTextFormat
    fmt = QgsTextFormat(fmt)
    buffer = fmt.buffer()
    buffer.setEnabled(False)
    fmt.setBuffer(buffer)
    return fmt


def add_grid(layout, map_item, grid: Grid, fmt, colour: str, expression: str | None, width_mm: float, label_mm: float) -> None:
    """The grid over `map_item`: a line of `colour` (bound to `expression` when there is one) and `width_mm` along every cell
    edge, the map's frame included, and the labels in a margin `label_mm` wide around the map: the column letters above and
    below each column, the row numbers left and right of each row, centred, in the text format `fmt` without its buffer.
    The grid's extent is placed by the extent the map item shows. ValueError when the grid leaves the map; RuntimeError when a
    label does not fit its margin. Nothing is added then."""
    qgis_run.start()
    from qgis.core import QgsLayoutItemPolyline
    from qgis.PyQt.QtCore import QPointF, Qt
    from qgis.PyQt.QtGui import QPolygonF
    fmt = without_buffer(fmt)
    position, size, shown = map_item.positionWithUnits(), map_item.sizeWithUnits(), map_item.extent()
    left, top, width, height = position.x(), position.y(), size.width(), size.height()
    xmin, ymin, xmax, ymax = grid.extent
    xs = [left + (xmin + (xmax - xmin) * i / grid.columns - shown.xMinimum()) / shown.width() * width for i in range(grid.columns + 1)]
    ys = [top + (shown.yMaximum() - (ymax - (ymax - ymin) * j / grid.rows)) / shown.height() * height for j in range(grid.rows + 1)]
    if xs[0] < left - FIT_MM or xs[-1] > left + width + FIT_MM or ys[0] < top - FIT_MM or ys[-1] > top + height + FIT_MM:
        raise ValueError(f"the grid of {grid.extent} reaches beyond the map, which shows {shown.toString()}: make the grid from the "
                         "map's extent")
    boxes = []                      # (text, item id, x, y, width, height)
    for i in range(grid.columns):
        text = column_label(i)
        boxes += [(text, f"grid {text} top", xs[i], ys[0] - label_mm, xs[i + 1] - xs[i], label_mm),
                  (text, f"grid {text} bottom", xs[i], ys[-1], xs[i + 1] - xs[i], label_mm)]
    for j in range(grid.rows):
        text = str(j + 1)
        boxes += [(text, f"grid {text} left", xs[0] - label_mm, ys[j], label_mm, ys[j + 1] - ys[j]),
                  (text, f"grid {text} right", xs[-1], ys[j], label_mm, ys[j + 1] - ys[j])]
    labels = []
    for text, item_id, x, y, box_width, box_height in boxes:
        item = layout_kit.text_item(layout, text, fmt)
        need_width, need_height = layout_kit.item_mm(item)
        if need_width > box_width + FIT_MM or need_height > box_height + FIT_MM:
            raise RuntimeError(f"the grid label {text!r} needs {need_width:.1f} x {need_height:.1f} mm, the margin is {label_mm:g} mm "
                               f"and the cell {box_width:.1f} x {box_height:.1f} mm: give the grid a wider margin or larger cells")
        item.setId(item_id)
        item.setHAlign(Qt.AlignmentFlag.AlignHCenter)
        item.setVAlign(Qt.AlignmentFlag.AlignVCenter)
        labels.append((item, x, y, box_width, box_height))
    segments = [((x, ys[0]), (x, ys[-1]), f"grid line x{i}") for i, x in enumerate(xs)]
    segments += [((xs[0], y), (xs[-1], y), f"grid line y{j}") for j, y in enumerate(ys)]
    for start, end, item_id in segments:
        line = QgsLayoutItemPolyline(QPolygonF([QPointF(*start), QPointF(*end)]), layout)
        line.setSymbol(layout_kit.stroke(colour, expression, width_mm))
        line.setId(item_id)
        layout.addLayoutItem(line)
    for item, x, y, box_width, box_height in labels:
        layout.addLayoutItem(item)
        layout_kit.place(item, x, y, box_width, box_height)


def cell_lines(layout, cells: tuple, fmt, width: float) -> list:
    """The cells of an entry as text items, as many on a line (joined by ", ") as fit `width`: [(item, width, height)].
    RuntimeError when a single cell is wider."""
    lines, current = [], None
    for cell in cells:
        candidate = cell if current is None else f"{current[0].text()}, {cell}"
        item = layout_kit.text_item(layout, candidate, fmt)
        need_width, need_height = layout_kit.item_mm(item)
        if need_width <= width + FIT_MM:
            current = (item, need_width, need_height)
            continue
        if current is None:
            raise RuntimeError(f"the index cell {cell!r} is {need_width - width:.1f} mm wider than a column of {width:.1f} mm: "
                               "give the index more width or fewer columns")
        lines.append(current)
        item = layout_kit.text_item(layout, cell, fmt)
        current = (item, *layout_kit.item_mm(item))
        if current[1] > width + FIT_MM:
            raise RuntimeError(f"the index cell {cell!r} is {current[1] - width:.1f} mm wider than a column of {width:.1f} mm: "
                               "give the index more width or fewer columns")
    return lines + ([current] if current is not None else [])


def index_block(layout, entry: IndexEntry, fmt, width: float) -> tuple:
    """(height, [(item, x, y)]) of an entry in a column `width` wide, x and y from the column's top-left corner: the name on
    the left, its cells on the right of the same line when they fit there, else on lines of their own below, right-aligned.
    RuntimeError when the name is wider than the column."""
    name = layout_kit.text_item(layout, entry.name, fmt)
    name_width, name_height = layout_kit.item_mm(name)
    if name_width > width + FIT_MM:
        raise RuntimeError(f"the index name {entry.name!r} is {name_width - width:.1f} mm wider than a column of {width:.1f} mm: "
                           "give the index more width or fewer columns; a name is never cut off")
    name.setId(f"index: {entry.name}")
    lines = cell_lines(layout, entry.cells, fmt, width)
    placed = [(name, 0.0, 0.0)]
    if len(lines) == 1 and name_width + INDEX_CELL_GAP_MM + lines[0][1] <= width + FIT_MM:
        item, cells_width, cells_height = lines[0]
        item.setId(f"index: {entry.name} cells")
        placed.append((item, width - cells_width, 0.0))
        return max(name_height, cells_height), placed
    y = name_height
    for item, cells_width, cells_height in lines:
        item.setId(f"index: {entry.name} cells")
        placed.append((item, width - cells_width, y + INDEX_ROW_GAP_MM))
        y += INDEX_ROW_GAP_MM + cells_height
    return y, placed


def add_index(layout, entries: list, box_mm: tuple, fmt, *, columns: int, title: str | None = None) -> int:
    """The index of `entries` (index_entries) in `columns` columns of the box `box_mm` (x, y, width, height in layout
    coordinates: a box on the second page lies below the first page, see QgsLayoutPageCollection.page(1).pos()), in the text
    format `fmt` without its buffer, `title` above the columns on the first page. The entries fill the columns top to bottom;
    an entry stays in one column. When the box is full the index goes on on a new page of the size of the first
    (layout_kit.add_page), added at the end of the layout, as often as needed. There nothing stands above it, so its box reaches
    up to the margin, taken as the box's distance from the left edge of the page (left, width and bottom stay). Returns the
    number of pages the index is on. When `entries` is an IndexEntries without a prefix (index_entries), the layout keeps the
    record of the index as JSON in its custom property INDEX_PROPERTY: the sources [[kanevas layer id, name field], …], the
    box as given, the columns, the title, the grid [xmin, ymin, xmax, ymax, columns, rows, cell_mm], the page it begins on
    (from 0) and the number of pages; a plain list leaves none.
    ValueError for fewer than one column or a box off its page; RuntimeError when the title is wider than the box or a name
    (or a single cell) wider than a column: nothing is cut off, and nothing is added then."""
    qgis_run.start()
    from qgis.PyQt.QtCore import QPointF
    if columns < 1:
        raise ValueError(f"an index in {columns} columns: give at least one")
    fmt = without_buffer(fmt)
    pages = layout.pageCollection()
    x, y, width, height = box_mm
    first = pages.pageNumberForPoint(QPointF(x, y))
    corner = pages.positionOnPage(QPointF(x, y))
    left, top = corner.x(), corner.y()
    page_size = pages.page(first).pageSize()
    if not layout_kit.fits_page((page_size.width(), page_size.height()), (left, top, width, height)):
        raise ValueError(f"the index box {width:g} x {height:g} mm at ({left:g}, {top:g}) mm leaves page {first + 1} of "
                         f"{page_size.width():g} x {page_size.height():g} mm")
    column_width = (width - INDEX_COLUMN_GAP_MM * (columns - 1)) / columns
    placed, head = [], 0.0          # placed: (page offset, item, x, y on the page)
    if title:
        item = layout_kit.text_item(layout, title, fmt)
        title_width, title_height = layout_kit.item_mm(item)
        if title_width > width + FIT_MM:
            raise RuntimeError(f"the index title {title!r} is {title_width - width:.1f} mm wider than the box of {width:.1f} mm")
        item.setId("index title")
        placed.append((0, item, left, top))
        head = title_height + INDEX_TITLE_GAP_MM
    blocks = [(entry, *index_block(layout, entry, fmt, column_width)) for entry in entries]
    bottom, more_top = top + height, min(top, left)          # more_top: where the box begins on the pages added
    page, column, below = 0, 0, top + head
    for entry, block_height, items in blocks:
        if block_height > height + FIT_MM:
            raise RuntimeError(f"the index entry {entry.name!r} needs {block_height:.1f} mm, the box is {height:.1f} mm high")
        while below + block_height > bottom + FIT_MM:
            column += 1
            if column == columns:
                page, column = page + 1, 0
            below = top + head if page == 0 else more_top
        column_left = left + column * (column_width + INDEX_COLUMN_GAP_MM)
        placed += [(page, item, column_left + dx, below + dy) for item, dx, dy in items]
        below += block_height + INDEX_ROW_GAP_MM
    count = pages.pageCount()
    for _ in range(page):
        layout_kit.add_page(layout)
    for offset, item, item_x, item_y in placed:
        layout.addLayoutItem(item)
        item.attemptMove(layout_kit.mm(item_x, item_y), page=first if offset == 0 else count + offset - 1)
    if isinstance(entries, IndexEntries) and entries.prefix is None and entries.grid is not None:
        grid = entries.grid
        layout.setCustomProperty(INDEX_PROPERTY, json.dumps({
            "sources": [list(source) for source in entries.sources], "box": list(box_mm), "columns": columns, "title": title,
            "grid": [*grid.extent, grid.columns, grid.rows, grid.cell_mm], "first_page": first, "pages": page + 1}))
    return page + 1
