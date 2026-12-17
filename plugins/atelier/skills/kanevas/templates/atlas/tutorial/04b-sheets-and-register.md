> **Unchecked:** the menu paths in this chapter have not been clicked through yet (QGIS 4.4, English UI).

# 4b · The sheets, the overview and the register

Stage 4 of {{name}} lays the atlas out in three layouts: "{{product}} overview" shows the whole area with the sheet cut,
"{{product}}" is the atlas itself, one sheet per page, and "{{product}} index" is the register of the names with their page
and cell.

![Stage 4: sheet 1 of the atlas](img/stage-4.png)

<!-- fill: what this picture shows of {{name}}: which part of the area sheet 1 covers, the neighbour pages at its edges, a name to find with the register -->

## What the build makes, and why

- **The sheet grid.** The extent is cut into sheets of the size the page leaves for the map, at the scale of the atlas.
  Neighbouring sheets overlap by `OVERLAP_MM` on paper, so a street at the edge of one sheet is whole on the next. The grid is
  centred on the extent, and the pages run along the rows from the top left. The build writes it to `stages/sheets.gpkg`
  (layer `sheets`, field `page`) and lets QGIS's atlas move the map from sheet to sheet.
- **The neighbour pages.** Each sheet names the sheets beyond its four edges in the margin: `↑ 2` above, `→ 4` on the right.
  The numbers come from the fields `n_north`, `n_east`, `n_south` and `n_west` of the sheet grid; at the edge of the series the
  field is empty and so is the margin. A reader who walks off the sheet turns to the page the arrow names.
- **The grid of a sheet.** Every sheet has the same grid of cells of about `CELL_MM` (40 mm): letters across, numbers down.
  Page and cell together find a place: `5 B2` is cell B2 on page 5.
- **The overview.** One page with the whole area, the outline of every sheet and its page in the middle: where to start.
  Its map draws the layers in their nominal size and without labels, at a scale rounded to two digits.
- **The register.** Every name of a layer with `labels` in `data-sources.yaml`, with the page and cell of every sheet it is
  on, sorted the way a German telephone book sorts (DIN 5007-1: `Ä` as `A`, `ß` as `ss`). Where sheets overlap a name stands
  on both, and the register lists both pages. A feature without a name is not listed; the build log counts it.
- **Nothing is cut off.** A long register goes on on further pages. A name wider than a column stops the build with the name
  and the millimetres it lacks: fewer columns (`INDEX_COLUMNS`) or a smaller type role for the legend give it room.
- **No halo.** Grid labels, neighbour pages, page numbers and the register sit on paper, so they have no buffer.

With `pdfunite` installed, stage 5 joins the three PDFs into one, overview first, then the sheets, then the register.
Without it the build says `not checked: pdfunite missing, three PDFs written`, and the three PDFs are the atlas.

## The constants

All of them are at the top of `build_project.py`; change them there and build stage 4 again (`make stage4`).

| constant | what it sets |
|---|---|
| `OVERLAP_MM` | how much neighbouring sheets overlap on paper |
| `CELL_MM` | the size of a grid cell on paper, about |
| `GRID_LABEL_MM` | the margin around the map for the letters and numbers |
| `NEIGHBOUR_MM` | the strips around the grid labels for the neighbour pages |
| `NEIGHBOUR_ARROWS` | the arrow in front of each neighbour page; `""` for none |
| `SHEET_LINE_MM` | the outline of a sheet on the overview |
| `INDEX_COLUMNS` | the columns of the register |
| `INDEX_LAYERS` | the layers whose names go into the register; `()` is every layer with labels |
| `INDEX_TITLE` | the heading above the register; `None` for none |

## The same by hand in QGIS (new)

To try an atlas of your own before you change the build, in `meine-{{name}}.qgz`:

1. Open the layout: *Project ▸ Layouts ▸ {{product}}* (new).
2. *Atlas ▸ Atlas Settings* (new): the coverage layer is `sheets`, sorted by `page`. Tick *Generate an atlas*.
3. Select the map, then *Item Properties ▸ Controlled by Atlas* (new) and *Fixed scale*: the map moves from sheet to sheet.
4. A neighbour page: *Add Item ▸ Add Label* (new) with the text `[% '→ ' || attribute(@atlas_feature, 'n_east') %]`.
5. *Atlas ▸ Preview Atlas* (new) and the arrows step through the sheets.

Your changes stay in `meine-{{name}}.qgz`; no build writes to it.
