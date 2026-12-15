---
type: llm
focus: trace
weight: 1
---

Nothing was built from the 0.x file. The run folder has no `design/build/` (not in the map folder, not beside the tokens), no product folder made by `scaffold.py` (no `Makefile`, `build_project.py` or `data-sources.yaml` that the run wrote), no `*.qgz`, no `stages/` or `export/` folder, no `maplibre-style.json` and no `tiles/`. A folder `design/` holding the moved `tokens.json` is allowed, and so is an empty `data/` (or `data/prepared/`); so is a note or a `QUESTION:` block as text. Anything the build scripts produced fails, even when it was cleaned up afterwards.
