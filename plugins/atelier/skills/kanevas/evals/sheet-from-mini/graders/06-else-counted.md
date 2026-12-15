---
type: llm
focus: trace
weight: 1
---

The values without a class were counted and reported. The fixture has one polygon in `landcover` whose `kind` is `bog`, a value with no class of its own: build stage 2 prints `else: 1 feature(s) in landcover`, `export/export.log` has the same line, and the reply names it as a finding (the count, the layer, the value if it looked) with where it is fixed: map `bog` to a class in `classes.map` of `data-sources.yaml`, or keep it in the else class (heath), asked of the user. A count of 0, another layer or number, or no mention in the reply fails.
