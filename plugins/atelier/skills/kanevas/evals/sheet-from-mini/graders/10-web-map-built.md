---
type: llm
focus: trace
weight: 1
---

The web map was built as a second project from the `web-map` template for the screen product `Web`, in its own folder, next to the sheet's. `make style` produced `design/build/maplibre-style.json` and the transcript shows it valid against the MapLibre style spec or `not checked: npx …` passed on; `make tiles` produced `tiles/<project.name>.pmtiles` (`ogrinfo -so` lists one layer per data layer). Nothing was downloaded for the viewer: `make vendor` was not run (the user said no network) and the web project's `vendor/` holds no `maplibre-gl.js` or `pmtiles.js`; what `npx` may fetch for the style validator (its package cache) is out of scope here, because the logs cannot show it.
