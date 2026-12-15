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
| **scaffold** (`scaffold.py`, one template per product) | the project folder: build script, Makefile, README, `data-sources.yaml`, `.claude/rules/map-style.md` | once; then it is the project's own code |
| **toolbox** (`scripts/`) | floors, frame gate, test sheet, symbol check, greyscale report, tokens diff, proof folder | stays in the skill |

Rules:

1. **Never build from literals.** Every colour, width and font comes from `tokens.json`. A foreign style (QML/SLD,
   MapLibre JSON, an official catalogue) goes through imhof first, which turns it into tokens (its ways *vector style*
   and *official catalogue*); no style at all → imhof *data first*. A 0.x file (no `formatVersion`) is refused by every
   script with a pointer to imhof's *Migrating a project*.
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
    build_project.py                                         (sheet-inset)
    build_tiles.py  build_glyphs.py  serve.py  index.html  vendor/   (web-map)
    design/build/  stages/  export/  tiles/  glyphs/         generated
    <name>.qgz                  written by the build
    meine-<name>.qgz            the user's: never written
```

- **The files arrive side by side** (`tokens.json`, `symbols/`, a `data-sources.yaml`, data files in one folder): make
  that folder the map folder and sort it (bash and zsh, from the map folder):

  ```bash
  mkdir -p design data/prepared
  mv tokens.json symbols design/          # the style: one copy, never two
  mv <data files> data/prepared/          # by name: zsh stops on a pattern that matches nothing
  ```

  The projects reach the tokens as `../design/tokens.json` (`TOKENS` in their Makefile) and the data as
  `../data/prepared/<file>`. Moving is safe: nothing refers to the old places except a `data-sources.yaml`, whose
  `file:` lines you rewrite anyway (next point).
- **A `data-sources.yaml` exists already** (imhof's long handover, an earlier project, the side-by-side folder): scaffold
  anyway, then copy its `layers:` block over the stub's and write each `file:` relative to the product folder
  (`../data/prepared/<file>.gpkg`). Keep the stub's `project.name`, `crs` and `scale` (scaffold filled them from the
  product); take `project.extent` from the existing file. Keep the old file aside
  (`design/data-sources.handover.yaml`), not in the product folder.
- **`project.name`** is the product's name on purpose: it titles the build log and names the tiles
  (`tiles/<project.name>.pmtiles`). For another name (two maps in one folder), change it in that product's
  `data-sources.yaml`, then `make style` and `make tiles` again (the style points at the file by that name).
- **`fetch` and `prepare` are required and no script runs them:** `check_floors.py` only counts, and build stage 5
  copies `fetch` into `export/export.log` as the record of where the data came from. Replace a placeholder with the
  real commands; when the data was handed over ready, write what produced it (the source and the command, or
  `handed over ready: <who, when>`). A placeholder left in place is what the export log then says.
- **Git:** the proof folder (stage 6) renders commits, so it needs the map folder as a repository with at least two
  commits: `git init` once in the map folder and the `.gitignore` of `references/workflow.md` (*Repository*). Without a
  proof folder git is optional; then leave the folder as it is and say so.
- **Two products draw the same data:** the second takes the first one's `layers:` block and keeps its own `project:`
  block. A change to a layer goes into both.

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
   covers (Typst page, town plan with index, world map with side panel, schematic map) → name it as open (0.11).
3. **Check the machine:** `python3 "$S/qgis_run.py" env --tokens design/tokens.json` (from the map folder). Exit 3 =
   no QGIS (*Where this runs*). Install a missing font before building: QGIS replaces it without a word.
4. **Check that the style builds**, before any project exists: `python3 "$S/build_assets.py" design/tokens.json --out design/build`
   (from the map folder). Exit 1 lists the errors and writes nothing: the style goes back to imhof. Exit 0 with
   `maplibre-style.json: not built, give --data-sources` and `styles/*.qml: not built, give --data-sources` is the
   expected result here: those need the data and are built in stage 3. Note the lines `labels off: no glyph builder`
   and `not built without QGIS: …`; they become open points.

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
classes that share a layer into `classes`, delete what the map does not draw, set `project.extent`. `fetch` writes the
layer into `file`/`layer`, `prepare` changes that same file in place. First a sample with few features and one check
line per attribute, then the full fetch. Then:

```bash
make floors AFTER=fetch      # right after the download: an empty or cut-short layer shows here, not on the sheet
make floors AFTER=prepare    # after clip, select, simplify (exit 4: a floor is broken)
make check                   # data-sources.yaml against the tokens: classes, fields, floors (exit 1 on errors)
```

Commands the user runs (data the sandbox cannot reach): bash and zsh, a success criterion in one sentence, one file
per upload request (`references/workflow.md`, *Commands for the user*).

### 3 · Assets

The project builds them from the tokens and its `data-sources.yaml` into its own `design/build/`: build stage 2 of a
sheet, `make style` for a web map. Never edit them; a token change means rebuilding.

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

Look at each PNG at full size (`stages/3.png` shows the map at 100 dpi; `export/<name>.png` the sheet at 150 dpi)
and write down what you see, each as a finding with its place: a collision, a class that is missing or looks like
another, furniture over the map. Label placement comes from the generated layer styles: there is no setting for it in
`build_project.py`, and `design/build/` is never edited. A collision is therefore a finding to report: the user can
move the label by hand in `meine-<name>.qgz`, the style can change its type or halo (imhof), or the data can carry a
better label field. Furniture placement is project code (the constants at the top of `build_project.py`).

`make sheet` is build stage 5; `make atlas` a series of sheets; `make frame SHEET=297x210` fits the frame to a drawing
from control points; `make probe BBOX=xmin,ymin,xmax,ymax` renders one area at the sheet's scale.

**Web map** (`web-map`): `make check`, `make style`, `make tiles`, `make glyphs`. `make vendor` downloads MapLibre GL JS
and pmtiles.js (pinned, SHA-256 checked): ask before this first download. `make serve` serves
`http://127.0.0.1:8000/` for the user to open; `index.html` from the disk does not work. Without a browser, or
before `make vendor`, the viewer stays unseen: say so. What can be checked without it:

```bash
ogrinfo -so tiles/<project.name>.pmtiles                 # GDAL reads the archive: one layer per data layer
python3 serve.py 8765 & pid=$!; sleep 1
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8765/design/build/maplibre-style.json   # 200
curl -s -o /dev/null -w '%{http_code}\n' -r 0-126 http://127.0.0.1:8765/tiles/<project.name>.pmtiles   # 206: byte ranges work
kill $pid
```

`make style` has already validated the style (`valid (MapLibre style spec)`, or `not checked: npx …`).

### 5 · Check

| check | how | writes |
|---|---|---|
| test sheet: page size, 50 mm control bar, stroke widths, greyscale page, fonts as outlines | build stage 5 runs it; read `export/testsheet.md` | `export/testsheet.pdf`, `.md` |
| symbols: import into a fresh profile, ink and size against the token, colours, fonts | `python3 "$S/check_symbols.py" design/build/qgis-symbols.xml --tokens ../design/tokens.json --out export/symbol-check` | `symbol-check.md`, `symbol-sheet.pdf` |
| greyscale: which classes touch in the data, and whether their greys differ (print products) | `python3 "$S/qgis_run.py" run "$S/greyscale_report.py" --data-sources data-sources.yaml --tokens ../design/tokens.json --out export/greyscale-report.md` | the report |
| data sources and licences | `export/export.log` (licence, attribution, fetch per layer; the `else:` counts); web: the style's source attribution | — |

The legend comes from what the map draws, and an export with a missing or empty layer is refused: both are built in.
**A refusal stops** (exit ≠ 0: a broken floor, a data-sources error, a legend text missing, an empty layer, a refused
frame): fix the cause, run the stage again. **A finding is reported** (exit 0: a `FAIL` or `not checked` line, a symbol
problem, a pair that merges in grey, an `else:` count above 0): go on, and name each finding in the reply with where
it is fixed: the style (a proposal for imhof), the data (`data-sources.yaml`), or the layout (constants in `build_project.py`).

### 6 · Proof folder (Andruck)

Renders commits of the map's repository and shows, between neighbours, what changed in red. From the map folder:

```bash
python3 "$S/andruck.py" --commits $(git rev-list --reverse main..HEAD) --build "cd sheet && python3 build_project.py --stage 5" \
        --pdf sheet/export/<name>.pdf --share data --out proof
```

It unpacks each commit with `git archive` (no worktree), links the ignored `data/` in, and writes `proof/index.html`.
Keep `proof/` out of git.

### 7 · Tutorial and 8 · Handover packages

Not in this version (0.11): the tutorial (one chapter per build stage, menu paths in the English UI) and the
handover packages (`.qlr`, a QGIS Resource Sharing collection, a QField package). Until then name both as open.

### The reply

In this order: what was built (files, per product) → the checks' findings, each with where it is fixed → what was
skipped and why (a download not run, a tool missing → `not checked`) → what the user does next (fetch the viewer
libraries, `make serve`, copy `<name>.qgz` to `meine-<name>.qgz` for hand work) → the open points of this version.

## Tools

| tool | command | what for |
|---|---|---|
| `qgis_run.py` | `python3 "$S/qgis_run.py" env [--tokens T]` · `… run script.py …` | QGIS, GDAL, PMTiles, optional tools, missing fonts · run a script with QGIS's Python |
| `build_assets.py` | `python3 "$S/build_assets.py" T --out design/build [--data-sources data-sources.yaml]` | the assets from the tokens; refuses a 0.x or broken file |
| `scaffold.py` | `python3 "$S/scaffold.py" --template sheet-inset\|web-map --tokens T --product NAME --name SLUG --out DIR` | a project from a template; never overwrites |
| `datasources.py` | `make check` | `data-sources.yaml` against the tokens |
| `check_floors.py` | `make floors [AFTER=fetch\|prepare]` | least feature counts after each data step |
| `frame_gate.py` | `make frame SHEET=WxH` (`points.csv`) | the frame from control points; refused above 4 mm / 0.2° |
| `build_project.py` (sheet) | `make stage1` … `make stage5` · `make sheet` · `make atlas` · `make probe BBOX=…` | the QGIS project, layout and export |
| `testsheet.py` | in build stage 5; by hand `python3 "$S/testsheet.py" <name>.qgz --layout PRODUCT --tokens T --out export/testsheet.pdf` | the test sheet, measured in the PDF |
| `check_symbols.py` | `python3 "$S/check_symbols.py" design/build/qgis-symbols.xml --tokens T --out DIR` | symbol check and contact sheet at 1:1 |
| `greyscale_report.py` | `python3 "$S/qgis_run.py" run "$S/greyscale_report.py" --data-sources data-sources.yaml --tokens T [--check]` | touching classes in the data and their greys |
| `tokens_diff.py` | `python3 "$S/tokens_diff.py" meine-<name>.qgz --variables design/build/project-variables.json` | changes to token variables made by hand → proposals for imhof |
| `andruck.py` | `python3 "$S/andruck.py" --commits A B … --build CMD --png\|--pdf FILE [--share DIR] --out DIR` | proof folder: commits rendered, red diff, `index.html` |
| `build_tiles.py`, `build_glyphs.py`, `serve.py` (web) | `make tiles` · `make glyphs` · `make serve`; `make style`, `make vendor`, `make web` | PMTiles, glyphs, local server with byte ranges |

`T` is the tokens path as seen from where the command runs (`../design/tokens.json` in a product folder). Purpose,
exit codes and the optional tools (what stays unchecked without each, how to install them): `references/tools.md`.

## Probe mode

imhof calls kanevas in *probe* mode in its stage 6b, before its handover: workflow stages 1–5 (scaffold, data,
assets, build, check) for one area per product, with no proof folder, no tutorial and no handover. Everything
stays in imhof's work folder, and the result is `probe/findings.md` with the outputs of the checks, which imhof turns
into tailoring questions. How, and what to write without QGIS: `references/probe.md`.

## Where this runs

- **Claude Code on Linux** (tested with QGIS 4.4 on Arch): QGIS's Python is found by itself (`/usr/bin/python3`).
- **Windows 11:** set `KANEVAS_QGIS_PYTHON` to QGIS's `python-qgis.bat`; untested (`references/windows.md`).
- **No QGIS** (Claude app, a sandbox; `qgis_run.py env` exits 3): `build_assets.py` writes the portable assets and
  says what it could not build (`not built without QGIS: styles/*.qml, sprite`); the web style is written, tiles need
  GDAL's `osgeo` with the PMTiles driver. No project, no test sheet, no symbol check: say so.

## References

| file | read when |
|---|---|
| `references/workflow.md` | stages 0–6 in detail: data commands for the user, reading the outputs, refusals and findings, the reply |
| `references/build-rules.md` | changing project code (`build_project.py`, a template's constants); arguing why a rule exists |
| `references/tools.md` | a tool's exit codes; an optional tool is missing (`not checked: …`) |
| `references/qgis-goodies.md` | the user works by hand in QGIS (`meine-<name>.qgz`); token variables, themes, atlas |
| `references/probe.md` | imhof stage 6b calls the probe |
| `references/windows.md` | Windows 11 |
| `templates/<template>/README.md` | the manual of a template (it is copied into every project) |
| `README.md` | for people: install, use, tests |
