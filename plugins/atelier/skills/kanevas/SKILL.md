---
name: kanevas
description: "Builds a map in an existing style: from an imhof tokens.json (format 1.0) and data, a QGIS print product (sheet, town plan with street index, atlas with register) with PDF and test sheet, or a MapLibre web map with PMTiles, and checks them (test print in colour and grey, symbol check, greyscale report, web screenshots, proof folder); then a tutorial and handover packages (.qlr, Resource Sharing, QField check). Use for „mach diese Karte im Stil von …“, „bau die Karte aus diesem Stil“, „Karte in QGIS aus tokens.json“, „bau das Blatt und die Webkarte“, „Stadtplan mit Straßenverzeichnis“, “build the map from these tokens”, a kickoff or handover from imhof, a test print or proof (Andruck), hand edits in QGIS read back as style proposals, and imhof's probe (stage 6b). NOT for: distilling a style or turning a foreign QML/MapLibre style into tokens (imhof), geodata (geodaten-quellen), statistics (statistik-quellen), image look (bildlook), packing for QField (feldbegehung)."
---

# kanevas: build a map in an existing style

A style that imhof distilled (`tokens.json`, format 1.0) and data become **a map**: a QGIS project with a print
layout, its PDF and a test sheet, or a MapLibre web map with PMTiles tiles. imhof derives the style; kanevas builds
with it. Three kinds of things, kept apart:

| kind | what | how often |
|---|---|---|
| **assets from the tokens** (`build_assets.py`) | style library, layer styles (`.qml`, with a greyscale twin), palette, token project variables, MapLibre style and sprite, Typst tokens, font list | every build, into `design/build/` of the project; never edited |
| **scaffold** (`scaffold.py`, one template per product) | the project folder: build script, Makefile, README, `data-sources.yaml`, `models/prepare_layer.model3`, `.claude/rules/map-style.md`, and for a print template the chapters of `tutorial/` | once; then it is the project's own code |
| **toolbox** (`scripts/`) | data steps, floors, frame gate, test sheet, symbol check, greyscale report, tokens diff, proof folder, tutorial pictures, handover packages, web evidence | stays in the skill |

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
<map>/                          the map's folder; a git repository when a proof folder is wanted (it renders commits)
  .claude/rules/map-style.md    the map rule, written by scaffold.py when the tokens lie in design/ (kept when it exists)
  design/tokens.json            the style, as imhof hands it over
  design/symbols/               the SVGs the tokens name (pattern tiles, special symbols): they travel with tokens.json
  data/prepared/                fetched and prepared data, shared by the products; keep it out of git
  <product>/                    one project folder per product, made by scaffold.py
    data-sources.yaml  Makefile  README.md  .claude/rules/map-style.md
    models/prepare_layer.model3   the prepare model (make prepare)
    build_project.py  tutorial/                              (sheet-inset, town-plan, atlas)
    build_tiles.py  build_glyphs.py  serve.py  index.html  vendor/   (web-map)
    design/build/  stages/  export/  handover/  tiles/  glyphs/  evidence/   generated
    <name>.qgz                  written by the build
    meine-<name>.qgz            the user's: never written
```

**Files that arrive side by side** (`tokens.json`, `symbols/`, a `data-sources.yaml` and data in one folder): that folder
is the map folder; sort it before anything else, so that `--tokens design/tokens.json` holds:

```bash
mkdir -p design data/prepared
mv tokens.json symbols design/
mv <data files> data/prepared/                         # by name
mv data-sources.yaml design/data-sources.handover.yaml # an existing one: its layers go into the scaffolded file (stage 2)
```

An existing `data-sources.yaml` is merged by hand after scaffolding (no tool does it), and the other cases
(`project.name`, `git init`, two products on the same data): `references/workflow.md`, *Where things go*.

## Workflow

```
0 take over ─► 1 scaffold ─► 2 data ─► 3 assets ─► 4 build ─► 5 check ─► 6 proof folder ─► 7 tutorial ─► 8 handover
```

**Task list:** one task per stage and product. Stage 6 runs when a proof is wanted and the map folder is a git repository
with commits to compare; stage 7 runs for every print product (a web map has no tutorial: its README is enough); stage 8
only for the packages the brief or the user asks for. A stage that does not run is closed as skipped with its reason, and
the reply names it. Details per stage: `references/workflow.md`.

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
2. **Choose the products and their templates.** The user's words name them (“das Blatt” = a print product, “die
   Webkarte” = a screen product, “Stadtplan”, “Atlas”); `--product` takes the product's `name` verbatim. The template
   follows the kind of map the words name, the product's medium and tool:

   | asked for | medium + tool | template |
   |---|---|---|
   | a sheet (with an inset when the tokens have an inset rule) | print + QGIS | `sheet-inset` |
   | a town plan with a grid and a street index (“Stadtplan mit Straßenverzeichnis”) | print + QGIS | `town-plan` |
   | a series of sheets with an overview and a register (“Atlas”, “Kartenwerk”) | print + QGIS | `atlas` |
   | a plain series of sheets (no overview page, no register) | print + QGIS | `sheet-inset` with `make atlas` |
   | a web map | screen + MapLibre | `web-map` |

   A town plan or an atlas is a print product of the brief: with one print product (QGIS) take it, its format and scale,
   and say so in the reply; with several, ask which. Build only what was asked. No product fits, or two do → ask. A world
   map with a side panel, a schematic map or a Typst page has no template yet (they come from trial runs): name it as open
   and build nothing for it. `references/workflow.md`, *Products and templates*, says how the templates differ.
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
python3 "$S/scaffold.py" --template town-plan   --tokens design/tokens.json --product <print product> --name <map>-plan  --out plan
python3 "$S/scaffold.py" --template atlas       --tokens design/tokens.json --product <print product> --name <map>-atlas --out atlas
python3 "$S/scaffold.py" --template web-map     --tokens design/tokens.json --product <screen product> --name <map>-web --out web
```

`--crs` defaults to EPSG:25833 (UTM 33N); give the CRS of the area. It never overwrites: if any target exists it
writes nothing, lists the files and exits 1. Read the project's `README.md` once; it is the manual of that template.
A print template also gets `tutorial/` (stage 7).

### 2 · Data

Fill `data-sources.yaml` (format 1.0; its head comments say what each field means): one stub per content class; merge
classes that share a layer into `classes`, delete what the map does not draw, set `project.extent`. The stubs write
`file: data/prepared/<id>.gpkg`, inside the product folder; point each at the shared folder instead,
`file: ../data/prepared/<id>.gpkg` (it is resolved against the folder of `data-sources.yaml`). `fetch` writes the
layer into `file`/`layer`, `prepare` changes that same file in place. First a sample with few features and one check
line per attribute, then the full fetch. `make fetch` and `make prepare` (`LAYER=<id>` for one layer) run the steps, each
followed by its floor; a `prepare` is shell text or names the model `models/prepare_layer.model3` (reproject, clip, filter,
simplify): every model layer names `CRS` and `EXTENT` under `parameters`, they are not taken from `project` (the project
README, *The data steps and the prepare model*). `fetch` is shell text that `make fetch` runs, and `export/export.log`
records it per layer:

- **real:** the commands that download and convert the data;
- **handed over:** the data came ready and the user said from whom: the line `echo handed over ready: <who>, <when>`
  under `fetch: |`, where the stub has its commands (`echo handed over ready: Jan, 2026-12-17, as mini.gpkg`; only
  letters, digits, spaces, commas, colons, dots and hyphens, so bash and Windows' cmd both just print it). As a one-line
  value it needs quotes, `fetch: "echo handed over ready: …"`: unquoted, YAML reads `ready: ` as a key and `make check`
  stops;
- **placeholder:** any other `fetch` that writes nothing (`echo placeholder …`): unknown origin. The stub's own
  `<shell commands …>` is no command at all and fails in `make fetch`: replace it with one of the three.

A placeholder or handed-over `fetch` writes nothing: with the file in place its floor line says `ok` (the floor counts what
already lay there), without it the step stops (`error: layer <id>: cannot open …`, exit 1), and a file that is too short
breaks the floor (exit 4). The reply says per placeholder layer in plain words: “`fetch` of <id> is a placeholder: nothing
was downloaded; the data is the file that was there”, and asks where the data came from. Then:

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

**Print** (`sheet-inset`, `town-plan`, `atlas`): `make stage1` … `make stage5`, in order the first time. Each build stage
builds from the data again, writes `stages/<n>.png` and `<name>.qgz`; from stage 4 on a product of several pages (a town
plan's index page, an atlas's sheets) also `stages/<n>_2.png`, ….

**Open every `stages/<n>.png` after its build stage, all five, every later page `<n>_2.png`, …, and every export PNG: a
stage or page whose picture nobody looked at is not checked.** An atlas has pictures only of its sheets; look at the
overview and the register by rastering their PDFs into a temp folder outside the project
(`pdftoppm -r 100 -png export/<name>-overview.pdf <tmp>/overview`, the same for `export/<name>-index.pdf`); without
`pdftoppm` the reply names them as not looked at.

Read the exit code of every stage: run it unpiped, or into a log and then the code
(`make stage1 > stage1.log 2>&1; echo "exit $?"`, the same in bash and zsh). After a pipe `$?` is the last
command's code, not make's.

| build stage | adds | look for |
|---|---|---|
| 1 | floors, layers in drawing order, CRS, extent (`frame.json`, else `project.extent`; a town plan grows `project.extent` to page 1) | `floors hold`, the extent; town plan: `extent grown …`, `data ends inside the frame …` |
| 2 | assets, token variables, styles, ground, themes print / screen / greyscale | `else: <n> feature(s) in <layer>` |
| 3 | labels | names that collide with each other or sit on a line or an edge |
| 4 | layout: main map, inset (when the tokens have an inset rule), legend of what is drawn, scale bar, credit line; town plan: grid and index page; atlas: overview, sheets, register | furniture covering the map, a legend entry that looks wrong; the `stage 4:` line (`grid 7 x 5, index 7 names (1 feature without a name)`, `atlas of 6 sheets`); town plan: `not labelled on the map: …` |
| 5 | export: `export/<name>.pdf` (atlas: three PDFs, joined with `pdfunite`), a PNG per page, `testsheet.pdf`, `testsheet.md`, `export.log` | `(… checked, … failed, … not checked)` |

Write down what each picture shows as a finding with its place; how to judge them and where each kind is fixed:
`references/workflow.md`, *4 · Build* and *5 · Check*.

`make sheet` is build stage 5 (in the `atlas` template also `make atlas`); in `sheet-inset`, `make atlas` is a plain
series of sheets; the `town-plan` has no `make atlas`. `make frame SHEET=<w>x<h>` fits the frame to a drawing from
control points (SHEET is the size of the map on paper, not of the page, and in an atlas the whole series: README of the
town plan or atlas, *The map frame*); `make probe BBOX=xmin,ymin,xmax,ymax` renders one area at the sheet's scale. The
index of a town plan and the register of an atlas list every named feature; the map shows only the labels QGIS could
place, so a name in the index but not on the map is a label finding (stage 3). The title of a town plan or atlas is
`PRODUCT` in `build_project.py` (the brief's product name, also the layout's): a generic one like “Sheet” is a finding.
The town plan's map grows to fill page 1 (`FILL_PAGE`); `data ends inside the frame …` and `not labelled on the map: …`
are findings for the reply, each with its fix, and a near-empty index page is a short index: `references/workflow.md`,
*4 · Build* (*Town plan*, *Town plan, empty space*).

**Web map** (`web-map`): `make check`, `make style`, `make tiles` (tippecanoe when installed, else GDAL),
`make glyphs`. `make vendor` downloads MapLibre GL JS and pmtiles.js (pinned, SHA-256 checked): ask before this first
download. Then `make evidence`: headless Chromium screenshots the viewer at the lowest, middle and highest zoom into
`evidence/z<zoom>.png` with `evidence/evidence.md`, each `drawn` or `looks blank` (exit 1). **Open the pictures**; the
reply names them, or `not checked: chromium missing`. A viewer from kanevas 0.10 is refused (no `hash: true`; the fix:
`references/workflow.md`, *Evidence*). `make serve` serves `http://127.0.0.1:8000/` for the user to open; `index.html`
from the disk does not work. Before `make vendor` the viewer stays unseen: say so. What can be checked without it (the
archive, the server's byte ranges): `references/workflow.md`, *4 · Build*.

### 5 · Check

| check | how | writes |
|---|---|---|
| test sheet: page size, 50 mm control bar, stroke widths, greyscale page, fonts as outlines | build stage 5 runs it; read `export/testsheet.md`; open the greyscale page (the last page); the reply names it and the result | `export/testsheet.pdf`, `.md` |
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

Renders commits of the map's repository and shows, between neighbours, what changed in red. It needs a git repository
with at least two commits that changed the map; the user who wants no git or no proof gets none (skipped, said in the
reply). From the map folder:

```bash
python3 "$S/andruck.py" --commits $(git rev-list --reverse -n 5 HEAD) --build "cd sheet && python3 build_project.py --stage 5" \
        --pdf sheet/export/<name>.pdf --share data --out proof
```

Choose the commits explicitly: here the last five, oldest first. A range like `main..HEAD` is empty when the map's
repository works on `main`.

It unpacks each commit with `git archive` (no worktree), links the ignored `data/` in, and writes `proof/index.html`.
Keep `proof/` out of git.

### 7 · Tutorial (print products)

`scaffold.py` wrote the chapters into `tutorial/`: one per build stage, then 06 work by hand, 07 the prepare model, 08 the
handover, and a template's own chapter after 04 (town plan `04b-grid-and-index.md`, atlas `04b-sheets-and-register.md`).
After build stage 5, from the product folder:

1. `make tutorial`: copies `stages/<n>.png` to `tutorial/img/stage-<n>.png` (the first page of each stage; a later page
   such as the town plan's `stage-4_2.png` when a chapter links it) and lists per chapter the spots left to fill and
   `unchecked: <n> chapter(s)`.
2. Fill every `<!-- fill: … -->`: replace the whole comment with two to four sentences in English (the language of the
   chapters) that say what the comment asks about this map, from the picture you opened and the build log: the real
   classes, names and cells, written as in the data (`Ährenweg`). No menu path of your own. Chapters 06 and 08 have
   no spot. The reply to the user stays in the user's language. The chapters are English, with the menu paths of
   QGIS's English UI: a user who writes in another language is told that the tutorial is in English.
3. `make tutorial CHECK=1`: exit 1 while a spot is open or a picture is missing.

A tutorial others will see (public): `make tutorial PUBLIC=1 CHECK=1`, which renders the pictures again without the layers
whose `use` is not `any`; a plain `make tutorial` afterwards copies the private pictures back. Projects made before
kanevas 0.11 lack the legend record of stage 4, town plans made before 0.12 its index record: until stage 4 is built
again, their public stage-4 picture keeps a hidden layer's legend entry, and page 2, where a chapter links it, is an error line.

**The tutorial stays unchecked.** Every chapter begins with the *Unchecked* line; never delete it yourself: nobody has
clicked through its menu paths in QGIS 4.4 yet, and the paths marked (new) are not even in kanevas's own notes; never call
any of them verified. The reply says that the tutorial is unchecked until the user has clicked through it and deleted
the line. Details:
`references/workflow.md`, *7 · Tutorial*.

### 8 · Handover packages

Only the packages the brief or the user asks for, each with `make handover WHAT=<package>` from a print product folder
into `handover/`, with its section in `handover/handover.md`:

| package | what | before |
|---|---|---|
| `qlr` | `handover/layers/<group>.qlr` per legend group, the data copied beside them | for people outside the project: `PUBLIC=1` (leaves out layers whose `use` is not `any`, named in a line) |
| `collection` | a QGIS Resource Sharing repository of the style (no data), with a preview without limited layers | rights: `publish: allowed\|ask\|no`; check the font licences, then `FONTS_LICENSED=1`; `AUTHOR="…"` |
| `qfield` | a check (SVGs embedded, paths inside the project, fonts for the device) and `handover/qfield/README.md`; packs nothing | the packing is the skill feldbegehung (feld plugin); its sections: `references/workflow.md`, *8 · Handover* |

**Rights before anything public:** before a package leaves the project, read each layer's `licence` and `use` and the
`publish:` line: `ask` → ask the user (who the map is for, the font licences) before the collection is shared; `no` → it
is not shared (the source is protected). The collection hands on the style itself, so it says `ask` also for a style
without `source` (data first, text brief), which needed no question for the map in 0 · Take over. The reply names the
verdict, whether `PUBLIC=1` was used, and every layer left out. When the map has a print knockout and `qlr` is handed
over, the reply says that the knockout is lost when the files are loaded into another project (QGIS gives the layers new
ids; set it by hand there, `references/qgis-goodies.md`). Details: `references/workflow.md`, *8 · Handover*.

### The reply

In this order: what was built (files, per product; the tutorial and the handover packages) → the checks' findings, each
with where it is fixed (file and key) → what was skipped and why (a stage not asked for, a download not run, a tool
missing → `not checked`) → what the user does next (fetch the viewer libraries, `make serve`, copy `<name>.qgz` to
`meine-<name>.qgz` for hand work, click through the tutorial). A product asked for that has no template yet (world map
with a side panel, schematic map, Typst page) is named as open.

For a print product the findings include the test sheet: the reply says that its last page is the main map in greyscale
(page 3 of a sheet or an atlas, page 4 of a town plan with one index page) and what `export/testsheet.md` found (nothing
off, or each `FAIL` and `not checked` line with where it is fixed). With a tutorial the reply says it is unchecked; for a
web map it names the evidence pictures, or why there are none.

## Tools

| tool | command | what for |
|---|---|---|
| `qgis_run.py` | `python3 "$S/qgis_run.py" env [--tokens T]` · `… run script.py …` | QGIS, GDAL, PMTiles, optional tools, missing fonts · run a script with QGIS's Python |
| `build_assets.py` | `python3 "$S/build_assets.py" T --out design/build [--data-sources data-sources.yaml]` | the assets from the tokens; refuses a 0.x or broken file |
| `scaffold.py` | `python3 "$S/scaffold.py" --template sheet-inset\|town-plan\|atlas\|web-map --tokens T --product NAME --name SLUG --out DIR [--format F] [--scale S]` | a project from a template; never overwrites; `--format`/`--scale` stand in for a brief that leaves them open |
| `datasources.py` | `make check` | `data-sources.yaml` against the tokens |
| `run_steps.py` | `make fetch` · `make prepare` (`LAYER=<id>` for one layer) (`python3 "$S/qgis_run.py" run "$S/run_steps.py" data-sources.yaml fetch\|prepare [--layer ID]`) | runs `fetch` or `prepare` of each layer (shell text, or a processing model through `qgis_process`: scaffold copies `models/prepare_layer.model3` into every project), then its floor |
| `check_floors.py` | `make floors [AFTER=fetch\|prepare]` | least feature counts after each data step |
| `frame_gate.py` | `make frame SHEET=WxH` (`points.csv`) | the frame from control points; refused above 4 mm / 0.2° |
| `build_project.py` (sheet-inset, town-plan, atlas) | `make stage1` … `make stage5` · `make sheet` · `make atlas` (sheet-inset, atlas) · `make probe BBOX=…` | the QGIS project, layout and export |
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
- **Windows 11:** QGIS's `python-qgis.bat` is searched in the OSGeo4W and installer folders; set `KANEVAS_QGIS_PYTHON`
  to it when that finds none; untested (`references/windows.md`).
- **No QGIS** (Claude app, a sandbox; `qgis_run.py env` exits 3): `build_assets.py` writes the portable assets and
  says what it could not build (`not built without QGIS: styles/*.qml, sprite`); the web style is written. `make` and
  `qgis_run.py run` stop with exit 3 there, so call the scripts that need only GDAL directly, when the Python has
  `osgeo` and PyYAML: `python3 build_tiles.py --data-sources data-sources.yaml --out tiles` (with the PMTiles driver),
  `python3 "$S/check_floors.py" data-sources.yaml`, `python3 "$S/greyscale_report.py" --data-sources data-sources.yaml --tokens T`.
  No project, no test sheet, no symbol check: say so.

## References

| file | read when |
|---|---|
| `references/workflow.md` | files that arrive in another shape; how the templates differ; stages 0–8 in detail: data commands for the user, judging the pictures, the web map and its evidence, refusals and findings, filling the tutorial, the handover packages |
| `references/build-rules.md` | changing project code (`build_project.py`, a template's constants); arguing why a rule exists |
| `references/tools.md` | a tool's exit codes; an optional tool is missing (`not checked: …`) |
| `references/qgis-goodies.md` | the user works by hand in QGIS (`meine-<name>.qgz`); token variables, themes, atlas, the processing model, loading the handover packages |
| `references/probe.md` | imhof stage 6b calls the probe |
| `references/windows.md` | Windows 11 |
| `templates/<template>/README.md` | the manual of a template (it is copied into every project) |
| `README.md` | for people: install, use, tests |
