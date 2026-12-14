# Outputs: from tokens.json to the design system and the tools

## What `build_tokens.py` generates

| file | for | note |
|---|---|---|
| `tokens.css` | web, specimens, design canvas | `--palette-*`, `--role-*` as `var()` aliases, sizes with unit, `--font-*` |
| `palette.gpl` | GIMP, Inkscape, QGIS colour palette | name = token + status |
| `qgis-symbols.xml` | QGIS Style Manager | `<qgis_style version="2">`, `<Option>` format, unit MM |
| `maplibre-colors.json` | MapLibre/Mapbox style templates | table `"{role.map.water}": "#aba7af"` replaces placeholders in the template (a pattern from earlier projects) |
| `tokens.typ` | Typst print templates | `palette` and `role` dictionaries |
| `report.md` | acceptance | WCAG contrast of text roles on their grounds, provenance tally, assumptions, problems |

Generated files say “do not edit”. Change `tokens.json` and rebuild. `--check` makes the build fail
on contrast errors, missing status, hex/OKLCH drift or unresolved aliases — use it in CI and in a
pre-commit hook.

## The Design System artifact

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
inner ids are prefixed with the file's slug. A file that does not parse is drawn as a dashed `unreadable: <path>` box and reported.

A re-run in a folder of the old layout (`Palette`, `LineSymbols`, `AreaSymbols`, `PointSymbols`, `Legend` …) removes the
old cards this script wrote, and `D…` cards of groups that no longer exist. A hand-written card under an old name stays,
with the line `= components/<name>: kept (hand-written, old name)`; rename or delete it yourself.

The page reads type only from that view and drops sizes in pt, so the view has one family and one
group per typeface, the screen size (`fontSize`, px) per style and the print size in pt in its usage
note. The `C0_TypeRoles` preview shows the roles at print size. The sizes section of that file is keyed `dimensions` (`--size-family`; name it in the page's language), so it never reads like `printSize`, the pt size of a type role.

Written by hand per system:

- **README.md** in this order:
  1. *Source* (title, publisher, year only if evidenced, rights with the attribution line verbatim, capture, processing)
  2. *Character* in 5–8 sentences: plate model, colour climate, what the source deliberately does *not* do
  3. *Principles* as short rules (“one ink carries everything”, “red only as a signal”)
  4. *Colour*: palette (with status) → roles; tint series as steps
  5. *Lines and symbols*: catalogue by form, sizes in mm
  6. *Type*: roles per object class, free approximations and what differs
  7. *Sheet layout*: fields, frame, grids, margin elements
  8. *Tools*: QGIS (load the library, field contract), MapLibre, Typst, `.gpl`
  9. *What this system does not claim*: assumptions and disclaimer (from `assumptions`)
  10. *Tailoring*: the brief and the decision table from `report.md` — what was kept, adapted, dropped, added, and which decisions are still assumptions
  11. *Measurement log*: where the run log is (`colors.json`, `measurements.json`, `registration.json`, `balance.json`, `reference-board.json`); it travels beside the artifact, not in it
- **preview.html footer**: `build_specimens.py --single-page` has no footer option, so after the last `--single-page` run add a footer with the rights line (licence and attribution, verbatim from `source.rights`) before `</body>`; a re-run replaces the page and the footer with it.
- **E1_MapFragment**: every symbol together in reading size on invented geometry.
- **E2_SheetLayout**: where things sit on the sheet, folds, what is absent.
- **A0_Showcase** (first), **Cover** (last; the type's `cover.md`), `components/bundle.css` (web-font import), `design-system.json` (written last of all).
- **tools/**: the DTCG source `tokens.json`, the generated tool files, `steps.md`, `steps-design.md` / `steps-design.json` (stage 5: raw numbers left in the design system) and the handover files (`handover/`: data and text, no code from the run).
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
with `maplibre-colors.json`. Widths in px per zoom: translating mm → px needs a screen step that is
not mechanically ×3.78 (small symbols larger). Build glyphs yourself (no runtime dependency on a
foreign glyph server); mind the OFL naming rule (a modified font may not keep the reserved name).

## Acceptance (before “done”)

1. `build_tokens.py --check` passes; `report.md` has no ✗ for text roles; every tone has a role or a reason.
2. Open the specimens and look at them (artifact preview, or locally with headless Chrome): reading size plausible? line stacks right? fonts actually loaded?
3. `qgis-symbols.xml` is valid XML. Import it into QGIS when possible; otherwise mark it untested.
4. Spot check: find three values from `tokens.json` again in the measurement files.
