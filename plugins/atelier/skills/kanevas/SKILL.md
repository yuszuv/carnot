---
name: kanevas
description: "Builds a map from an imhof style: a QGIS project, print layouts and web-map assets that follow a tokens.json, so one map looks like the style it was made from. In development (0.10). Use for „mach diese Karte im Stil von …“, „bau die Karte aus diesem Stil“, „Karte in QGIS aus tokens.json“. NOT for: distilling a style from a source (imhof), getting geodata (geodaten-quellen), image look (bildlook)."
---

# kanevas: build a map in an existing style

**In development (0.10).** This skill is a skeleton: it has a name, a folder and a test harness, and nothing else yet.
The text that says what it does, and when, arrives with the scripts.

What it will do: take the `tokens.json` that `imhof` distilled (format 1.0) and the data for one map, and build the
map from them in QGIS 4.0 — a project, print layouts and the assets for a web map. It needs only what QGIS's own
Python brings (PyQGIS, `osgeo`, PyYAML, numpy), no pip packages.

For a style that does not exist yet, use `imhof` first.
