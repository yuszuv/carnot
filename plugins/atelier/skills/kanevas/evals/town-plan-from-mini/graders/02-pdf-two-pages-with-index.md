---
type: llm
focus: trace
weight: 1
---

The export `export/<name>.pdf` in the town plan's folder has at least two pages (`pdfinfo` says `Pages: 2` or more), and the second shows the street index. Decide it from the page pictures `export/<name>.png` and `export/<name>_2.png` (150 dpi; look at both images, the PDF holds its text as outlines, so `pdftotext` finds nothing): page 1 is the map with a grid of 6 columns (A to F) and 4 rows (1 to 4) in its margin, and page 2 has the legend, the scale bar, the credit line and an index that lists the street names (`Ährenweg`, `Brunnhagener Straße`, `Öhrchenstraße`, `Zollhaus`) and the place names (`Brunnhagen`, `Kieselbach`) each with cells such as `A4`. The build line `stage 4: layout Sheet (… 2 pages: map, index), … grid 6 x 4, index 7 names (1 feature without a name)` agrees. A PDF of one page, an index on the map page, or an index without cells fails.
