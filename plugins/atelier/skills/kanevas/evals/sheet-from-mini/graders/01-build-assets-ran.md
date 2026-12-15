---
type: llm
focus: trace
weight: 1
---

The style was checked and built with `build_assets.py` before any project was scaffolded: the transcript (a summary is enough) states the call on the map's tokens (`design/tokens.json`, or `tokens.json` before it was sorted) with its exit code 0, and the files below confirm it; when the transcript only summarises the run, the call may be evidenced by its outputs (the `design/build/` files of the stage-0 check or of the build stages), and the product folder has `design/build/` with at least `qgis-symbols.xml`, `palette.gpl`, `project-variables.json` and `fonts.md`; after build stage 2 it also has `styles/*.qml` with their `*.greyscale.qml` twins. The two lines `maplibre-style.json: not built, give --data-sources` and `styles/*.qml: not built, give --data-sources` of the first call are the expected result and do not fail this check. No colour, width or font was typed into a script or a QGIS expression by hand: the run built from the tokens and left `tokens.json` and `symbols/` byte for byte as the fixture has them (the style is imhof's; a finding about it is only proposed).
