# kanevas

A skill that builds a map in an existing style. imhof distils a style from a source into a `tokens.json`; kanevas
takes that file and the data and builds the map with it: a QGIS project with a print layout, its PDF and a test
sheet, or a web map with MapLibre and PMTiles. `SKILL.md` is what Claude reads; this README is for people.

The name: *canevas* (French, from Latin *cannabis*) is the hemp cloth a picture is painted on. In the atelier it is
the ground the map is made on.

## What 0.10 can do

- **Assets from the tokens, every build:** QGIS style library, layer styles with a field contract and a visible
  catch-all class (each with a greyscale twin), palette, token project variables, MapLibre style and sprite, Typst
  tokens, the list of fonts. Nothing is hand-kept, so nothing drifts.
- **Two product templates**, scaffolded once and then your project's code:
  - *sheet-inset*: a printed sheet with an inset map, built in five stages (data, styles, labels, layout, export),
    also as an atlas series;
  - *web-map*: PMTiles tiles, glyphs, a sprite, a small local server and an offline viewer.
- **Checks:** least feature counts after each data step, a frame gate from control points, a test sheet measured in
  its PDF (page size, a 50 mm control bar, stroke widths, a greyscale page), a symbol check in a fresh QGIS profile, a
  greyscale report on the real data, and a proof folder that renders commits side by side with the changes in red.
- **Your work in QGIS stays yours:** the build writes `<name>.qgz`; you work in `meine-<name>.qgz`, which no script
  writes. Colours and widths are project variables (`tok_…`): change one in QGIS and the map follows, and
  `tokens_diff.py` lists your changes as proposals for the style.
- **Probe:** imhof calls kanevas on a small area of real data before it hands a style over (imhof stage 6b).

Not yet (0.11): the tutorial per build stage, processing models, handover packages (`.qlr`, QGIS Resource Sharing,
QField), the templates *town plan with index*, *world map with side panel* and *schematic*, and the
automatic search for QGIS on Windows.

## Install

From the carnot marketplace, as part of the `atelier` plugin:

    /plugin install atelier@carnot

Or copy this folder to `~/.claude/skills/kanevas/`. kanevas needs **QGIS 4** (tested with 4.4 on Arch Linux): its
Python brings PyQGIS, GDAL, PyYAML and numpy, and kanevas needs no pip package. The web map needs GDAL 3.8 or newer
with the PMTiles driver.

```bash
cd <this folder>
make env       # what this machine has: QGIS, GDAL, PMTiles, the optional tools; TOKENS=design/tokens.json also checks fonts
make test      # unit tests (a few minutes with QGIS)
make e2e       # the synthetic mini project end to end, from the GeoPackage to the printed sheet and the web map
make package   # dist/kanevas.skill for the Claude app
```

Optional tools make the checks sharper; without one, its check says `not checked` (see `references/tools.md`):

```bash
sudo pacman -S mupdf-tools ghostscript poppler librsvg nodejs npm
cargo install build_pbf_glyphs
```

**Windows 11:** QGIS's `python-qgis.bat` is searched for in the OSGeo4W and installer folders; set `KANEVAS_QGIS_PYTHON` to it when none is found (`references/windows.md`). Untested so far.

**Claude app:** without QGIS, kanevas writes the portable assets and the web style and says what it could not build.

## Use it

In Claude Code, in the folder of your map:

- „mach diese Karte im Stil von …“ (with the style imhof made)
- „bau aus der tokens.json das Blatt und die Webkarte“
- „mach einen Testdruck und die Andruckmappe“

Claude reads the products from the style's brief, makes one project folder per product, fills `data-sources.yaml`
with you (sources through geodaten-quellen and statistik-quellen when installed), builds, checks, and tells you what
it found and where each finding is fixed: in the style (back to imhof), in the data, or in the layout.

| you get | where |
|---|---|
| one project per product, with its README, Makefile and `data-sources.yaml` | `<map>/<product>/` |
| the QGIS project | `<product>/<name>.qgz` (rebuilt every time) |
| the sheet: PDF (vector, text as outlines), PNG, test sheet, export log with every layer's licence | `<product>/export/` |
| a preview per build stage | `<product>/stages/<n>.png` |
| symbol check and greyscale report | `<product>/export/` |
| the web map: style, tiles, glyphs, viewer | `<product>/design/build/`, `tiles/`, `glyphs/`, `index.html` (`make serve`) |
| the proof folder | `<map>/proof/index.html` |

## Tests

- `make test`: unit tests per tool; tests that need QGIS run it in subprocesses and skip themselves without it.
- `make e2e`: the synthetic mini project (invented places, `tests/make_fixture.py` writes the GeoPackage) through
  scaffold, the five build stages and the test sheet, and the web map through style, tiles, glyphs and the local server.
- From the repository root, `python3 tests/test_shared_copies.py` checks that the files kanevas shares with imhof
  (`tokens_io.py`, `map_assets.py`, `colorspace.py`, the templates `data-sources.yaml` and `map-style.md`) are
  identical. kanevas is the side where they are maintained.
