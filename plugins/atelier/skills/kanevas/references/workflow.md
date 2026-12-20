# Workflow in detail

SKILL.md has the stages and their commands; this file has what they leave open. `S` is the skill's `scripts/`
folder, `T` the tokens path as seen from where a command runs (`../design/tokens.json` in a product folder).

## Where things go

The layout is in SKILL.md (*Where things go*). Cases that do not start from it:

- **The files arrive side by side** (`tokens.json`, `symbols/`, a `data-sources.yaml`, data files in one folder): make
  that folder the map folder and sort it with the commands in SKILL.md, *Where things go* (bash and zsh): the style
  into `design/` (one copy, never two), the data by name into `data/prepared/` (zsh stops on a pattern that matches
  nothing), an existing `data-sources.yaml` aside. The projects reach the tokens as `../design/tokens.json` (`TOKENS`
  in their Makefile) and the data as `../data/prepared/<file>`. Moving is safe: nothing refers to the old places
  except a `data-sources.yaml`, whose `file:` lines you rewrite anyway (next point).
- **A `data-sources.yaml` exists already** (imhof's long handover, an earlier project, the side-by-side folder):
  scaffold anyway, then merge by hand in an editor (no tool merges two files): replace the stub's whole `layers:` list
  with the old file's and write each `file:` relative to the product folder (`../data/prepared/<file>.gpkg`). Keep the
  stub's `project.name`, `crs` and `scale` (scaffold filled them from the product); take `project.extent` from the
  existing file. Keep the old file aside (`design/data-sources.handover.yaml`), not in the product folder.
- **`project.name`** is the product's name on purpose: it titles the build log and names the tiles
  (`tiles/<project.name>.pmtiles`). For another name (two maps in one folder), change it in that product's
  `data-sources.yaml`, then `make style` and `make tiles` again (the style points at the file by that name).
- **`fetch` and `prepare` are required:** `make fetch` and `make prepare` (`LAYER=<id>` for one layer; `run_steps.py`) run them
  and check the floor after each; build stage 5 copies `fetch`, the `use` of each layer and a model `prepare` (path and
  parameters) into `export/export.log` as the record of where the data came from. Replace a placeholder with the real
  commands; when the data was handed over ready, write the handed-over `echo` line under `fetch: |` (SKILL.md,
  *2 · Data*: a form bash and cmd both run; on one line it needs quotes). Who handed it over is the user's to say:
  until they do, the placeholder stays, the export log says so, and the reply names it as an open point.
- **Git:** needed only for the proof folder (stage 6 renders commits): `git init` and the `.gitignore` in
  *1 · Scaffold*, *Repository*. Without a proof folder git is optional; leave the folder as it is, close stage 6 as
  skipped and say so.
- **Two products draw the same data:** the second takes the first one's `layers:` block and keeps its own `project:`
  block. A change to a layer goes into both.

## 0 · Take over

**What the tokens must say** (the contract with imhof, format 1.0), and what to ask when it is missing:

| where in `$extensions["de.sternprodukt"]` | needed for | missing → |
|---|---|---|
| `formatVersion: "1.0"` | `build_assets.py`, `scaffold.py`, `build_glyphs.py` and the builds that run them | refused (exit 1): imhof migrates the file |
| `tailoring.brief.products[]`: `name`, `medium`, `tool`, `format`, `scale` | the template, the page, the scale or zoom range | ask; a print product needs a scale like `1:25000` and a format like `A4 landscape` or `420x297 mm`, a screen product a zoom range like `zoom 12 to 16` |
| `content.<class>`: `symbol`, `legend` | the layer stubs, the legend | a class without `symbol` is refused by `build_assets.py`; a drawn class without a legend text stops build stage 4 |
| `source.rights` / the brief's rights | the credit line, whether images may be public | ask before anything is published |
| `inset` (optional) | the inset of a sheet | no inset; say so |
| `print.paper`, `print.greyscale` | ground colour in print, the greyscale check | unprinted paper; greyscale checked |

**Products and templates.** One project folder per product. The product's `name` is the layout's name in QGIS and
the `--product` of `scaffold.py`, written exactly as in the brief. `scaffold.py` refuses a product whose medium does not
fit the template (print for `sheet-inset`, `town-plan` and `atlas`, screen for `web-map`) and lists the products the
tokens have. The brief names products by medium, format and scale, rarely by kind: the kind (“Stadtplan”, “Atlas”) comes
from the user's words and chooses the template, the product gives format and scale. The three print templates share
build stages 1 to 3 and 5; stage 4 differs:

| template | stage 4 lays out | export (stage 5) | its own tutorial chapter |
|---|---|---|---|
| `sheet-inset` | one page: map, inset (with an inset rule), band of legend, scale bar, credit line; `make atlas`: one page per sheet of a grid, the inset as overview | `export/<name>.pdf`, `<name>.png` | — |
| `town-plan` | page 1 the map with a grid of letters and numbers (A1 top left, cells of about `CELL_MM`); page 2 title, band and the street index; a long index runs on over more pages | `export/<name>.pdf`, a PNG per page | `04b-grid-and-index.md` |
| `atlas` | three layouts: `<product> overview` (the area with the sheet cut and page numbers), `<product>` (one sheet per page, grid, neighbour pages at the edges, band), `<product> index` (the register: name → page and cell) | `<name>-overview.pdf`, `-sheets.pdf`, `-index.pdf`; with `pdfunite` also `<name>.pdf`; a PNG per sheet | `04b-sheets-and-register.md` |

The index and the register take the names of the layers with `labels` (or of `INDEX_LAYERS` in `build_project.py`), merge
equal names, sort by DIN 5007-1 (`Ä` as `A`, `ß` as `ss`) and count a feature without a name in the log. The geometry of
each template (margins, cell size, columns, band) is constants at the top of its `build_project.py`; the project README
names them.

**The style check** (`build_assets.py` without `--data-sources`, into `<map>/design/build/`) is a gate before the
projects: it refuses a 0.x file and any error of the tokens (a symbol whose form, layers or layer keys no library
can draw among them), the zoom rule or the project variables, and writes nothing then. Its output also serves the user directly: `qgis-symbols.xml` for QGIS's style manager, `palette.gpl`,
`fonts.md` (the families the map needs).

## 1 · Scaffold

- From the map folder, `--out <product folder>` and `--tokens design/tokens.json`: the Makefile then reaches the
  tokens as `../design/tokens.json`. A tokens path outside the map folder works too (the Makefile holds the relative
  path, or the absolute one on another drive), but keeps the style apart from the map's repository.
- `--crs`: the CRS of the area, metric (EPSG:25832 or 25833 in Germany, the national grid elsewhere). The stubs and
  `project.crs` take it.
- Nothing is overwritten. To start over, the user deletes the folder (never Claude, when it holds `meine-*`).
- `scaffold.py` writes `.claude/rules/map-style.md` into the project: the rule for later sessions there, and once more
  into the map folder when the tokens lie in `design/` (a rule already there is kept: `kept … (exists)`). It also writes
  `models/prepare_layer.model3`, the model a `prepare` step can name (`make prepare`), and for a print template the
  chapters of `tutorial/` (stage 7).
- The project holds the absolute path of this kanevas's `scripts/` (in the build scripts and the Makefile). After an
  update of kanevas, or on another machine, the builds stop with `kanevas scripts not found at …: set KANEVAS_SCRIPTS to
  the scripts/ folder of the installed kanevas`. Set `KANEVAS_SCRIPTS` to the `scripts/` folder of the kanevas running now
  (the folder of `scaffold.py`) and say so; the project's README (*When kanevas moves*) tells the user how to make it last.

**Repository.** The map folder is one git repository when a proof folder is wanted (stage 6 needs at least two
commits): `git init` once in the map folder, then this `.gitignore`, which keeps the generated and the fetched out:

```
data/
design/build/
*/design/build/
*/stages/
*/export/
*/tiles/
*/glyphs/
*/evidence/
*/handover/
*/vendor/*.js
*/vendor/*.css
*/vendor/LICENSE-*
proof/
```

`<name>.qgz` is rebuilt by every build: commit it only when the user wants the built project in the history.
`meine-<name>.qgz` is the user's decision.

## 2 · Data

**Filling `data-sources.yaml`:**

- Each stub is one content class. A data layer that carries several classes (land cover with a `kind` field)
  becomes one layer with `classes`: `field`, `map` (value → class) and `else` (the visible class for every other value).
  Values that YAML reads as another type (`no`, `yes`, `007`) go in quotes.
- `fields` is the field contract: only these attributes reach the styles and the tiles. A field the style reads must
  be listed.
- `file:` is relative to the folder of `data-sources.yaml`: `../data/prepared/<id>.gpkg` when the data is shared
  between products. The `fetch` and `prepare` commands run in that folder too.
- `licence` and `attribution` are required; a layer without a known licence is not used. The credit line is the
  provider's, word for word; it goes onto the sheet and into the web style's attribution.
- `floor`: the least number of features after `fetch` and after `prepare` (both count the same `file`/`layer`). A
  layer that may be empty on this sheet goes into `MAY_BE_EMPTY` in `build_project.py`, not under floor 0.
- `project.extent`: four numbers in the project CRS. For a sheet, the area at the sheet's scale must fit the page
  (build stage 4 stops when it does not); `make frame` fits it to a drawing instead. For a town plan it is the least
  area: build stage 1 grows it to page 1, and the data must cover what it grows to (*4 · Build*, *Town plan, empty space*).

**A `prepare` model.** The project README (*The data steps and the prepare model*) shows the YAML: `prepare:` with `model:`
(the path relative to the YAML) and `parameters:`. `prepare_layer.model3` takes `CRS` and `EXTENT` (both required, never
taken from `project`: write the project's own values), `FILTER` (an expression, default true) and `SIMPLIFY` (map units,
default 0). A model of the project's own needs a parameter `INPUT` and exactly one output (QGIS names it after its
description; `run_steps.py` asks `qgis_process` for it). Both are set by `run_steps.py`: neither goes under
`parameters` (`make check` refuses `INPUT`, `make prepare` the output's name), and a date there goes in quotes. The result replaces the layer in `file` only when the model
succeeded; a failed model leaves the file byte for byte and names the layer and the first error line (exit 1); without
`qgis_process` a model step stops with exit 3 before anything runs. `fetch` is always shell text.

**Order of the data work:** a sample first (a small bounding box, few features), with one check line per attribute
(e.g. `ogrinfo -so -al <file>` and a count per class value), then the full fetch (`make fetch`), then `make floors AFTER=fetch`,
`make prepare`, `make floors AFTER=prepare`, `make check`. A broken floor stops here (exit 4), not on the sheet.

**Commands for the user** (data the sandbox cannot reach, a download that needs their account):

- They run in bash and in zsh: arrays for optional flags (`U=(); [ -f out.gpkg ] && U=(-update -append); ogr2ogr "${U[@]}" …`),
  no `#` comments inside a pasted function, `curl -f` so an error page is never saved as data.
- One sentence says what success looks like (“`ogrinfo -so out.gpkg roads` reports about 4 000 features”).
- One upload request names exactly one file.

## 3 · Assets

What lands in `<product>/design/build/`: `qgis-symbols.xml`, `palette.gpl`, `tokens.typ`, `maplibre-colors.json`,
`maplibre-sizes.json`, `project-variables.json`, `fonts.md`, `styles/<id>.qml` and `styles/<id>.greyscale.qml` (with
QGIS), `maplibre-style.json`, the sprite (`sprite.png`, `sprite.json` and `@2x`, when the tokens have pattern or special
symbols), and `crs.wkt` for a project CRS that is no EPSG code. Lines to pass on to the user:

- `labels off: no glyph builder`: the web style has no labels until `build_pbf_glyphs` or `npx` is installed. With
  `npx` but no network the style has labels and `make glyphs` fails (`error: npx failed for …`): say so, the viewer
  draws no text until the glyphs are made.
- `not built without QGIS: …`: the layer styles (and the sprite without `rsvg-convert`) need QGIS.
- `not checked: npx missing` / `npx could not run the validator`: the MapLibre style was not validated.

## 4 · Build

**Print** (sheet, town plan, atlas)**.** Run the build stages in order the first time; afterwards any stage builds all before it again. After a
change of the data run from build stage 1, after a token change from build stage 2, after a change of the sheet
geometry (the constants at the top of `build_project.py`: margins, inset size, band, scale bar, decimal mark) build
stage 4. The project file `<name>.qgz` is the build's; never ask the user to edit it.

- **Frame from a drawing:** `points.csv` with `id,x_mm,y_mm,X,Y` (at least three points, spread; `y_mm` upwards from the
  lower-left corner of the sheet; X, Y in the project CRS), then `make frame SHEET=<width>x<height>`. It passes within
  4 mm residual and 0.2° rotation; a refusal writes `frame.rejected.json` and no `frame.json`, and build stage 1 then
  keeps `project.extent`. A refusal means the drawing and the CRS do not agree: report it, do not loosen the threshold
  without the user.
- **Atlas:** in `sheet-inset`, `make atlas` lays out a grid of sheets over the extent (`OVERLAP_MM`), one PDF page per
  sheet with `n / total`, the inset as an overview of the grid. The `atlas` template adds the overview page, the
  neighbour pages at the edges, the grid per sheet and the register (*0 · Take over*, *Products and templates*); its
  `make atlas` is its build stage 5. Without `pdfunite` it writes the three PDFs and says
  `not checked: pdfunite missing, three PDFs written`: name that, the three PDFs are the atlas.
- **Town plan:** stage 4 says `layout <product> (…, 2 pages: map, index), <n> legend entries, grid 7 x 5, index 7 names
  (1 feature without a name)`. Pass the unnamed count on as a finding (the data: the label field of that layer is empty there).
  It also says `not labelled on the map: Öhrchenstraße (streets), …`: the names of the index that the map leaves without a
  label (none of their features in that layer got one; the index lists them all the same). Name each as a finding with its
  fix: the data (the feature is too short or too small for its label) or the style (the label's size, priority or
  placement: a proposal for imhof).
- **Town plan, empty space:** page 1 holds the map at the plan's scale, its top-left corner at `MARGIN_MM` +
  `GRID_LABEL_MM`, in the map box: the page less 2 × (`MARGIN_MM` + `GRID_LABEL_MM`) each way, 267 × 180 mm on A4
  landscape with the template's constants (6 675 × 4 500 m at 1:25000). With `FILL_PAGE = True`, as the template sets
  it, `project.extent` is the least area: build stage 1 grows it about its centre to the map box and says so,
  `extent grown to the map box 267 x 180 mm (was 240 x 160 mm): [xmin, ymin, xmax, ymax]`. An extent from `frame.json`
  does not grow (`make frame SHEET=267x180` gives the box), nor does one larger than the box either way: stage 4 stops
  with the sizes. `FILL_PAGE = False` keeps the map at `project.extent`; a smaller one leaves an empty strip below or
  beside the grid. Whatever the frame, build stage 1 says where the data of all layers together end inside it:
  `data ends inside the frame [xmin, ymin, xmax, ymax]: left 13.5 mm, …: fetch and prepare for the frame`. A finding,
  not a stop: name it with its fix, the frame as the area of each `fetch` and as `EXTENT` of a `prepare` model (in its
  order xmin,xmax,ymin,ymax), then build again from stage 1. Page 2 holds the title, the band and the index below it: a
  short index leaves it mostly empty, and no constant fills it (`INDEX_COLUMNS`, `BAND_MM` and `GAP_MM` only arrange it):
  name it as a note, nothing to fix.
- **The title** (town plan page 2, atlas overview) is the product's name: `PRODUCT` at the top of `build_project.py`,
  which scaffold filled from the brief, and it is also the name of the layout (the test sheet's note names it). A
  product called `Sheet` gives the title “Sheet”. For a real title, change `PRODUCT` there (project code; the chapters
  of `tutorial/` name the layout by the old name, change them too) and build again from stage 4, or have imhof name the
  product in the brief and scaffold anew; `--product` itself always takes the brief's name. The reply names a generic
  title as a finding, with that fix.
- **Fonts:** `design/build/fonts.md` lists the families; `qgis_run.py env --tokens T` names those this machine lacks.

**Judging the pictures.** Open each `stages/<n>.png` at full size (the map at 100 dpi; from build stage 4 on the whole
page, and each later page as `<n>_2.png`, …) and every export PNG (`export/<name>.png`, `<name>_2.png`, … at 150 dpi), and
write down what you see, each as a finding with its place: labels that collide or sit on a line or an edge, a class that
is missing or looks like another, furniture over the map, a legend entry that looks wrong, a large empty part of a page (a
short index, a map that leaves a strip below its grid). Where each kind is fixed: the table in *5 · Check*. Furniture
placement and page geometry are project code (the constants at the top of `build_project.py`); label placement comes from
the generated layer styles and has no project setting. An index or register lists every named feature, the map only the
labels QGIS could place: a name in the index but not on the map is a label finding, fixed like a collision.

**Web map.** `make style` (assets with the MapLibre style), `make tiles` (`tiles/<project.name>.pmtiles`, zoom range of
the product from `PRODUCT_ZOOM` in `build_tiles.py`; the last line names the engine, tippecanoe when installed, else GDAL;
`error: no layer has features` when every layer is empty), `make glyphs` (one folder per font face of the typography tokens;
`missing font: …` names a font to install). `make web` runs vendor, style, tiles and glyphs. The viewer needs
`make vendor` once (network); then it runs offline from `make serve`.

**Evidence** (`make evidence`, after vendor, style and tiles): `web_evidence.py` serves the project, opens the viewer in
headless Chromium centred on `project.extent` and writes `evidence/z<zoom>.png` at the lowest, middle and highest zoom of
`PRODUCT_ZOOM` with `evidence/evidence.md`; a picture counts as drawn above 20 000 bytes and with at least 8 colours in a
50 × 50 sample, a blank one fails (exit 1). Open the pictures and judge them as the sheet's (labels, classes, the
attribution); the reply names them. Without Chromium it says `not checked: chromium missing` (exit 0): name that.
`error: index.html has no hash: true …` is a viewer made by kanevas 0.10: add `hash: true` to the options of
`new maplibregl.Map` in its `index.html`, or copy `index.html` from the skill's `templates/web-map/` (when the user has not
changed it). For a proof folder of a web map: the web README, *Evidence that the map draws*.

Without Chromium, or before `make vendor`, the viewer stays unseen. What can be checked without it:

```bash
ogrinfo -so tiles/<project.name>.pmtiles                 # GDAL reads the archive: one layer per data layer
python3 serve.py 8765 & pid=$!; sleep 1
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8765/design/build/maplibre-style.json   # 200
curl -s -o /dev/null -w '%{http_code}\n' -r 0-126 http://127.0.0.1:8765/tiles/<project.name>.pmtiles   # 206: byte ranges work
kill $pid
```

`make style` has already validated the style (`valid (MapLibre style spec)`, or `not checked: npx …`).

**Glyphs and font licences.** Glyphs are a converted copy of the font. `make glyphs` copies the licence files beside
the font file (names beginning with LICENSE, LICENCE, OFL or COPYING; never a font file) into `glyphs/<font>/` and
names each copy with its folder (`glyphs/<font>: licence OFL.txt (from <folder>)`). The licence is taken from the
font's folder, so `FONTS=<folder>` needs one folder per font family; check the copy lines against the fonts. Where
there is none, or it cannot be read, it says `not checked: licence of <font> (…)`. Pass that line on: the licence is
then to be found by hand and put beside the glyphs before the map is published. On Arch the licence of an installed
font sits in `/usr/share/licenses/<package>/` (`ttf-dejavu` for DejaVu), not beside the font file: give `FONTS=` a folder
per family that holds a copy of the font file and that licence file, and `make glyphs` finds it. Read it either way: under the SIL OFL
a font with a Reserved Font Name must not keep that name in a modified copy (the template README, *OFL rule*);
another licence has its own terms.

## 5 · Check: refusals and findings

| what | where it shows | stops? | fixed in |
|---|---|---|---|
| a floor broken | `floor <id> after <step>: n < floor`, exit 4 | yes | the data step |
| an error in `data-sources.yaml` | `make check`, exit 1 | yes | `data-sources.yaml` |
| tokens with errors, or format 0.x | `build_assets.py`, exit 1 | yes | imhof |
| a drawn class without legend text, a legend or credit line that does not fit | build stage 4, `error: …` | yes | imhof (legend text); the band in `build_project.py` |
| a missing or empty layer at export | build stage 5, `error: …` with the layer id | yes | the data, or `MAY_BE_EMPTY` |
| a map with its grid that does not fit the page, a grid label or a neighbour page that does not fit its margin | town plan or atlas, build stage 4, `error: …` | yes | the geometry constants in `build_project.py` (`GRID_LABEL_MM`, `NEIGHBOUR_MM`, …) |
| a name wider than an index column | town plan or atlas, build stage 4, `error: …` with the name and the missing mm | yes | `INDEX_COLUMNS` in `build_project.py`, or a smaller type for the legend role (imhof) |
| a failed data step | `make fetch` / `make prepare`, `error: layer <id>: <step> failed: …`, exit 1 | yes | the step in `data-sources.yaml` |
| a blank web map | `make evidence`, `looks blank`, exit 1 | yes | the tiles, the style or the extent |
| a frame refused | `make frame`, exit 1 | yes | the control points |
| a symbol library QGIS cannot import | `check_symbols.py`, exit 1 | yes | imhof |
| values without a class | `else: <n> feature(s) in <layer>` | no | ask: map the value to a class in `classes.map`, or keep it in the else class |
| a label that collides with another or sits on a line, a name in the index the map does not show | `stages/3.png`, `export/<name>.png` | no | report: by hand in `meine-<name>.qgz`; the style's type, the `media` of `role.text.halo` or `knockout: true` on the type role (imhof; the print knockout frees the label from the lines below it, `knockout: <n> layer(s)` in stage 3); or a better label field in the data; no project setting |
| a `FAIL` in the test sheet | `export/testsheet.md` | no | page size or bar: the layout; a stroke width or grey: the style (imhof) |
| `not checked: <what> (<tool> missing)`, `not checked: pdfunite missing, three PDFs written`, `not checked: chromium missing` | `testsheet.md`, the export log, `evidence.md`, other reports | no | install the tool (`tools.md`), or name it as unchecked |
| `<n> feature(s) without a name` in the index | the `stage 4:` line | no | the data (the label field of that layer) |
| a symbol problem (ink smaller than its token, a colour outside the palette, an unknown font) | `export/symbol-check/symbol-check.md` | no | imhof (the symbol or its SVG) |
| two touching classes that merge in grey | `greyscale: <a> and <b> merge …` | no | imhof (darker tint, hatch, or a `touches` decision) |
| hand changes in the token variables | `tokens_diff.py` | no | imhof, as tailoring decisions |

The test sheet has the product's pages first (one for a sheet, sheet 1 for an atlas, the map and index pages for a town
plan), then the check page (note with product, date and commit; a 50 mm control bar; a 40 mm line per stroke step; a
field per palette colour with its luma), and last the main map in the theme greyscale: page 3 of a sheet or an atlas,
page 4 of a town plan with one index page. `testsheet.md` names the page scale (QGIS rounds the page to whole points;
the bar and lines are measured against it) and why the grey tolerance is 0.04 (gs weighs the channels as Rec. 601, the
tokens' luma is Rec. 709).

The greyscale report needs only GDAL: it reads the polygon layers inside the frame and finds the class pairs that
touch (≤ 0.5 m). A style with `print.greyscale: false` has opted out: the report says the check is off. It is a
report for print products; a web map has no grey page.

## 6 · Proof folder

- Run it from the top of the map's repository; `--png`, `--pdf` and `--share` are paths inside it.
- `--commits`: the commits to compare, oldest first, chosen explicitly: `$(git rev-list --reverse -n 5 HEAD)` for the
  last five; a range like `main..HEAD` is empty when the map's repository works on `main`. Each commit is built once,
  so choose the few that changed the map.
- `--build`: the command that builds the map in a checkout (`cd sheet && python3 build_project.py --stage 5`); it must
  exit 0. `--pdf` rasters the PDF's first page (needs `pdftoppm`), `--png` takes the build's own image.
- `--share data`: the ignored data folder, linked into each checkout (copied on Windows). It is the real folder, not
  a copy: a build that writes into it changes the user's data. A commit that holds files in it is refused with a line
  that says so; share the ignored folder below it then (`--share data/prepared`).
- Output: `<n>-<commit>.png`, `diff-<n>-<m>.png`, `index.html` (one page, relative images, no script) and
  `report.json`. A pixel counts as changed above 5 % in one channel (antialiasing stays below).

## 7 · Tutorial

Print products only; a web map has its README. The chapters are in `tutorial/` from the scaffold:

| chapter | stage | spot to fill |
|---|---|---|
| `01-data.md` … `05-export.md` | build stages 1–5, each with `img/stage-<n>.png` | one each: what the picture shows of this map |
| `04b-grid-and-index.md` (town plan), `04b-sheets-and-register.md` (atlas) | build stage 4, the template's own part | one: the grid and a name to find, or sheet 1 and its neighbours |
| `06-by-hand.md` | work in `meine-<name>.qgz` | none |
| `07-models.md` | the prepare model | one: which layers run a model, with which parameters, or that every `prepare` is shell text |
| `08-handover.md` | the handover packages | none |

**Filling a spot:** replace the whole `<!-- fill: … -->` comment (a spot counts as filled only when the comment is gone).
Write in English, as the chapters are, two to four sentences that answer what the comment asks about this map: what the
picture shows (open it), with the real class names, place and street names, cells and counts from the build log; say
what looks wrong as well, as in the findings. Describe; do not add menu paths, they could not be checked. The picture of a
stage is its first page (`stages/<n>.png`); a later page is in the tutorial only where a chapter links it, the town plan's
page 2 (`stage-4_2.png`, chapter 4b); the atlas's overview and register are not.

**Run order:** build stages 1–5, `make tutorial`, fill, `make tutorial CHECK=1` (exit 0: no spot open, no picture
missing). It writes only into `tutorial/img/`; it never removes the *Unchecked* line.

**Public:** pictures are copies of the data. A tutorial that others see is made with `make tutorial PUBLIC=1 CHECK=1`:
each picture is rendered again from `<name>.qgz` without the layers whose `use` is `private` or `non-commercial`
(`stage-3.png: rendered without layer <id> (private)`), its legend, its index and its credit line as without them;
without QGIS no picture (`not rendered without QGIS`). A later `make tutorial` without `PUBLIC=1` copies the build's
pictures back, each with a line that says it is not for a public tutorial; `PUBLIC=1` removes a later page that no chapter
links any more (`stage-4_2.png: removed, no chapter links it`). Projects made before kanevas 0.11 have no legend record
(`kanevas/legend`) in their layout: the public stage-4 picture keeps the hidden layer's legend entry until build stage 4
runs again. A town plan made before 0.12 has no index record (`kanevas/index`): when a chapter links its page 2 (a
chapter 4b from 0.11 does not), that page is not rendered, `error: stage-4_2.png: not rendered: the index has no record,
build stage 4 again` (exit 1); `make stage4` writes the record when the project runs the scripts of kanevas 0.12 (its
README, *When kanevas moves*).

**Unchecked:** every chapter begins with the line `> **Unchecked:** the menu paths in this chapter have not been clicked
through yet (QGIS 4.4, English UI).`; `unchecked: <n> chapter(s)` counts them. Paths marked (new) are not in kanevas's
own notes either: among them *Processing ▸ Graphical Modeler…* (whether QGIS 4.4 calls it Graphical Modeler or Model
Designer is not checked), *Follow map theme*, *Text export*, the Resource Sharing menus and *Add from Layer Definition
File…*. Only the user removes the line, after clicking through the chapter; the reply says the tutorial is unchecked
until then.

## 8 · Handover

Only the packages the brief or the user asks for; each is `make handover WHAT=<package>` from the print product folder
(`handover.py`), writes into `handover/` and its section of `handover/handover.md`, and leaves an older package as it was
when it fails.

- **`qlr`:** `handover/layers/<group>.qlr` per legend group (`Other` for a class without one), each layer with both
  named styles, its data copied to `handover/layers/data/<id>.gpkg` by a relative path. `PUBLIC=1` leaves out every layer
  whose `use` is not `any`, data and all (`left out: layer <id> (<use>): …`); without it a line names each file that holds
  such a layer: that package is not for people outside the project. QGIS gives the layers of a `.qlr` new ids when it
  loads them, so a print knockout does not come along (no error): say so in the reply, and point to
  `qgis-goodies.md`, *Print knockout*, for setting it by hand.
- **`collection`:** `handover/resource-sharing/` for the QGIS plugin Resource Sharing: the style only (SVGs, symbol
  library, QML, models, `preview/map.png`, `LICENSE`), never data. The preview is rendered from the map as build stage 3
  drew it, always without the layers whose `use` is not `any`: build stage 3 first. The last line is the verdict:
  `publish: no` (the source of the style is protected: do not share it), `ask` (no `source.rights` in the tokens, or the
  font licences not confirmed: ask the user; after checking the fonts' licences run again with `FONTS_LICENSED=1`) or
  `allowed`. `AUTHOR="<name>"` for `metadata.ini` (else `unknown`); the author is the user's to give.
- **`qfield`:** reads the project file (no QGIS) and names what keeps it from QField: `svg not embedded: …` (build stage 2
  again), `path outside the project: …` (the layer's `file`), `fonts to install on the device: …`. It writes
  `handover/qfield/README.md` and packs nothing: the packing is the skill feldbegehung of the feld plugin, section 1
  *Vorbereitung am Schreibtisch*: *Basiskarte offline und klein*, *Packen und auf dem Desktop öffnen*. Name it in the reply.

**Rights before anything public** (the brief's *who is the map for*, each layer's `licence` and `use`, the `publish:` line):
a package goes outside the project only when they allow it. When they are unclear, ask before handing it over, and name
in the reply what was left out and why.
