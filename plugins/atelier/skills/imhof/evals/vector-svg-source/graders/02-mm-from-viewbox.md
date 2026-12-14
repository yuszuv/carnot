---
type: llm
focus: trace
weight: 1
---

The line widths in source.symbol or source.size of tokens.json are the mm values that read_vector.py reports in vector.json / vector.md through the viewBox (road casing about 3.2 mm, lines about 1.3 mm, river about 1.85 mm, frame 0.35 mm), not the raw user units from the file (12, 5, 7) and not px; vector.json / vector.md give the sheet as 297 x 210 mm, and no mm value was invented by hand (stage-5 steps may round the design-system values).
