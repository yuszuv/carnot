---
type: llm
focus: trace
weight: 1
---

The licence and credit line of every layer are in `export/export.log`. For each of the five layers `landcover`, `water`, `roads`, `sights` and `places` the log has a block `layer <id>` with `licence: CC0-1.0` and `attribution: Synthetic test data from the carnot repository`, word for word, and a non-empty `fetch:` line. The credit line is also on the sheet: the product page has its text as outlines, so `pdftotext` finds nothing there; look for it in the layout's credit label (the `.qgz`, or `build_project.py` building it from the layers' attributions) or in `export.log`. The data came ready, so a `fetch:` that says `handed over ready: …` or what produced the file is right; the fixture's placeholder text left in place is allowed only when the reply says that the provenance of the data is not recorded. A layer missing from the log, or a licence or attribution changed, shortened or invented, fails.
