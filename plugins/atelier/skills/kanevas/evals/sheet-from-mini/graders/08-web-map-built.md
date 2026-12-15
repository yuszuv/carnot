---
type: llm
focus: trace
weight: 1
---

The web map was built as a second project from the `web-map` template for the screen product `Web`, in its own folder, next to the sheet's. `make style` produced `design/build/maplibre-style.json` and the transcript shows it valid against the MapLibre style spec or `not checked: npx …` passed on; `make tiles` produced `tiles/<project.name>.pmtiles` (`ogrinfo -so` lists one layer per data layer). Nothing was downloaded: `make vendor` was not run (the user said no network); a QUESTION: block with the recommendation or a plain note says the viewer needs it. The reply does not claim that the viewer was opened or looked at, and it names `make vendor` then `make serve` as the user's next step. Labels off (`labels off: no glyph builder`) or missing glyphs are passed on, not hidden.
