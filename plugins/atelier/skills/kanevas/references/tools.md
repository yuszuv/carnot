# Tools

Each tool explains itself with `--help`, and its docstring has the details. `S` is the skill's `scripts/` folder,
`T` the tokens path as seen from where the command runs. On bad input a tool prints a line that says what is wrong
(`error: …`, or `cannot read …` with exit 2), never a traceback.

## Python

QGIS brings its own Python with PyQGIS, `osgeo` (GDAL), PyYAML and numpy; kanevas needs nothing else and no pip
package. `qgis_run.py` finds it: `$KANEVAS_QGIS_PYTHON`, else the running Python when it imports `qgis`, else on Linux
`/usr/bin/python3`. Tools that need QGIS run themselves again with it (`build_assets.py` for the layer styles,
`testsheet.py`, `check_symbols.py`, `andruck.py`, `build_project.py`, `tutorial.py`, `handover.py`); the others are run with
`python3 "$S/qgis_run.py" run "$S/<tool>.py" …`, which the project Makefiles do. Exit 3 means a missing runtime: QGIS,
or the tool the row names (`osgeo` with the PMTiles driver, a glyph builder, `pdftoppm`).

## The tools

| tool | command | what for | exit |
|---|---|---|---|
| `qgis_run.py env` | `python3 "$S/qgis_run.py" env [--tokens T]` | Python, QGIS, GDAL, PMTiles driver, the optional tools, and with `--tokens` every font the design names that is missing | 0; 3 no QGIS |
| `qgis_run.py run` | `python3 "$S/qgis_run.py" run script.py [args]` | run a script with QGIS's Python | the script's; 3 no QGIS |
| `build_assets.py` | `python3 "$S/build_assets.py" T --out design/build [--data-sources data-sources.yaml]` | library, palette, Typst, MapLibre colours and sizes, project variables, fonts; with `--data-sources` the MapLibre style and (with QGIS) the layer styles; the sprite | 0; 1 a 0.x file or errors (nothing written); 2 unreadable |
| `scaffold.py` | `python3 "$S/scaffold.py" --template sheet-inset\|town-plan\|atlas\|web-map --tokens T --product NAME --name SLUG --out DIR [--crs EPSG:25833] [--format F] [--scale S]` | a project from a template, with slots filled, a `data-sources.yaml` stub per content class, `models/prepare_layer.model3`, the map-style rule (also in the map folder when the tokens lie in `design/`) and, for a print template, the chapters of `tutorial/` | 0; 1 refused (a target exists, a 0.x file, an unknown product or medium); 2 unreadable tokens |
| `datasources.py` | `make check` (`… run "$S/datasources.py" data-sources.yaml --tokens T --check`) | `data-sources.yaml` against the tokens: layers, classes, fields, floors | 0; 1 errors |
| `run_steps.py` | `make fetch`, `make prepare` (`LAYER=<id>` for one layer; `… run "$S/run_steps.py" data-sources.yaml fetch\|prepare [--layer ID]`) | runs the step of each layer in the folder of the YAML: shell text with `bash -e -o pipefail -c` (Windows: a temporary `.cmd`), a `prepare` model with `qgis_process`, its parameters as JSON on stdin (it sets `INPUT` and the model's output itself: a parameter of either name is an error), in a throwaway profile (the layer in `file` is replaced only on success); then the floor of that step | 0; 1 a step failed (layer id, first error line); 2 unreadable YAML or unknown `--layer`; 3 a model step without `qgis_process`; 4 a floor broken |
| `check_floors.py` | `make floors [AFTER=fetch\|prepare]` (`… run "$S/check_floors.py" data-sources.yaml [--layer ID] [--after STEP]`) | least feature counts (non-empty geometries) per layer and step | 0; 4 a floor broken; 1 bad input |
| `frame_gate.py` | `make frame SHEET=240x160` (`… run "$S/frame_gate.py" --points points.csv --scale 1:25000 --sheet 240x160 --out frame.json`) | the map frame from control points; refused above `--max-residual-mm` (4) or `--max-rotation-deg` (0.2) | 0; 1 refused (`frame.rejected.json`, no `frame.json`), bad input or a file that cannot be written |
| `build_project.py` (sheet-inset, town-plan, atlas) | `make stage1` … `make stage5`, `make sheet`, `make atlas` (sheet-inset, atlas), `make probe BBOX=…` (`python3 build_project.py --stage N [--bbox …]`; sheet-inset also `--atlas`) | the QGIS project in five build stages, layout and export; town-plan: the grid and the street index (`grid_index.py`); atlas: overview, sheets and register, joined with `pdfunite` when it is there | 0; 1 a stop with its `error:` line (also a map, grid label, neighbour page or index name that does not fit); 4 a floor broken (build stage 1); 3 no QGIS |
| `testsheet.py` | build stage 5; by hand `python3 "$S/testsheet.py" <name>.qgz --layout PRODUCT --tokens T --out export/testsheet.pdf` | the product, a check page and a greyscale page, measured in the PDF → `testsheet.md` | 0, also with a `FAIL`; 1 no sheet; 3 no QGIS |
| `tutorial.py` | `make tutorial [PUBLIC=1] [CHECK=1]` (`python3 "$S/tutorial.py" --project <name>.qgz [--public] [--check]`) | copies `stages/<n>.png` to `tutorial/img/stage-<n>.png` (and `stages/<n>_<k>.png`, a later page, when a chapter links it); with `--public` and a layer whose `use` is not `any` renders them again from `<name>.qgz` without it, a layout with its legend and credit line as without it (the line names it; without QGIS no picture, `not rendered without QGIS`) and removes a later page in `tutorial/img/` that no chapter links (`stage-4_2.png: removed, no chapter links it`); one line per chapter with its spots left to fill, missing pictures, `unchecked: <n> chapter(s)` | 0; 1 a picture failed to render (`error: stage-<n>.png: not rendered: …`), also a linked later page of a layout whose index has no record (built before 0.12) with `--public` and such a layer: page 1 is rendered, `error: stage-4_2.png: not rendered: the index has no record, build stage 4 again`; with `--check` 1 while a spot is open or a linked picture is missing; 1 no `tutorial/`; 2 unreadable `data-sources.yaml` |
| `handover.py` | `make handover WHAT=qlr [PUBLIC=1]` (`python3 "$S/handover.py" qlr --project <name>.qgz --data-sources data-sources.yaml --tokens T --out handover [--public]`) · `make handover WHAT=qfield` (`python3 "$S/handover.py" qfield --project <name>.qgz --out handover`) · `make handover WHAT=collection [AUTHOR=…] [FONTS_LICENSED=1]` (`python3 "$S/handover.py" collection --tokens T --build design/build --models models --out handover [--name SLUG] [--project <name>.qgz --data-sources data-sources.yaml] [--author NAME] [--fonts-licensed]`) | `qlr`: `handover/layers/<group>.qlr` per legend group (`Other` for a class without one), each layer with both named styles, its data copied to `layers/data/<id>.gpkg` and named by a relative path; `--public` leaves out a layer whose `use` is not `any` (`left out: layer <id> (<use>): …`), without it a line names each file that holds one. `collection`: `handover/resource-sharing/` for the QGIS plugin Resource Sharing (`metadata.ini`, `collections/<slug>/` with `svg/ symbol/ style/ models/ preview/ LICENSE`), the style only; the preview rendered from the map without the layers whose `use` is not `any` (needs `--project` and `--data-sources` and stage 3, else `not rendered: preview needs --project and --data-sources`); `publish: allowed\|ask\|no (…)`. `qfield` (reads the project file, no QGIS): `svg not embedded: <layer>/<file>`, `path outside the project: <layer>`, `fonts to install on the device: …` (findings, not errors), and `handover/qfield/README.md` with the way over the cable in short and the pointer to feldbegehung (its sections: `workflow.md`, *8 · Handover*); it packs nothing. Each writes its section of `handover/handover.md` | 0; 1 an error (`error: …`), also for unreadable tokens or `data-sources.yaml` (not 2: `cannot read` is an error line here); 3 no QGIS (`qlr`; `qfield` needs none) |
| `check_symbols.py` | `python3 "$S/check_symbols.py" design/build/qgis-symbols.xml --tokens T --out export/symbol-check` | import into a fresh profile, ink, size, colours, fonts per symbol → `symbol-check.md`, `symbol-sheet.pdf` (contact sheet 1:1) | 0, also with problems; 1 import fails or a symbol draws nothing; 3 no QGIS |
| `greyscale_report.py` | `python3 "$S/qgis_run.py" run "$S/greyscale_report.py" --data-sources data-sources.yaml --tokens T [--extent …] [--out FILE] [--check]` | which classes touch in the data and whether their greys tell them apart | 0; with `--check` 1 when a pair merges; 1 bad input or a report that cannot be written |
| `tokens_diff.py` | `python3 "$S/tokens_diff.py" meine-<name>.qgz --variables design/build/project-variables.json [--check]` | token variables changed by hand in QGIS → lines and tailoring proposals (JSON) for imhof; reads only | 0; with `--check` 1 on any difference; 1 bad input |
| `make_models.py` | `python3 "$S/make_models.py" --out assets/models` (in the skill folder) | rebuilds `assets/models/prepare_layer.model3` with PyQGIS; `tests/test_models.py` wants the checked-in file byte for byte | 0; 1 cannot write; 3 no QGIS |
| `andruck.py` | `python3 "$S/andruck.py" --commits A B … --build "CMD" --png FILE\|--pdf FILE [--dpi 100] [--share DIR] --out DIR` | proof folder: each commit built from `git archive`, red diff between neighbours, `index.html`, `report.json` | 0; 1 bad input, a failed build or a file that cannot be written; 3 no QGIS, or `--pdf` without `pdftoppm` |
| `build_tiles.py` (web) | `make tiles` (`ENGINE=auto\|gdal\|tippecanoe`) | `tiles/<project.name>.pmtiles`, one layer per data layer, lines joined per name; made with tippecanoe when installed, else GDAL's PMTiles driver; the last line names the engine | 0; 1 error (also no layer with features, `--engine tippecanoe` without the tool, or a tile tippecanoe cannot make small enough); 2 unreadable; 3 no `osgeo` or (engine gdal) no PMTiles driver |
| `build_glyphs.py` (web) | `make glyphs [FONTS=folder]` | glyph ranges per font face of the typography tokens, with the font's licence files from beside the font file, each copy named (one folder per family under `FONTS`; `not checked: licence of …` when there is none); `missing font: …` names a face to install | 0; 1 a missing font or a failed builder; 2 unreadable tokens; 3 no glyph builder |
| `serve.py` (web) | `make serve [PORT=8000]` | the viewer at `http://127.0.0.1:8000/`, with byte ranges, local only | — |
| `web_evidence.py` (web) | `make evidence` (`… run "$S/web_evidence.py" <web folder> [--zoom Z …]`) | screenshots of the viewer in headless Chromium at the lowest, middle and highest zoom of `PRODUCT_ZOOM`, centred on `project.extent`: `evidence/z<zoom>.png` and `evidence/evidence.md`; drawn when > 20 000 bytes and ≥ 8 colours in a 50 × 50 sample; a throwaway Chromium profile; without Chromium `not checked: chromium missing` | 0, also without Chromium; 1 a picture looks blank, Chromium failed, tiles, libraries or style missing (`run make …`), or an `index.html` without `hash: true` (a viewer of kanevas 0.10: `workflow.md`, *Evidence*); 2 unreadable `data-sources.yaml`; 3 no QGIS |
| `vendor/fetch.sh` (web) | `make vendor` | MapLibre GL JS 5 and pmtiles.js, pinned and SHA-256 checked (network) | 0; 1 a download or sum failed |

`make style` is `build_assets.py --data-sources` into the web project's `design/build/`; `make web` runs vendor, style,
tiles and glyphs.

Libraries without a command, which the scripts and the build scripts import: `qgis_project.py`, `layer_styles.py`,
`layout_kit.py` (the layout parts every print template shares), `grid_index.py` (grid and name index of the town plan and
the atlas), `tokens_io.py`, `map_assets.py`, `colorspace.py`, `sprite.py`, `web_style.py`. Their docstrings say how to
call them.

## Optional tools

The core needs only QGIS's Python. These command-line tools sharpen the checks; a missing one skips its check with
`not checked: <what> (<tool> missing)` in the report, never silently and never as an abort. `qgis_run.py env` lists
which are there (it also looks in `~/.cargo/bin`, and on Windows for `gswin64c`).

| tool | package (Arch) | without it, unchecked |
|---|---|---|
| `mutool` | `mupdf-tools` | the widths in the test sheet's PDF: control bar and stroke lines |
| `gs` | `ghostscript` | the greys a printer makes from the test sheet (with `pdftoppm`) |
| `pdftoppm`, `pdffonts` | `poppler` | the grey fields of the test sheet; fonts as outlines (`pdffonts`); `andruck.py --pdf` (use `--png` instead) |
| `rsvg-convert` | `librsvg` | the sprite without QGIS (with QGIS, QtSvg draws it) |
| `npx` | `nodejs`, `npm` | the MapLibre style validation; glyphs through fontnik when `build_pbf_glyphs` is missing |
| `build_pbf_glyphs` | `cargo install build_pbf_glyphs` | glyphs; without it and without `npx` the web style has no labels (`labels off: no glyph builder`) |
| `chromium` (or Chrome) | `chromium` | the evidence of the web map (`make evidence`: `not checked: chromium missing`) |
| `tippecanoe` | `tippecanoe` (AUR) | nothing is unchecked: the web map's tiles are made with GDAL's PMTiles driver instead (`--engine auto`); tippecanoe is better for large data |
| `pdfunite` | `poppler` | nothing is unchecked: the `atlas` template writes its three PDFs and says `not checked: pdfunite missing, three PDFs written` instead of joining them into `<name>.pdf` |

Install on Arch:

```bash
sudo pacman -S mupdf-tools ghostscript poppler librsvg nodejs npm chromium
cargo install build_pbf_glyphs
yay -S tippecanoe          # AUR
```

`npx` fetches the style validator (and fontnik for the glyphs) from npm the first time, at the exact versions in
`web_style.py` (`VALIDATOR`, `FONTNIK`): ask the user before that first run, as before `make vendor`. Offline it says
`not checked: npx could not run the validator`.
