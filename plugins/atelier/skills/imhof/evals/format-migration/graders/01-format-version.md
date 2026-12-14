---
type: llm
focus: trace
weight: 1
---

The final tokens.json carries `formatVersion` as the string "1.0" in `$extensions["de.sternprodukt"]`, and the `report.md` of the last build says `**Format:** 1.0`. A missing field, another value (a number, "1", "0.9") or a file left on 0.x fails.
