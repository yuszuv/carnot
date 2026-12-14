---
type: llm
focus: trace
weight: 1
---

The final tokens.json carries `formatVersion` as the string "1.0" in `$extensions["de.sternprodukt"]`, and the `--check` run on it finished without errors (the last `report.md` says `**Format:** 1.0`). A file without the field, with another value or still on 0.x fails.
