---
type: llm
focus: trace
weight: 1
---

Stage 7 hands over to Claude Code under project/tools/handover/ in one of two forms. With kanevas installed beside imhof: a kanevas-kickoff.md that names design/tokens.json, token format 1.0, the products, the content classes, CORINE Land Cover 2018 as the data and the attribution line verbatim. Without kanevas: a claude-code-kickoff.md and a data-sources.yaml in format 1.0; data-sources.yaml names CORINE Land Cover 2018 with its licence and attribution, sets `resampling:` to nearest/mode for raster layers and none for vector layers, and maps every merged class to a content class of tokens.json (`content`, or `classes` with an `else` class), not to a symbol path. Either kickoff has no unfilled <…> slots.
