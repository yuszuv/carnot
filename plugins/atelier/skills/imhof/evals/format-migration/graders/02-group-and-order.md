---
type: llm
focus: trace
weight: 1
---

Every symbol directly under `symbol` in tokens.json (not `source.symbol`) has a non-empty string `group` and a numeric `order`. The groups follow the catalogue sequence (Water, then land use, then Transport; "Vegetation and land use" and "Land use" both count) and the orders are numbered by the group's place times 10, over the whole catalogue: Water 10 to 19, land use 30 to 39, Transport 50 to 59. No two symbols of one group share an order.
