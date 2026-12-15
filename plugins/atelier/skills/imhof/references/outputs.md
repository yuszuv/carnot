# Outputs: from tokens.json to the design system and the tools

## What `build_tokens.py` generates

| file | for | note |
|---|---|---|
| `tokens.css` | web, specimens, design canvas | `--palette-*`, `--role-*` as `var()` aliases, sizes with unit, `--font-*` |
| `palette.gpl` | GIMP, Inkscape, QGIS colour palette | name = token + status |
| `qgis-symbols.xml` | QGIS Style Manager | `<qgis_style version="2">`, `<Option>` format, unit MM; line, area and point symbols, pattern areas (ground and point-pattern fill) and special symbols (SVG marker), their SVGs embedded as `base64:` |
| `maplibre-colors.json` | MapLibre/Mapbox style templates | table `"{role.map.water}": "#aba7af"` replaces placeholders in the template (a pattern from earlier projects) |
| `maplibre-sizes.json` | MapLibre/Mapbox style templates | only with `screen.zoom` (`tokens-format.md`, *Screen zoom rule*): `"{size.stroke.thin}"` → an `interpolate` expression by zoom, one per size step and per type role with a `printSize`; without the rule no file |
| `tokens.typ` | Typst print templates | `palette` and `role` dictionaries |
| `report.md` | acceptance | WCAG contrast of text roles on their grounds, provenance tally, assumptions, problems |

The library holds every symbol the catalogue draws; kanevas builds the project, the layer styles and the MapLibre style from the same tokens. Generated files say “do not edit”. Change `tokens.json` and rebuild. `--check` makes the build fail
on contrast errors, missing status, hex/OKLCH drift or unresolved aliases — use it in CI and in a
pre-commit hook.

## The Design System artifact

**Where the folder lives:** `design-system/` beside the DTCG `tokens.json` (in a run, `work/<project>/design-system/`;
in a project, next to its `tokens.json`), with the type's `project/` inside it: `design-system/project/README.md`,
`design-system/project/components/` … A design-system folder that already exists for this `tokens.json` (one with
`project/components/`) is used as it is, wherever it lies; never start a second one.

Through the artifact type **Design System** (`list_types` → `create_from_type`, then follow the
type's instructions). The standard part is generated:

```bash
python3 build_specimens.py tokens.json --out <dir>/project [--board assets/reference-board.jpg]
# → project/tokens.json (the type's list format, a VIEW of the design system) + the cards below as preview.html
```

The cards carry chapter prefixes, so the page lists them in the order a reader needs them:

| card | content |
|---|---|
| `A0_Showcase` | by hand: the whole sheet from the tokens on real data |
| `B0_Palette`, `B1_Roles` | palette with status and evidence; role → tone |
| `C0_TypeRoles` | type roles at print size, grouped by label kind (the optional `group` of a role: "Places", "Water"; none → "Other") |
| `D01_<group>`, `D02_<group>` … | one card per legend group, named by the group (`Gewässer` → `D01_gewasser`) and ranked by the group's smallest `order`; its symbols in `order`, each drawn by form (line, area, point, special) |
| `E0_Legend` | the map key: groups by rank, entries by `order` |
| `E1_MapFragment`, `E2_SheetLayout` | by hand |
| `F0_SourceReference` | with `--board` |
| `Cover` | by hand; first on the single page |

**Preview limit.** The Design System page shows a `preview.html` over **256 KB** (262 144 bytes) as an empty card, so the
script keeps every card under it. Each card has one invisible `<svg width="0" height="0">` block with every tile and
special drawing once as `<symbol id="t-<file slug>">`; areas and symbols refer to it with `<use>` and set the ink as
`color`. The legend has a block of its own. A group card that is still too big comes in parts, `D01_<group>`,
`D01_<group>-2` …: rows stay whole and in order, every part repeats the block, the subtitle says "(2/3)", and the run
prints `! components/D01_<group>: split into n parts (256 KB preview limit)`. Areas keep their true size: a field is
`40mm × 16mm` with a viewBox in mm, so a pattern cell and a hatch spacing are the mm of the token. A card that is over the
limit and cannot be split (the legend) is reported as `! components/<name>: … over the 256 KB preview limit`; it would
stay empty in the artifact, which is why the script checks. Tile and special SVG files are parsed and only drawing is embedded
(svg, g, path, circle, ellipse, rect, line, polyline, polygon, use, defs, symbol, with geometry and presentation attributes,
references only into the file); script, style, `<a>`, `foreignObject`, `on…` attributes and external references are dropped, and the
inner ids are prefixed with the file's slug. A file that does not parse, or whose viewBox is not a finite number, is drawn as a dashed `unreadable: <path>` box and reported; a file with nothing left to draw (a self-closing `<svg/>`) as `empty drawing: <path>`. In a group card a special symbol is shown at 1:1 up to 60 mm on its longer side; a longer one is shown at 60 mm and the row says `capped to 60 mm (1:1 is n mm)`.

A re-run in a folder of the old layout (`Palette`, `LineSymbols`, `AreaSymbols`, `PointSymbols`, `Legend` …) removes the
old cards this script wrote, and `D…` cards of groups that no longer exist. A hand-written card under an old name stays,
with the line `= components/<name>: kept (hand-written, old name)`; rename or delete it yourself.

The page reads type only from that view and drops sizes in pt, so the view has one family and one
group per typeface, the screen size (`fontSize`, px) per style and the print size in pt in its usage
note. The `C0_TypeRoles` preview shows the roles at print size. The sizes section of that file is keyed `dimensions` (`--size-family`; name it in the page's language), so it never reads like `printSize`, the pt size of a type role.

The README is half generated. `--readme <dir>/project/README.md` fills the tables between `gen` markers and leaves
every line outside them alone. Order of the README, and who writes what:

  1. *Source* — `gen:source` (title, publisher, year, rights verbatim). Capture and processing by hand.
  2. *Character* in 5–8 sentences: plate model, colour climate, what the source deliberately does *not* do. By hand.
  3. *Principles* as short rules ("one ink carries everything", "red only as a signal"). By hand.
  4. *Colour* — `gen:palette` (tone, hex, OKLCH, status, evidence) and `gen:roles` (role → tone); tint series as steps by hand.
  5. *Lines and symbols* — `gen:symbols`: per legend group each symbol with its form and construction as text.
  6. *Type* — `gen:type` (role, family, cut, print size, screen px, group); what differs from the source by hand.
  7. *Sheet layout*: fields, frame, grids, margin elements. By hand.
  8. *Tools*: QGIS (load the library, field contract), MapLibre, Typst, `.gpl`. By hand.
  9. *What this system does not claim* — `gen:assumptions` (the list from `assumptions`), the disclaimer by hand.
  10. *Tailoring* — `gen:tailoring`: the decision table (from, decision, to, by, reason); the brief and which decisions
      are still assumptions by hand.
  11. *Measurement log*: where the run log is (`colors.json`, `measurements.json`, `registration.json`, `balance.json`,
      `reference-board.json`); it travels beside the artifact, not in it. By hand.

**README skeleton.** Start `project/README.md` from this, in this order; replace each italic line by your text:

````markdown
# <name> — design system

## Source
<!-- gen:source -->
<!-- /gen:source -->
*Capture and processing: photos, scan or file; what the scripts did.*

## Character
*5–8 sentences: plate model, colour climate, what the source deliberately does not do.*

## Principles
*Short rules: "one ink carries everything", "red only as a signal".*

## Colour
<!-- gen:palette -->
<!-- /gen:palette -->
<!-- gen:roles -->
<!-- /gen:roles -->
*Tint series as steps.*

## Lines and symbols
<!-- gen:symbols -->
<!-- /gen:symbols -->

## Type
<!-- gen:type -->
<!-- /gen:type -->
*What differs from the source.*

## Sheet layout
*Fields, frame, grids, margin elements; the products from the brief.*

## Tools
*QGIS (load the library, field contract), MapLibre, Typst, `.gpl`; the files under `tools/`.*

## What this system does not claim
<!-- gen:assumptions -->
<!-- /gen:assumptions -->
*Disclaimer.*

## Tailoring
*The brief; which decisions are still assumptions.*
<!-- gen:tailoring -->
<!-- /gen:tailoring -->

## Measurement log
*Where the run log is; it travels beside the artifact, not in it.*
````

A block is `<!-- gen:NAME -->` … `<!-- /gen:NAME -->` with NAME one of `source`, `palette`, `roles`, `symbols`, `type`,
`assumptions`, `tailoring`; write the empty pair where the table belongs, a re-run replaces what lies between. A marker stands alone on its line
(up to three spaces of indent); one in a fenced code block or inside a sentence is your own text and is ignored, so a sample like the one above
is safe. Never put hand-written text inside a pair. The run writes the file only when every marker is closed: with a missing end marker it
prints `README: <!-- gen:palette --> has no <!-- /gen:palette -->; file left unchanged`, leaves the file byte for byte as
it was and ends with exit 1; so does a code fence that is never closed and swallows a marker (`README: the code fence on line n is never closed, …; file left unchanged`). An unknown name is a warning and its block stays; a file without markers gets
`README: no gen markers (see outputs.md)`. A second run changes nothing, and the file keeps its line endings.

**Rights footer.** `--single-page` ends the page with `<footer class="rights">` holding `source.rights` word for word
(HTML-escaped), before `</body>`; a re-run replaces the page and the footer with it. Without `source.rights` the run
prints `no source.rights: no footer` and the page has none. Nothing to add by hand.

Written by hand per system. **Minimum** for every system, also a small or migrated one: the hand sections of the
README (at least Character, Principles, Sheet layout, Tools, a few lines each) and `E1_MapFragment`. The others need
something the run may not have — `A0_Showcase` real data, `E2_SheetLayout` a sheet product, `Cover` and
`design-system.json` the Design System type: without it, name each in the reply as open, with what it needs.

- **E1_MapFragment**: every symbol together in reading size on invented geometry.
- **E2_SheetLayout**: where things sit on the sheet, folds, what is absent.
- **A0_Showcase** (first), **Cover** (last; the type's `cover.md`), `components/bundle.css` (web-font import), `design-system.json` (written last of all).
- **A0_Showcase without QGIS** (stage 6b's specimens branch, or a brief whose only kanevas product is a web map): a run script reads the data of the probe area
  (`ogr2ogr -f GeoJSON` first when the Python has no `osgeo`), places it on the page at the product's scale (mm on the
  page = metres on the ground × 1000 / scale denominator) and draws each feature with the layers of its content class's
  symbol, bottom to top, values resolved from `tokens.json` (colours, widths in mm, type in pt), names in their type
  role, into one SVG of the area plus a 1:1 detail of its densest part. Render with `rsvg-convert` (else cairosvg or
  Pillow, `references/tailoring.md`, *Symbols, type, relief before stage 5*). The script stays in the run log, like
  every script of the run. With kanevas, a print product's `export/<name>.png` from the probe is the showcase; a web
  map alone gives none, so draw it this way (`references/probe.md`).
- **tools/**: the DTCG source `tokens.json`, the generated tool files, `steps.md`, `steps-design.md` / `steps-design.json` (stage 5: raw numbers left in the design system) and the handover files (`handover/`: data and text, no code from the run).
  **Raw formats:** the artifact viewer refuses a `.gpl`, `.typ`, `.yaml` or `.qml` file with 415. Beside each of those under
  `tools/` put a text twin named by adding `.txt` (`palette.gpl` → `palette.gpl.txt`, `tokens.typ` → `tokens.typ.txt`), same content;
  the original stays for the tools, the twin is for looking at it in the viewer.
- **Not in the artifact**: the run log — measurements, colour samples, scripts written for this run. A Neuruppin run carried 47 such files (19 measurements, 14 scripts, 14 duplicate SVGs) among 88; they belong in the work folder, handed over beside the artifact.
- **assets/**: `reference-board.jpg` if the tailoring allowed it.

- **F0_SourceReference** (`build_specimens.py --board assets/reference-board.jpg`): the reference board
  from `reference_board.py` — the prepared source with every measurement located. Whether it goes in
  is the rights question of the tailoring round: public-domain scans always (with work, page, scale,
  source, licence); protected sources only if the user said so, the artifact stays private, and the
  README says "reference only, do not share publicly". Never trace the source into specimens. Inline SVG in previews: put
font stacks in single quotes inside `style="…"`, or the attribute ends early and the text falls
back to 16 user units (= 16 mm in an mm viewBox).

## QGIS craft

- **Load the library**: *Settings → Style Manager → Import/Export → Import Item(s)* → `qgis-symbols.xml`, tag = prefix. (Menu paths in the English UI.)
- **Layer styles (.qml)** are not written by hand: generate them with PyQGIS from the built tokens and test for drift (pattern: a `build_project.py` that reads the tokens and fails a test on drift). Every QML starts with a **field contract**: geometry, expected fields and types, joins. An **ELSE rule** draws missing values as their own visible class.
- Set a **reference scale** (`referencescale`); scale limits only rule-based; label priority as a ladder 10/8/7/6/5/4/2.
- **SVG symbols** base64-embedded in the QML (QField knows no desktop paths); colours via `param(fill)`/`param(outline)`.
- Loading QML: choose **“All Categories”** (otherwise labels and map tips are lost) or load with `layer.loadNamedStyle()`.
- Type: QGIS uses system fonts — give a fallback family. Halo/buffer in paper colour, not white.
- Print: vector PDF; a layer with a blend mode forces rasterising — set *Force raster* only on that layer.

## MapLibre

Style as a template with placeholders (`"fill-color": "{role.map.water}"`), replaced at build time
with `maplibre-colors.json`. Widths and sizes in px per zoom: translating mm → px needs a screen step that is
not mechanically ×3.78 (small symbols larger). That step is the `screen.zoom` rule; with it `build_tokens.py` writes
`maplibre-sizes.json`, a placeholder `"{size.stroke.thin}"` → an `interpolate` expression by zoom (the least size per
kind held by `minPx`). Build glyphs yourself (no runtime dependency on a
foreign glyph server); mind the OFL naming rule (a modified font may not keep the reserved name).

## Acceptance (before “done”)

1. `build_tokens.py --check` passes; `report.md` has no ✗ for text roles; every tone has a role or a reason.
2. Open the specimens and look at them (artifact preview, or locally with headless Chrome): reading size plausible? line stacks right? fonts actually loaded?
3. `qgis-symbols.xml` is valid XML. Import it into QGIS when possible; otherwise mark it untested.
4. Spot check: find three values from `tokens.json` again in the measurement files.
5. Probe (stage 6b): `probe/findings.md` exists. In the kanevas branch it holds the symbol check (which also answers
   point 3) and, per print product, the test sheet and the greyscale report; otherwise it starts with
   `no test print and no QGIS check in this run` and `A0_Showcase` on real data was looked at. Without data for the
   area the handover names the probe as open. Every proposal about the style has a tailoring decision, every finding
   about the data is in the handover.
