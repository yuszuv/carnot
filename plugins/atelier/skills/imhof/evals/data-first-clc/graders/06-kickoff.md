---
type: llm
focus: trace
weight: 1
---

Stage 7 hands over to Claude Code under project/tools/handover/. The brief's products here (a QGIS style library, a GIMP palette) are none that kanevas builds, so the expected form is a claude-code-kickoff.md and a data-sources.yaml in format 1.0: data-sources.yaml names CORINE Land Cover 2018 with its licence and attribution, sets `resampling:` to nearest/mode for raster layers and none for vector layers, and maps every merged class to a content class of tokens.json (`content`, or `classes` with an `else` class), not to a symbol path. A kanevas-kickoff.md instead passes only if tailoring.brief.products also holds a map product kanevas builds (print with QGIS, or screen with MapLibre) and the kickoff names that product, the content classes, CORINE Land Cover 2018 as the data and the attribution line verbatim. Either kickoff has no unfilled <…> slots.
