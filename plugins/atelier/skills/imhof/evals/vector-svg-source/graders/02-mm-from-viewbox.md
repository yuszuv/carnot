---
type: llm
focus: trace
weight: 1
---

read_vector.py ran on map.svg without --sheet-mm, and the line widths in tokens.json are the mm values it reports through the viewBox (road casing about 3.2 mm, lines about 1.3 mm, river about 1.85 mm, frame 0.35 mm), not the raw user units from the file (12, 5, 7) and not px values; the sheet is recorded as 297 x 210 mm.
