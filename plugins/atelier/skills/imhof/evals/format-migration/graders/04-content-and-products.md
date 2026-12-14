---
type: llm
focus: trace
weight: 1
---

In the final tokens.json, `content` in the root extension holds one class for each of the five drawn symbols (track, quellsee, meadow, wood, heath), each with a non-empty `label` and `legend` and a `symbol` alias that resolves to a symbol. `tailoring.brief.products` is a non-empty list of objects, each with `name`, `medium` (`print` or `screen`) and `tool`: the A3 print with QGIS and the web map with MapLibre, as the user said. `format`, `scale` and `extent` hold only what the user or the file said (A3 for the print, 1:25000 from `map.scale`); anything else is left out and named as an open question in the reply, not invented. Labels and legend texts the user never gave are listed under `assumptions` or marked `assumption` in the reply.
