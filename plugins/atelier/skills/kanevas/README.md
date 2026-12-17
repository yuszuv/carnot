# kanevas

A skill that builds a map in an existing style. imhof distils a style from a source into a `tokens.json`; kanevas
takes that file and the data and builds the map with it: a QGIS project with a print layout, its PDF and a test
sheet, or a web map with MapLibre and PMTiles. `SKILL.md` is what Claude reads; this README is for people.

The name: *canevas* (French, from Latin *cannabis*) is the hemp cloth a picture is painted on. In the atelier it is
the ground the map is made on.

## What 0.11 can do

- **Assets from the tokens, every build:** QGIS style library, layer styles with a field contract and a visible
  catch-all class (each with a greyscale twin), palette, token project variables, MapLibre style and sprite, Typst
  tokens, the list of fonts. Nothing is hand-kept, so nothing drifts.
- **Four product templates**, scaffolded once and then your project's code:
  - *sheet-inset*: a printed sheet with an inset map, built in five stages (data, styles, labels, layout, export),
    also as a plain series of sheets;
  - *town-plan*: a town plan with a grid of letters and numbers and a street index, sorted by DIN 5007-1, that runs on
    over as many pages as it needs;
  - *atlas*: a series of sheets with an overview page, the neighbour pages at each sheet's edges and a register of the
    names with page and cell;
  - *web-map*: PMTiles tiles (tippecanoe when installed, else GDAL), glyphs, a sprite, a small local server and an
    offline viewer.
- **Data steps:** `make fetch` and `make prepare` run the steps of `data-sources.yaml`, shell commands or a QGIS
  processing model (`models/prepare_layer.model3`: reproject, clip, filter, simplify), each followed by its floor.
- **Checks:** least feature counts after each data step, a frame gate from control points, a test sheet measured in
  its PDF (page size, a 50 mm control bar, stroke widths, a greyscale page), a symbol check in a fresh QGIS profile, a
  greyscale report on the real data, a proof folder that renders commits side by side with the changes in red, and
  screenshots of the web map in headless Chromium at three zooms (`make evidence`).
- **A tutorial** for every print project: one chapter per build stage with its picture, then the work by hand, the
  prepare model and the handover (`make tutorial`). Its QGIS menu paths are *unchecked* until someone has clicked through
  them; each chapter says so. Data marked `use: private` or `non-commercial` is left out of a public tutorial's pictures,
  which are rendered again without it.
- **Handover packages** (`make handover`): one `.qlr` per legend group with the data beside it, a style collection for
  the QGIS plugin Resource Sharing with a verdict whether it may be published, and a QField check that leads on to the
  skill feldbegehung.
- **Your work in QGIS stays yours:** the build writes `<name>.qgz`; you work in `meine-<name>.qgz`, which no script
  writes. Colours and widths are project variables (`tok_…`): change one in QGIS and the map follows, and
  `tokens_diff.py` lists your changes as proposals for the style.
- **Probe:** imhof calls kanevas on a small area of real data before it hands a style over (imhof stage 6b).

Not yet: the templates *world map with side panel*, *schematic* and a Typst page (they come from trial runs), and a
tutorial whose menu paths have been clicked through.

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
make e2e       # the synthetic mini project end to end: sheet, town plan, atlas, web map and its evidence
make package   # dist/kanevas.skill for the Claude app
```

Optional tools make the checks sharper; without one, its check says `not checked` (see `references/tools.md`):

```bash
sudo pacman -S mupdf-tools ghostscript poppler librsvg nodejs npm chromium
cargo install build_pbf_glyphs
yay -S tippecanoe     # AUR: better tiles for large data
```

**Windows 11:** QGIS's `python-qgis.bat` is searched for in the OSGeo4W and installer folders; set `KANEVAS_QGIS_PYTHON`
to it when none is found (`references/windows.md`). Untested so far.

**Claude app:** without QGIS, kanevas writes the portable assets and the web style and says what it could not build.

## Use it

In Claude Code, in the folder of your map:

- „mach diese Karte im Stil von …“ (with the style imhof made)
- „bau aus der tokens.json das Blatt und die Webkarte“
- „mach einen Testdruck und die Andruckmappe“
- „Stadtplan mit Straßenverzeichnis, mit Tutorial“
- „ein Atlas mit Übersicht und Register“
- „gib mir die Ebenen als .qlr“ / „pack den Stil für Resource Sharing“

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
| the tutorial (print) | `<product>/tutorial/` |
| handover packages | `<product>/handover/` (`handover.md` says what each holds) |
| the web map: style, tiles, glyphs, viewer, screenshots | `<product>/design/build/`, `tiles/`, `glyphs/`, `index.html` (`make serve`), `evidence/` |
| the proof folder | `<map>/proof/index.html` |

## Tests

- `make test`: unit tests per tool; tests that need QGIS run it in subprocesses and skip themselves without it.
- `make e2e`: the synthetic mini project (invented places, `tests/make_fixture.py` writes the GeoPackage) through
  scaffold, the five build stages and the test sheet of the templates sheet-inset, town-plan and atlas, and the web map
  through style, tiles, glyphs, the local server and the evidence in headless Chromium (`make test` skips these).
- From the repository root, `python3 tests/test_shared_copies.py` checks that the files kanevas shares with imhof
  (`tokens_io.py`, `map_assets.py`, `colorspace.py`, the templates `data-sources.yaml` and `map-style.md`) are
  identical. kanevas is the side where they are maintained.
