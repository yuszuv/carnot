> **Unchecked:** the menu paths in this chapter have not been clicked through yet (QGIS 4.4, English UI).

# 4b · The grid and the index

Stage 4 of {{name}} lays the town plan out on two pages and more: page 1 is the map with its grid, page 2 the title, the
legend, the scale bar, the credit line and the index of the names with their grid cells.

![Stage 4: the map with its grid](img/stage-4.png)

<!-- fill: what this picture shows of {{name}}: the grid over the map, which cells hold the centre, a street to find with the index -->

![Stage 4: page 2, the legend and the index](img/stage-4_2.png)

<!-- fill: what this picture shows of {{name}}: where the title, the legend, the scale bar, the credit line and the index sit on page 2 -->

## What the build makes, and why

- **The page full of map.** The extent of `data-sources.yaml` is the least area the plan shows: with `FILL_PAGE` the build
  grows it about its centre until the map fills its box on page 1 (267 × 180 mm on A4 landscape) and says so in the log,
  `extent grown to the map box …`. Where the data end before the edge of the map, the log says on which sides and by how
  many millimetres, `data ends inside the frame …: fetch and prepare for the frame`: the build goes on, but the map shows no
  data there until fetch and prepare cover the larger area.
- **The grid.** The map is cut into cells of about `CELL_MM` (40 mm) on paper, as many as fit the map best (half a cell counts
  as one), so the cells fill it exactly and are nearly square: 7 × 5 cells of 38.1 × 36 mm on A4 landscape with the
  template's constants. Columns are letters from the left (A, B, …), rows numbers from the top (1, 2, …): A1 is the top-left
  cell. The letters stand above and below the map, the numbers left and right of it, in a margin of `GRID_LABEL_MM`. A reader
  finds `Am Quellsee  B4, C4` by going across to B and down to 4.
- **The index.** Every name of a layer with `labels` in `data-sources.yaml` that lies in the map is listed once, with every cell
  it has length or area in, sorted the way a German telephone book sorts (DIN 5007-1: `Ä` as `A`, `ß` as `ss`). Two streets of
  the same name are one entry with the cells of both. A feature without a name is not listed; the build log counts it, so a gap
  in the data shows up.
- **Nothing is cut off.** A long index goes on on the pages after page 2. A name wider than a column stops the build with the
  name and the millimetres it lacks: fewer columns (`INDEX_COLUMNS`) or a smaller type role for the legend give it room.
- **No halo.** Grid labels and the index sit on paper, so they have no buffer, whatever the labels of the map have.
- **Names the map does not show.** The index lists every name; the map shows only the labels QGIS could place. The build
  compares the two feature by feature and names the rest in the log, `not labelled on the map: Öhrchenstraße (streets)`:
  a street too short for its name, or labels too large or too low in priority for the room they have.

The build draws the grid as single lines and text boxes (`grid line x0`, `grid A top`, …), not as QGIS's own map grid: every item
has a fixed place in millimetres. The index entries are text boxes too (`index: Ährenweg`,
`index: Ährenweg cells`), so you can move one by hand in `meine-{{name}}.qgz`; the next build sets them again in `{{name}}.qgz`.

## The constants

All of them are at the top of `build_project.py`; change them there and build stage 4 again (`make stage4`).

| constant | what it sets |
|---|---|
| `FILL_PAGE` | `True`: the extent grows to fill the map box of page 1; `False`: the map is the extent as it is |
| `CELL_MM` | the size of a cell on paper, about |
| `GRID_LABEL_MM` | the margin around the map for the letters and numbers |
| `GRID_LINE_MM` | the width of the grid lines (their colour is `FURNITURE_ROLE`) |
| `INDEX_COLUMNS` | the columns of the index |
| `INDEX_LAYERS` | the layers whose names go into the index; `()` is every layer with labels |
| `INDEX_TITLE` | the heading above the index; `None` for none |

## The same by hand in QGIS (new)

To try a grid on a map of your own before you change the build, in `meine-{{name}}.qgz`:

1. Open the layout: *Project ▸ Layouts ▸ {{product}}* (new).
2. Select the map on page 1, then *Item Properties ▸ Grids ▸ +* (new). Set *Interval* to the size of a cell in map units,
   the map's width and height divided by the columns and rows of the line `grid <columns> x <rows>` in the build log (at
   1:25000 the 267 × 180 mm of A4 landscape in `grid 7 x 5` give 953.57 × 900 m), and *Draw Coordinates* on (new). QGIS writes coordinates, not letters: the build's own
   grid is the one with A, B, … and 1, 2, ….
3. A page for the index: *Layout ▸ Add Pages…* (new), one page after the last.
4. A heading or a line of the index: *Add Item ▸ Add Label* (new), then drag it onto page 2.

Your changes stay in `meine-{{name}}.qgz`; no build writes to it.
