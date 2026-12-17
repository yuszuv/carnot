---
name: kanevas
description: "Builds a map in an existing style: from an imhof tokens.json (format 1.0) and data, a QGIS project with print layout, PDF and test sheet, or a MapLibre web map with PMTiles, and checks them (test print in colour and grey, symbol check, greyscale report, proof folder over commits). Use for „mach diese Karte im Stil von …“, „bau die Karte aus diesem Stil“, „Karte in QGIS aus tokens.json“, „bau das Blatt und die Webkarte“, “build the map from these tokens”, a kickoff or handover from imhof, a test print or proof (Andruck) of a map project, reading changes made by hand in QGIS back as proposals for the style, and imhof's probe on real data (stage 6b). NOT for: distilling a style from a source or turning a foreign QML/MapLibre style into tokens (imhof), getting geodata (geodaten-quellen), statistics (statistik-quellen), image look (bildlook)."
---

# kanevas: build a map in an existing style

A style that imhof distilled (`tokens.json`, format 1.0) and data become **a map**: a QGIS project with a print
layout, its PDF and a test sheet, or a MapLibre web map with PMTiles tiles. imhof derives the style; kanevas builds
with it. Three kinds of things, kept apart:

| kind | what | how often |
|---|---|---|
| **assets from the tokens** (`build_assets.py`) | style library, layer styles (`.qml`, with a greyscale twin), palette, token project variables, MapLibre style and sprite, Typst tokens, font list | every build, into `design/build/` of the project; never edited |
| **scaffold** (`scaffold.py`, one template per product) | the project folder: build script, Makefile, README, `data-sources.yaml`, `models/prepare_layer.model3`, `.claude/rules/map-style.md` | once; then it is the project's own code |
| **toolbox** (`scripts/`) | floors, frame gate, test sheet, symbol check, greyscale report, tokens diff, proof folder | stays in the skill |

Rules:

1. **Never build from literals.** Every colour, width and font comes from `tokens.json`. A foreign style (QML/SLD,
   MapLibre JSON, an official catalogue) goes through imhof first, which turns it into tokens (its ways *vector style*
   and *official catalogue*); no style at all → imhof *data first*. A 0.x file (no `formatVersion`) is refused by
   `build_assets.py`, `scaffold.py` and `build_glyphs.py` (and so by every build that runs them) with a pointer to
   imhof's *Migrating a project*.
2. **Hand work belongs to the user.** The build writes `<name>.qgz`. The user refines `meine-<name>.qgz`, and no
   script or command of this skill writes it (`build_project.py` refuses it as `--out`, `scaffold.py` never
   overwrites). Reading it is fine (`tokens_diff.py`). The user reloads the assets there from `design/build/`
   (`references/qgis-goodies.md`).
3. **The style is imhof's.** kanevas does not change `tokens.json` or its `symbols/` on its own. A finding about the
   style (a symbol that does not fill its frame, two greys that merge) is a proposal to the user; the change is a
   tailoring decision in imhof, then rebuild.
4. **Data through the contract.** Every layer in `data-sources.yaml` with licence and exact credit line. Look sources
   up with geodaten-quellen and statistik-quellen when they are installed, never from memory.

The rules behind the build, each with its reason: `references/build-rules.md`.

## Where things go

```
<map>/                          the map's folder; a git repository (the proof folder renders its commits)
  design/tokens.json            the style, as imhof hands it over
  design/symbols/               the SVGs the tokens name (pattern tiles, special symbols): they travel with tokens.json
  data/prepared/                fetched and prepared data, shared by the products; keep it out of git
  <product>/                    one project folder per product, made by scaffold.py
    data-sources.yaml  Makefile  README.md  .claude/rules/map-style.md
    models/prepare_layer.model3   the prepare model (make prepare)
  .claude/rules/map-style.md    the same rule once more, written by scaffold.py when the tokens lie in design/ (kept when it exists)
    build_project.py                                         (sheet-inset)
    build_tiles.py  build_glyphs.py  serve.py  index.html  vendor/   (web-map)
    design/build/  stages/  export/  tiles/  glyphs/         generated
    <name>.qgz                  written by the build
    meine-<name>.qgz            the user's: never written
```

Files that arrive side by side, an existing `data-sources.yaml`, `project.name`, placeholder `fetch` commands, `git init`,
two products on the same data: `references/workflow.md`, *Where things go*.

## Workflow

```
0 take over ─► 1 scaffold ─► 2 data ─► 3 assets ─► 4 build ─► 5 check ─► 6 proof folder ─► 7 tutorial · 8 handover (0.11: open)
```

**Task list:** one task per stage and product. Stages 7 and 8 are not in this version: close them as skipped with
“in 0.11” and name them in the reply. Details per stage: `references/workflow.md`.

`S` is this skill's `scripts/` folder. Commands run from the product folder unless they say otherwise. Scripts that
need QGIS run themselves again with QGIS's Python, so plain `python3` works; the others need GDAL's `osgeo` and PyYAML,
which QGIS's Python brings: run them as `python3 "$S/qgis_run.py" run "$S/<script>.py" …`, as the project Makefiles do.
Windows: `references/windows.md`.

### 0 · Take over

1. **Read the brief** in `$extensions["de.sternprodukt"]`: `tailoring.brief` (`purpose`, `products` with per product
   `name`, `medium`, `tool`, `format`, `scale`, `extent`) and `content` (the classes the map shows, each with symbol and
   legend text). Ask before planning when a product lacks format or scale or a class lacks a legend text.
   **Rights** live in two places. `source.rights` is about the source the style was distilled from: it decides only
   whether that source may be shown (a protected source never appears in the map or its images); a style without
   `source` (data first, text brief) has none, and that needs no question. The map's own rights come from its data:
   each layer's `licence` and `attribution` in `data-sources.yaml`. Ask before anything is shown or published when the
   brief does not say who the map is for, or a layer's licence limits its use (private only, non-commercial).
2. **Choose the products.** The user's words name them (“das Blatt” = a print product, “die Webkarte” = a screen
   product); `--product` takes the product's `name` verbatim. Template by medium and tool: print + QGIS → `sheet-inset`;
   screen + MapLibre → `web-map`. Build only what was asked. No product fits, or two do → ask. A product no template
   covers (Typst page, town plan with index, world map with side panel, schematic map) → name it as open (0.11). An
   atlas series is a print product too: `sheet-inset` with `make atlas`.
3. **Check the machine:** `python3 "$S/qgis_run.py" env --tokens design/tokens.json` (from the map folder). Exit 3 =
   no QGIS (*Where this runs*). Install a missing font before building: QGIS replaces it without a word.
4. **Check that the style builds**, before any project exists: `python3 "$S/build_assets.py" design/tokens.json --out design/build`
   (from the map folder). Exit 1 lists the errors and writes nothing: the style goes back to imhof. Exit 0 with
   `maplibre-style.json: not built, give --data-sources` and `styles/*.qml: not built, give --data-sources` is the
   expected result here: those need the data and are built in stage 3. Note a line `not built without QGIS: …`; it
   becomes an open point.

### 1 · Scaffold one project per product

From the map folder; the slug names `<name>.qgz` (lowercase, hyphens: `<map>-sheet`):

```bash
python3 "$S/scaffold.py" --template sheet-inset --tokens design/tokens.json --product <print product> --name <map>-sheet --out sheet
python3 "$S/scaffold.py" --template web-map     --tokens design/tokens.json --product <screen product> --name <map>-web --out web
```

`--crs` defaults to EPSG:25833 (UTM 33N); give the CRS of the area. It never overwrites: if any target exists it
writes nothing, lists the files and exits 1. Read the project's `README.md` once; it is the manual of that template.

### 2 · Data

Fill `data-sources.yaml` (format 1.0; its head comments say what each field means): one stub per content class; merge
classes that share a layer into `classes`, delete what the map does not draw, set `project.extent`. The stubs write
`file: data/prepared/<id>.gpkg`, inside the product folder; point each at the shared folder instead,
`file: ../data/prepared/<id>.gpkg` (it is resolved against the folder of `data-sources.yaml`). `fetch` writes the
layer into `file`/`layer`, `prepare` changes that same file in place. First a sample with few features and one check
line per attribute, then the full fetch. `make fetch` and `make prepare` (`LAYER=<id>` for one layer) run the steps; a `prepare` can
name the model `models/prepare_layer.model3` (reproject, clip, filter, simplify; `CRS` and `EXTENT` under `parameters`, they are
not taken from `project`) instead of shell text. Then:

```bash
make floors AFTER=fetch      # right after the download: an empty or cut-short layer shows here, not on the sheet
make floors AFTER=prepare    # after clip, select, simplify (exit 4: a floor is broken)
make check                   # data-sources.yaml against the tokens: classes, fields, floors (exit 1 on errors)
```

Commands the user runs (data the sandbox cannot reach): bash and zsh, a success criterion in one sentence, one file
per upload request (`references/workflow.md`, *Commands for the user*).

### 3 · Assets

The project builds them from the tokens and its `data-sources.yaml` into its own `design/build/`: build stage 2 of a
sheet, `make style` for a web map. Never edit them; a token change means rebuilding. `make style` prints
`labels off: no glyph builder` when neither `build_pbf_glyphs` nor `npx` is there: an open point, like the other lines
of `references/workflow.md`, *3 · Assets*. The first `make style` and `make glyphs` on a machine with `npx` fetch npm
packages (the style validator, and fontnik without `build_pbf_glyphs`; exact versions in `web_style.py`): ask first,
as before `make vendor`.

### 4 · Build

**Sheet** (`sheet-inset`): `make stage1` … `make stage5`, in order the first time. Each build stage builds from the data
again, writes `stages/<n>.png` and `<name>.qgz`.

**Open every `stages/<n>.png` after its build stage, all five, and the export PNG: a stage whose picture nobody
looked at is not checked.**

Read the exit code of every stage: run it unpiped, or into a log and then the code
(`make stage1 > stage1.log 2>&1; echo "exit $?"`, the same in bash and zsh). After a pipe `$?` is the last
command's code, not make's.

| build stage | adds | look for |
|---|---|---|
| 1 | floors, layers in drawing order, CRS, extent (`frame.json`, else `project.extent`) | `floors hold`, the extent |
| 2 | assets, token variables, styles, ground, themes print / screen / greyscale | `else: <n> feature(s) in <layer>` |
| 3 | labels | names that collide with each other or sit on a line or an edge |
| 4 | layout: main map, inset (when the tokens have an inset rule), legend of what is drawn, scale bar, credit line | furniture covering the map, a legend entry that looks wrong |
| 5 | export: `export/<name>.pdf`, `.png`, `testsheet.pdf`, `testsheet.md`, `export.log` | `(… checked, … failed, … not checked)` |

Write down what each picture shows as a finding with its place; how to judge them and where each kind is fixed:
`references/workflow.md`, *4 · Build* and *5 · Check*.

`make sheet` is build stage 5; `make atlas` a series of sheets; `make frame SHEET=297x210` fits the frame to a drawing
from control points; `make probe BBOX=xmin,ymin,xmax,ymax` renders one area at the sheet's scale.

**Web map** (`web-map`): `make check`, `make style`, `make tiles`, `make glyphs`. `make vendor` downloads MapLibre GL JS
and pmtiles.js (pinned, SHA-256 checked): ask before this first download. `make serve` serves
`http://127.0.0.1:8000/` for the user to open; `index.html` from the disk does not work. Without a browser, or
before `make vendor`, the viewer stays unseen: say so. What can be checked without it (the archive, the server's byte
ranges): `references/workflow.md`, *4 · Build*.

### 5 · Check

| check | how | writes |
|---|---|---|
| test sheet: page size, 50 mm control bar, stroke widths, greyscale page, fonts as outlines | build stage 5 runs it; read `export/testsheet.md`; the reply names the greyscale page and the result | `export/testsheet.pdf`, `.md` |
| symbols: import into a fresh profile, ink and size against the token, colours, fonts | `python3 "$S/check_symbols.py" design/build/qgis-symbols.xml --tokens ../design/tokens.json --out export/symbol-check` | `symbol-check.md`, `symbol-sheet.pdf` |
| greyscale: which classes touch in the data, and whether their greys differ (print products) | `python3 "$S/qgis_run.py" run "$S/greyscale_report.py" --data-sources data-sources.yaml --tokens ../design/tokens.json --out export/greyscale-report.md` | the report |
| data sources and licences | `export/export.log` (licence, attribution, fetch per layer; the `else:` counts); web: the style's source attribution | — |

The legend comes from what the map draws, and an export with a missing or empty layer is refused: both are built in.
**A refusal stops** (exit ≠ 0: a broken floor, a data-sources error, a legend text missing, an empty layer, a refused
frame): fix the cause, run the stage again. **A finding is reported** (exit 0: a `FAIL` or `not checked` line, a symbol
problem, a pair that merges in grey, an `else:` count above 0): go on, and name each finding in the reply with where
it is fixed: the style (a proposal for imhof), the data (`data-sources.yaml`), or the layout (constants in `build_project.py`).
Name the file and the key, not only the file: an `else:` count is fixed in `classes.map` of the layer in `data-sources.yaml`.

### 6 · Proof folder (Andruck)

Renders commits of the map's repository and shows, between neighbours, what changed in red. From the map folder:

```bash
python3 "$S/andruck.py" --commits $(git rev-list --reverse -n 5 HEAD) --build "cd sheet && python3 build_project.py --stage 5" \
        --pdf sheet/export/<name>.pdf --share data --out proof
```

Choose the commits explicitly: here the last five, oldest first. A range like `main..HEAD` is empty when the map's
repository works on `main`.

It unpacks each commit with `git archive` (no worktree), links the ignored `data/` in, and writes `proof/index.html`.
Keep `proof/` out of git.

### 7 · Tutorial and 8 · Handover packages

Not in this version (0.11): the tutorial (one chapter per build stage, menu paths in the English UI) and the
handover packages (`.qlr`, a QGIS Resource Sharing collection, a QField package). Until then name both as open.

### The reply

In this order: what was built (files, per product) → the checks' findings, each with where it is fixed (file and key) → what was
skipped and why (a download not run, a tool missing → `not checked`) → what the user does next (fetch the viewer
libraries, `make serve`, copy `<name>.qgz` to `meine-<name>.qgz` for hand work) → the open points of this version.

For a print product the findings include the test sheet: the reply says that its third page is the main map in greyscale
and what `export/testsheet.md` found (nothing off, or each `FAIL` and `not checked` line with where it is fixed).

## Tools

| tool | command | what for |
|---|---|---|
| `qgis_run.py` | `python3 "$S/qgis_run.py" env [--tokens T]` · `… run script.py …` | QGIS, GDAL, PMTiles, optional tools, missing fonts · run a script with QGIS's Python |
| `build_assets.py` | `python3 "$S/build_assets.py" T --out design/build [--data-sources data-sources.yaml]` | the assets from the tokens; refuses a 0.x or broken file |
| `scaffold.py` | `python3 "$S/scaffold.py" --template sheet-inset\|web-map --tokens T --product NAME --name SLUG --out DIR [--format F] [--scale S]` | a project from a template; never overwrites; `--format`/`--scale` stand in for a brief that leaves them open |
| `datasources.py` | `make check` | `data-sources.yaml` against the tokens |
| `run_steps.py` | `make fetch` · `make prepare` (`LAYER=<id>` for one layer) (`python3 "$S/qgis_run.py" run "$S/run_steps.py" data-sources.yaml fetch\|prepare [--layer ID]`) | runs `fetch` or `prepare` of each layer (shell text, or a processing model through `qgis_process`: scaffold copies `models/prepare_layer.model3` into every project), then its floor |
| `check_floors.py` | `make floors [AFTER=fetch\|prepare]` | least feature counts after each data step |
| `frame_gate.py` | `make frame SHEET=WxH` (`points.csv`) | the frame from control points; refused above 4 mm / 0.2° |
| `build_project.py` (sheet) | `make stage1` … `make stage5` · `make sheet` · `make atlas` · `make probe BBOX=…` | the QGIS project, layout and export |
| `testsheet.py` | in build stage 5; by hand `python3 "$S/testsheet.py" <name>.qgz --layout PRODUCT --tokens T --out export/testsheet.pdf` | the test sheet, measured in the PDF |
| `tutorial.py` | `make tutorial [PUBLIC=1] [CHECK=1]` (`python3 "$S/tutorial.py" --project <name>.qgz [--public] [--check]`) | the stage pictures into `tutorial/img/` (`--public`: rendered again without the layers whose `use` is not `any`), the spots left to fill, the unchecked chapters |
| `handover.py` | `make handover WHAT=qlr\|collection\|qfield [PUBLIC=1] [AUTHOR=…] [FONTS_LICENSED=1]` (`python3 "$S/handover.py" qlr\|collection\|qfield …`) | one `.qlr` per legend group with the data copied beside it (`--public`: without the layers whose `use` is not `any`); a QGIS Resource Sharing collection of the style with its `publish:` verdict; a QField check (SVGs embedded, paths inside the project, fonts) with `qfield/README.md` that points to feldbegehung (no packing); report `handover/handover.md` |
| `check_symbols.py` | `python3 "$S/check_symbols.py" design/build/qgis-symbols.xml --tokens T --out DIR` | symbol check and contact sheet at 1:1 |
| `greyscale_report.py` | `python3 "$S/qgis_run.py" run "$S/greyscale_report.py" --data-sources data-sources.yaml --tokens T [--check]` | touching classes in the data and their greys |
| `tokens_diff.py` | `python3 "$S/tokens_diff.py" meine-<name>.qgz --variables design/build/project-variables.json` | changes to token variables made by hand → proposals for imhof |
| `andruck.py` | `python3 "$S/andruck.py" --commits A B … --build CMD --png\|--pdf FILE [--share DIR] --out DIR` | proof folder: commits rendered, red diff, `index.html` |
| `make_models.py` | `python3 "$S/make_models.py" --out assets/models` (in the skill folder) | rebuilds the model the skill ships, `assets/models/prepare_layer.model3`; only after changing the script |
| `build_tiles.py`, `build_glyphs.py`, `serve.py` (web) | `make tiles` · `make glyphs` · `make serve`; `make style`, `make vendor`, `make web` | PMTiles, glyphs, local server with byte ranges |
| `web_evidence.py` (web) | `make evidence` (`python3 "$S/qgis_run.py" run "$S/web_evidence.py" <web folder>`) | screenshots of the viewer with headless Chromium at three zooms into `evidence/`, each drawn or blank; `not checked: chromium missing` |

`T` is the tokens path as seen from where the command runs (`../design/tokens.json` in a product folder). Purpose,
exit codes and the optional tools (what stays unchecked without each, how to install them): `references/tools.md`.

## Probe mode

imhof calls kanevas in *probe* mode in its stage 6b, before its handover: workflow stages 1–5 (scaffold, data,
assets, build, check) for one area per product, with no proof folder, no tutorial and no handover. Everything
stays in imhof's work folder, and the result is `probe/findings.md` with the outputs of the checks, which imhof turns
into tailoring questions. How, and what to write without QGIS: `references/probe.md`.

## Where this runs

- **Claude Code on Linux** (tested with QGIS 4.4 on Arch): QGIS's Python is found by itself (`/usr/bin/python3`).
- **Windows 11:** QGIS's `python-qgis.bat` is searched in the OSGeo4W and installer folders; set `KANEVAS_QGIS_PYTHON` to it when that finds none; untested (`references/windows.md`).
- **No QGIS** (Claude app, a sandbox; `qgis_run.py env` exits 3): `build_assets.py` writes the portable assets and
  says what it could not build (`not built without QGIS: styles/*.qml, sprite`); the web style is written. `make` and
  `qgis_run.py run` stop with exit 3 there, so call the scripts that need only GDAL directly, when the Python has
  `osgeo` and PyYAML: `python3 build_tiles.py --data-sources data-sources.yaml --out tiles` (with the PMTiles driver),
  `python3 "$S/check_floors.py" data-sources.yaml`, `python3 "$S/greyscale_report.py" --data-sources data-sources.yaml --tokens T`.
  No project, no test sheet, no symbol check: say so.

## References

| file | read when |
|---|---|
| `references/workflow.md` | files that arrive in another shape; stages 0–6 in detail: data commands for the user, judging the pictures, the web map without a browser, refusals and findings |
| `references/build-rules.md` | changing project code (`build_project.py`, a template's constants); arguing why a rule exists |
| `references/tools.md` | a tool's exit codes; an optional tool is missing (`not checked: …`) |
| `references/qgis-goodies.md` | the user works by hand in QGIS (`meine-<name>.qgz`); token variables, themes, atlas |
| `references/probe.md` | imhof stage 6b calls the probe |
| `references/windows.md` | Windows 11 |
| `templates/<template>/README.md` | the manual of a template (it is copied into every project) |
| `README.md` | for people: install, use, tests |
