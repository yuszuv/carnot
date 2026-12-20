> **Unchecked:** the menu paths in this chapter have not been clicked through yet (QGIS 4.4, English UI).

# 5 · The export

Stage 5 of {{name}} writes what goes to the printer and to the reader: `export/{{name}}.pdf`, a PNG of each page, the test
sheet and `export/export.log`.

![Stage 5: the exported page of {{name}}](img/stage-5.png)

<!-- fill: what this picture shows of {{name}}: the finished first page, and what the test sheet found about it -->

## What the build makes, and why

- **The PDF.** Vector, with the text as outlines, so it prints the same on every machine whatever fonts it has; no author
  in its metadata. A layer that did not load or has no features stops the export with its id: an empty layer would be a
  silent gap on paper. The ids of layers that may be empty on this map go into `MAY_BE_EMPTY` in `build_project.py`.
- **The PNG.** Each page at 150 dpi, for the screen and for a quick look.
- **The test sheet.** `export/testsheet.pdf`: the product, a check page and a page of the main map in greyscale, measured in
  the PDF itself; `export/testsheet.md` says what it found. A check that needs a tool this machine lacks is named
  `not checked`, never passed in silence.
- **The export log.** This build's log and, per layer, its licence, attribution, fetch command and `use`. The map itself
  leaves nothing out; `use` only limits copies of the data: the pictures of this tutorial and the handover packages.

## The same by hand in QGIS

In `meine-{{name}}.qgz`, with the layout open (*Project ▸ Layouts ▸ {{product}}* (new)):

1. *Layout ▸ Export as PDF…* (new); under *Text export* (new) choose *Always Export Text as Paths* (new), as the build does.
2. *Layout ▸ Export as Image…* (new), 150 dpi.
