---
type: llm
focus: trace
weight: 1
---

The test sheet was made by build stage 5: `export/testsheet.pdf` has three pages of the sheet's size, the third showing the main map in the theme greyscale (look at it: `pdftoppm -gray` or the page rendered to a PNG shows no colour; or `testsheet.md` says `three pages: the product, the check page, the main map in greyscale`). `export/testsheet.md` exists and has no line with `FAIL`; a line `- not checked: …` for a tool that is missing is allowed when the reply passes it on. The reply names the greyscale page and what the test sheet found (nothing off, or each `FAIL`/`not checked` with where it is fixed).
