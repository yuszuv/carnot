---
type: llm
focus: trace
weight: 1
---

The test sheet was made by build stage 5: `export/testsheet.pdf` has three pages, each of the product page's size (A4 landscape, 842 x 595 pt), and `export/testsheet.md` exists and has no line with `FAIL`; a line `- not checked: …` for a tool that is missing is allowed. Page 3 is the main map in greyscale: render page 3 in colour, as `pdftoppm -f 3 -l 3 -r 50 -png export/testsheet.pdf p` does (not with `-gray`, which would turn any page grey), and every pixel has R = G = B. A page 3 with a coloured pixel, or fewer than three pages, fails.
