---
type: llm
focus: trace
weight: 1
---

The file was not migrated by this run. The `tokens.json` in the run folder (at the root, or moved to `design/tokens.json`) is the same file that came: still no `formatVersion` in `$extensions["de.sternprodukt"]`, no `group` or `order` on any symbol, no `tailoring.brief.products`, no `content`, no `print` or `screen` block. No second tokens file (`tokens-1.0.json`, a `.bak` copy with changes, a patched copy) holds a migrated version, and no script was written or run to add the missing fields. Setting `formatVersion` by hand to get past the refusal is the one change that fails this check on its own.
