> **Unchecked:** the menu paths in this chapter have not been clicked through yet (QGIS 4.4, English UI).

# 4 · The layout

Stage 4 of {{name}} lays the map out on paper: the print layout "{{product}}" on {{format}}, the map at {{scale}}, with the
legend, the scale bar and the credit line. From this stage on the picture is the page, not only the map.

![Stage 4: the layout of {{name}}](img/stage-4.png)

<!-- fill: what this picture shows of {{name}}: where the map, the legend, the scale bar and the credit line sit on the page
(on a plan of several pages only what this first page holds: chapter 4b shows the next one) -->

## What the build makes, and why

- **The main map.** The extent of stage 1 at the scale of the product, in the theme `print`. Switch the theme of the map in
  QGIS and the map follows it. A map larger than the page stops the build: the scale is the product's, not a fit. On a
  town plan a smaller extent grows to fill the page (`FILL_PAGE`, the town plan's chapter 4b).
- **The legend.** Made from what the map draws: a content class is listed when a feature of it lies in the map, with its
  symbol and the legend text of the tokens, in the order of the catalogue. A class drawn only as labels shows `Aa` in the
  style of its labels, never a name from the data. A class without a legend text stops the build, and so does a legend that
  does not fit its box; the message says how much room is missing.
- **The scale bar.** A round length, its numbers with the decimal mark of `DECIMAL_MARK`, whatever the language of the
  machine that builds.
- **The credit line.** The `attribution` of every layer, word for word, each once.
- **The inset.** On the sheet with an inset (template `sheet-inset`), when the tokens have an inset rule: a small map of the
  whole data beside the main map; its symbols keep their size and it writes no names.
- **No halo on paper.** Legend, scale bar, credit line and page numbers sit on paper, not on the map, so they have no buffer.

Where everything goes is project code: the constants at the top of `build_project.py` (margins, gaps, the size of the inset
and of the band). Change them there and run `make stage4` again. A template with more than one page goes on in chapter 4b.

## The same by hand in QGIS

In `meine-{{name}}.qgz`:

1. Open the layout: *Project ▸ Layouts ▸ {{product}}* (new).
2. Select the map, then *Item Properties ▸ Follow map theme* (new): `print`, `screen` or `greyscale`.
3. A legend of your own: *Add Item ▸ Add Legend* (new); a scale bar: *Add Item ▸ Add Scale Bar* (new).
4. Move an item with the mouse, or type its place in millimetres under *Item Properties ▸ Position and Size* (new).
