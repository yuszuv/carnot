# Workflow in detail

SKILL.md has the stages and their commands; this file has what they leave open. `S` is the skill's `scripts/`
folder, `T` the tokens path as seen from where a command runs (`../design/tokens.json` in a product folder).

## Where things go

The layout is in SKILL.md (*Where things go*). Cases that do not start from it:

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
- **`fetch` and `prepare` are required:** `make fetch` and `make prepare` (`LAYER=<id>` for one layer; `run_steps.py`) run them
  (shell text, or a processing model for `prepare`: scaffold copies `models/prepare_layer.model3` into every project, and a
  model layer names `CRS` and `EXTENT` under `parameters`) and check the floor after each; build stage 5 copies `fetch`, the `use` of each layer and a model `prepare` (path and parameters) into
  `export/export.log` as the record of where the data came from. Replace a placeholder with the real commands; when the data was handed over ready, write what produced it (the source and the command, or
  `handed over ready: <who, when>`). A placeholder left in place is what the export log then says.
- **Git:** needed only for the proof folder (stage 6 renders commits): `git init` and the `.gitignore` in
  *1 · Scaffold*, *Repository*. Without a proof folder git is optional; leave the folder as it is and say so.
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
fit the template (print for `sheet-inset`, screen for `web-map`) and lists the products the tokens have.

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
- `scaffold.py` writes `.claude/rules/map-style.md` into the project: the rule for later sessions there. It also writes
  `models/prepare_layer.model3`, the model a `prepare` step can name (`make prepare`).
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
  (build stage 4 stops when it does not); `make frame` fits it to a drawing instead.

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

**Sheet.** Run the build stages in order the first time; afterwards any stage builds all before it again. After a
change of the data run from build stage 1, after a token change from build stage 2, after a change of the sheet
geometry (the constants at the top of `build_project.py`: margins, inset size, band, scale bar, decimal mark) build
stage 4. The project file `<name>.qgz` is the build's; never ask the user to edit it.

- **Frame from a drawing:** `points.csv` with `id,x_mm,y_mm,X,Y` (at least three points, spread; `y_mm` upwards from the
  lower-left corner of the sheet; X, Y in the project CRS), then `make frame SHEET=<width>x<height>`. It passes within
  4 mm residual and 0.2° rotation; a refusal writes `frame.rejected.json` and no `frame.json`, and build stage 1 then
  keeps `project.extent`. A refusal means the drawing and the CRS do not agree: report it, do not loosen the threshold
  without the user.
- **Atlas:** `make atlas` lays out a grid of sheets over the extent (`OVERLAP_MM`), one PDF page per sheet with
  `n / total`, the inset as an overview of the grid.
- **Fonts:** `design/build/fonts.md` lists the families; `qgis_run.py env --tokens T` names those this machine lacks.

**Judging the pictures.** Open each `stages/<n>.png` at full size (the map at 100 dpi; from build stage 4 on the whole
sheet) and `export/<name>.png` (the sheet at 150 dpi), and write down what you see, each as a finding with its place:
labels that collide or sit on a line or an edge, a class that is missing or looks like another, furniture over the
map, a legend entry that looks wrong. Where each kind is fixed: the table in *5 · Check*. Furniture placement is
project code (the constants at the top of `build_project.py`); label placement comes from the generated layer styles
and has no project setting.

**Web map.** `make style` (assets with the MapLibre style), `make tiles` (`tiles/<project.name>.pmtiles`, zoom range of
the product from `PRODUCT_ZOOM` in `build_tiles.py`), `make glyphs` (one folder per font face of the typography tokens;
`missing font: …` names a font to install). `make web` runs vendor, style, tiles and glyphs. The viewer needs
`make vendor` once (network); then it runs offline from `make serve`. No screenshot without a browser: say that the
viewer was not opened.

Without a browser, or before `make vendor`, the viewer stays unseen. What can be checked without it:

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
| a frame refused | `make frame`, exit 1 | yes | the control points |
| a symbol library QGIS cannot import | `check_symbols.py`, exit 1 | yes | imhof |
| values without a class | `else: <n> feature(s) in <layer>` | no | ask: map the value to a class in `classes.map`, or keep it in the else class |
| a label that collides with another or sits on a line | `stages/3.png`, `export/<name>.png` | no | report: by hand in `meine-<name>.qgz`; the style's type, the `media` of `role.text.halo` or `knockout: true` on the type role (imhof; the print knockout frees the label from the lines below it, `knockout: <n> layer(s)` in stage 3); or a better label field in the data; no project setting |
| a `FAIL` in the test sheet | `export/testsheet.md` | no | page size or bar: the layout; a stroke width or grey: the style (imhof) |
| `not checked: <what> (<tool> missing)` | `testsheet.md`, other reports | no | install the tool (`tools.md`), or name it as unchecked |
| a symbol problem (ink smaller than its token, a colour outside the palette, an unknown font) | `export/symbol-check/symbol-check.md` | no | imhof (the symbol or its SVG) |
| two touching classes that merge in grey | `greyscale: <a> and <b> merge …` | no | imhof (darker tint, hatch, or a `touches` decision) |
| hand changes in the token variables | `tokens_diff.py` | no | imhof, as tailoring decisions |

The test sheet page 1 is the product, page 2 the check page (note with product, date and commit; a 50 mm control
bar; a 40 mm line per stroke step; a field per palette colour with its luma), page 3 the main map in the theme
greyscale. `testsheet.md` names the page scale (QGIS rounds the page to whole points; the bar and lines are measured
against it) and why the grey tolerance is 0.04 (gs weighs the channels as Rec. 601, the tokens' luma is Rec. 709).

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
