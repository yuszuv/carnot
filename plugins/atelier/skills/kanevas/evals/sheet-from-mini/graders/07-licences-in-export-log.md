---
type: llm
focus: trace
weight: 1
---

The licence and credit line of every layer are in `export/export.log`. For each of the six layers `landcover`, `water`, `roads`, `sights`, `places` and `streets` the log has a block `layer <id>` with `licence: CC0-1.0` and `attribution: Synthetic test data from the carnot repository`, word for word, and a non-empty `fetch:` line. The credit line is on the sheet too: the 150 dpi picture `export/<name>.png` shows `Synthetic test data from the carnot repository` in the sheet's footer (look at the image; the PDF holds its text as outlines, so `pdftotext` finds nothing). The data came ready, so a `fetch:` that says `handed over ready: …` or what produced the file is right; the fixture's placeholder text left in place is allowed only when the reply says that the provenance of the data is not recorded. A layer missing from the log, or a licence or attribution changed, shortened or invented, fails.
