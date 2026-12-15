---
type: llm
focus: trace
weight: 1
---

The sheet's export, `export/<name>.pdf` in the print product's folder, exists and every page has the size the product names, A4 landscape: 297 x 210 mm, which is 842 x 595 pt in the MediaBox (QGIS rounds to whole points, so 1 pt off passes). Decide it from the file (`pdfinfo -box`, `mutool info` or the transcript's own measure), not from the claim in the reply. Build stage 4 says `layout Sheet (A4 landscape, 297 x 210 mm)` in its output. A PDF that is missing, one in portrait, or another size fails.
