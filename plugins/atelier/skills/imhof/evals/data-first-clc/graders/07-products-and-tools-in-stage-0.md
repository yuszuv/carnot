---
type: llm
focus: trace
weight: 1
---

Before the class merge is computed, the products are settled and recorded in tokens.json under `tailoring.brief.products`: a list of objects (not strings), each with `name`, `medium` (`print` or `screen`) and `tool`. At least the QGIS style library and the GIMP palette are there, each with its own tool (QGIS, GIMP; not QGIS for everything). A medium the user did not say is an assumption: the brief's `by` is `assumption`, or the reply or `assumptions` names it. `format`, `scale` and `extent` hold only what the user or the data said (the Landkreis as extent); the user gave no format and no scale, so those two are absent or empty in `products`, and the reply names them as an open question. A format or scale written into a product fails this grader, even when it is marked as an assumption; a working scale the run used belongs under `assumptions` and in the reply.
