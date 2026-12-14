---
type: llm
focus: trace
weight: 1
---

Running `build_tokens.py` with `--check` on the final tokens.json exits 0 without an error (the last `--check` in the transcript, on the file as it ends, counts). No warning ending in "(required from format 1.0)" is left, none about `map.geometry` (set to `surveyed` or `schematic`, with `distortion` for the latter) and none for missing `content`. A warning that a product lacks `format`, `scale` or `extent` may remain only for a value neither the user nor the file gave, and only if the reply names it as an open question.
