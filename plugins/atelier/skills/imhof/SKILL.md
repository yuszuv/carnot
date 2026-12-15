---
name: imhof
description: "Distills a documented map style from a source: a DTCG tokens.json with provenance per value, tailored with the user in question rounds, then QGIS, MapLibre and Typst outputs, a Design System artifact and a handover. Sources: photos and scans of maps, vector PDF/SVG exports, drawn or schematic maps, images without a map (comic, poster) for their visual language, QGIS/MapLibre styles, official catalogues, open data (OSM, CLC, DEM), or a text brief; it can restore faded colours. Use for “mach ein Design System aus dieser Karte”, “extract the colours/symbols”, “hier sind Fotos von einem Stadtplan”, “die Karte ist ausgeblichen”, “bau den Atlas-Look in QGIS nach”, “develop a map style from the data”, “bring die tokens.json auf den aktuellen Stand”, whenever map photos arrive without explanation, and for benchmark runs (“benchmark neuruppin”). NOT for: building a map or designing one in an existing style (kanevas), getting geodata (geodaten-quellen), image look (bildlook)."
---

# imhof: distil a map style

A map source becomes **one `tokens.json`** in DTCG 2025.10: what the source *has* (group `source`,
measured), what the user *wants* (the design system, tailored with them), and every decision between
the two. Scripts generate everything else; the Design System artifact shows it; a handover passes
it on — to a fresh Claude Code session that builds the map, to Claude Design, to Figma.

Principles:

1. **Every value has provenance.** `measured` · `derived` · `assumed` · `adopted`, plus evidence. No prose claim of “sampled pixel-exact” without a file behind it.
2. **One source: `tokens.json`.** CSS, `.gpl`, QGIS XML, MapLibre table, Typst and the artifact's token list are generated and checked — never kept by hand. In an existing project with its own `tokens.json`, extend *that* file.
3. **Source ≠ design system.** The distillation is faithful; the design system is decided with the user, element by element. Order comes from naming and grouping first: scattered values become a few named steps taken from the source itself (`size.stroke.thin`), and symbols refer to them by alias.
4. **Claude drafts, the user decides.** Ask what changes purpose, media, scope or rights; assume only what is cheap to reverse, and record it as an assumption.
5. **The source is reference, not asset.** Specimens are redrawn. The source appears only as the reference board, and a protected source only by the user's decision, in a private artifact.

Earlier systems and what they teach, with the conclusions drawn from them: `references/findings.md`.

## Workflow

```
0 settle ──► switch by source type
             ├─ photo / scan ─────────────► 1 prepare images (+ glare) ─► 1b restore colours (optional) ─► 2 analyse
             ├─ vector PDF / SVG ─────────► read values (adopted) ──────────────────────────────────────────► 2 (short)
             ├─ drawn / schematic map ────► as photo / scan, no frame_fit, + visual language ───────────────► 2
             ├─ style (QML/SLD/MapLibre) ─► read values (adopted) ──────────────────────────────────────────► 3
             ├─ official catalogue ───────► read the catalogue, the foreign catalogue wins ─────────────────► 3
             ├─ image without a map ──────► as scan where measured ─────────────────────────────────────────► 2 (visual language)
             ├─ text brief ───────────────► show variants, everything assumed ──────────────────────────────► 3
             ├─ data first ───────────────► class list, merge (derived) ────────────────────────────────────► 4
             └─ existing tokens.json ─────► --check; to format 1.0 (tokens-format.md, Changes from 0.x) ───► 5
3 source into tokens.json ─► 4 tailoring (rounds) ─► 5 build the design system and check
  ─► 6 show (artifact) ─► 6b probe on real data (kanevas) ─► 7 handover (Claude Code · Claude Design · Figma · existing project)
                          └─ findings about the style ─► back to 4
```

A **mix** (palette from source A, type from source B, content from data) runs each source through its
own way; the provenance per value (status and evidence naming the source) keeps them apart.

**Task list:** set one up with one task per stage: 0, 1, 1b, 2, 3, 4, 5, 6, 6b, 7. Stage 0 settles the
way; then mark the stages that way skips (table below) as skipped, with the reason, so nothing drops
out silently. Task 1b collects its references after stage 1 and closes with its run at the end of
stage 3.

Work folder with numbered stages, so you can go back:

    work/<project>/raw  01-inventory  02-rectified  03-mosaic  04-prepared  05-colors  05b-restored  06-measurements  07-build

plus `findings.md` and `skill-version/` for runs over several rounds (stage 0).

Scripts in `scripts/` (Python 3); each explains itself with `--help`. Prerequisites differ by
script, so vector and data-first sources need no OpenCV:

| scripts | needs |
|---|---|
| `build_tokens.py`, `steps.py`, `match_colors.py`, `build_specimens.py` | numpy |
| `reference_board.py` | Pillow |
| `restore_colors.py`, `compare_variants.py` | numpy, Pillow |
| `inventory.py`, `rectify.py`, `enhance.py`, `measure.py` | numpy, Pillow, OpenCV ≥ 4.4 (no SIFT needed) |
| `mosaic.py` | numpy, Pillow, OpenCV ≥ 4.4 **with SIFT** (feature matching; in the main package since 4.4) |
| `colors.py` | numpy, Pillow, OpenCV ≥ 4.4, plus scikit-learn |
| `measure.py stroke`, `streets` | numpy, Pillow, OpenCV ≥ 4.4, plus scikit-image |
| `frame_fit.py` | numpy, pyproj |
| `read_vector.py` | numpy; for PDF also pdfplumber (`make deps-vector`) |

`make deps` checks numpy and Pillow, `make deps-vector` pdfplumber, `make deps-images` the photo-stage packages (see *Where this
runs*). The scripts keep to plain idioms; `references/reading-python.md` explains the numpy parts
for readers new to Python (with Ruby equivalents). `compare_variants.py` puts tailoring variants side
by side in the same crop, differences in red (stage 4).

### 0 · Settle before computing

Settle these in this order, before any script beyond `inventory.py` (ask briefly; when nobody is there,
record each as an assumption). Settled late, each cost a rebuild; round 1 of the tailoring only confirms them.

1. **Source type → way:** a row of *Ways by source type* below (a mix: one way per source); `references/sources.md`.
2. **Products, each with medium and tool:** what gets made, per product its medium (print and screen are
   equal defaults) and tool (QGIS, MapLibre, Typst — never QGIS for everything); a project with its own
   `tokens.json` receives the values there. Every deliverable the user names is its own product with its own tool (a palette for GIMP is not part of the QGIS product). Record under `tailoring.brief.products`; `format`, `scale` and `extent` only as
   the user or the data said them. A working scale the run needs goes under `assumptions` and into the reply, not into the product.
3. **Scope:** only what the source shows, or a whole catalogue it shapes? Widening later reopens every
   decision. A fragment (a handful of elements) → ask for the full source first.
4. **Rights**, bound to **every** output (artifact, ZIP, proof sheet, test bench):
   `$extensions["de.sternprodukt"].source.rights` holds the licence **and**, where the source has a credit
   line, that line verbatim (`references/sources.md`, *Rights before technique*); the README, the footer of
   `preview.html`, the kickoff, the Claude Design brief, the Figma notes and `data-sources.yaml` repeat it
   word for word. Open data from a known provider: if its page cannot be fetched, write the provider's standard credit
   line marked unchecked and name the check as an open question; never leave the line out.
5. **Geometry and size:** `surveyed` (scale and projection from `frame_fit.py`) or `schematic` (no
   `frame_fit.py`; one sentence on what is not true to the ground) → `$extensions["de.sternprodukt"].map`
   (`references/tokens-format.md`). Sheet format or one known length? Without it: ratios, no mm.
6. **Photos:** run `inventory.py` and say honestly what they yield. Ask now for a reference photo
   (white reference and ruler in the frame, `references/image-prep.md` §0), for more angles when
   `glare_advice` is set, and for colour references when a faded source should get its original colours (1b).
7. **Several rounds or sessions:** keep `work/<project>/findings.md` per round (round → question →
   decision → evidence → script) and copy the skill version into `work/<project>/skill-version/`
   (`make -C <skill> version > skill-version/VERSION`, plus `scripts/`).

### Ways by source type

| source | way | stages | status of the values |
|---|---|---|---|
| **Photo or scan of a map** | prepare the images; restore colours if faded; analyse | 0 1 (1b) 2 3 4 5 6 6b 7 | `measured` |
| **Vector PDF / SVG** of a map | `read_vector.py`; stage 2 only names the values and groups them into roles | 0 2 3 4 5 6 6b 7 | `adopted`, evidence = file + object reference |
| **Drawn or schematic map** (Tabula Peutingeriana, mappae mundi, picture maps, a treasure map) | as photo / scan, but without `frame_fit.py`; `map.geometry: schematic` with its distortion; its visual language as well | 0 1 (1b) 2 3 4 5 6 6b 7 | `measured`; visual-language rules `derived` |
| **Image without a map** (comic, magazine feature, poster, book illustration) | prepare it like a scan where colour and line are measured; stage 2 is its visual language instead of a legend (`references/visual-language.md`) | 0 (1) 2 3 4 5 6 6b 7 | `measured` for colours and lines, `derived` for visual-language rules |
| **Vector style** (QML, SLD, MapLibre JSON) | read the values | 0 3 4 5 6 6b 7 | `adopted`, evidence = file + layer |
| **Official catalogue** (ATKIS, ALKIS, PlanzV) | read the catalogue; the foreign catalogue wins — tailoring touches only frame, type, paper and the legend scaffold | 0 3 4 5 6 6b 7 | `adopted` |
| **Text brief** (“a 1970s school atlas”) | no `source` group; draft variants and show them in a Design artifact; the user chooses | 0 3 4 5 6 6b 7 | `assumed`; after the choice `by: user` |
| **Data first** (OSM, CLC, DEM) | no `source` group; class list → merge (at most 7 area classes plus one visible catch-all; variants of a class count one each) → one symbol per class | 0 4 5 6 6b 7 | `derived` |
| **Mix** | each source its own way | per source | per value |
| **Existing `tokens.json`** (an earlier run, a project's own file) | bring it up to date, then rebuild the design system: stage 5 *An existing file*; rounds only for what it lacks | 0 (4) 5 6 (6b) (7) | kept; new values `assumed` until confirmed |

- **Vector PDF / SVG:** `python3 $S/read_vector.py FILE --out 06-measurements [--sheet-mm WxH] [--page N]`
  → `vector.json`, `vector.md`; sizes, paper, type and the reference board: `references/sources.md`.
- **Text brief:** stage 0 first, then stage 3 = two or three comparable variants, all `assumed`; the
  user chooses in round 1 — what a variant holds and how to draw it: `references/sources.md`.
- **Data first, mix:** no coverage check without `source`, but the class merge is agreed in the
  tailoring; a data class without a source symbol gets an `add`. Details: `references/sources.md`.

### 1 · Prepare the images (photos and scans)

Details and failure patterns: `references/image-prep.md`.

```bash
S=<skill>/scripts
python3 $S/inventory.py raw/*.jpg --out 01-inventory
python3 $S/rectify.py raw/overall.jpg --auto --mm 297x210 --out 02-rectified --name sheet   # check sheet-corners.jpg
#   exit 3 = no plausible sheet found; it wrote 02-rectified/sheet-grid.jpg: read the corners off it, then
python3 $S/rectify.py raw/overall.jpg --corners "x,y x,y x,y x,y" --mm 297x210 --out 02-rectified --name sheet
#   --mm only when the size is known; else leave it out (corner aspect kept) and record "sheet size unknown"
python3 $S/mosaic.py --base 02-rectified/sheet.png --images raw/close*.jpg \
        --out 03-mosaic --px-per-mm 12 --base-px-per-mm <from sheet.json> --exponent 8
python3 $S/enhance.py 03-mosaic/mosaic.png --out 04-prepared --flatten
```

**Look at every result** (a scaled preview), not only the numbers: a registration can report many
inliers and still be degenerate. `registration.json`: error ≤ 2 px good, > 4 px a fold or bulge.
`enhance.py` writes `paper-mask.png` — look at it; if it lies on courtyards or the wall, set
`--paper x,y,w,h`. **Measure on measure.png** (white balance only); view.png is for looking.

- **The close-up mosaic is for geometry, not colour:** take colour samples inside one photo's area
  (`coverage.png`), away from seams.
- **Glare** (`glare_advice` in `inventory.json`): more photos of the whole sheet, fused without the
  sheen, enhanced into their own folder; **colours** are then measured on `04-prepared/deglare/measure.png`,
  sizes on `04-prepared/measure.png`. Report `glare_left_share`; limits: `references/image-prep.md`, *Deglare*.

  ```bash
  python3 $S/mosaic.py --deglare --base 02-rectified/sheet.png --images raw/overall2.jpg raw/overall3.jpg \
          --out 03-mosaic/deglare --px-per-mm 12 --base-px-per-mm <from sheet.json>   # same grid as 03-mosaic
  python3 $S/enhance.py 03-mosaic/deglare/mosaic.png --out 04-prepared/deglare --flatten
  ```

### 1b · Restore faded colours (optional)

Runs when the user wants the original colours of a faded, yellowed or film-aged print. A warm cast in
`inventory.json` is the light, not fading. The palette is restored, not the photo: measured
(`source.palette`), restored (`restored.palette`) and stronger (a tailoring `adapt`) stay apart.
In stage 0, ask for references — flags, legend fields, an unfaded corner, the publisher's manual —
with every ink strongly in **two** of them. **Without references there is no restoration** (with
the neutral paper target, restored equals measured): say so, and offer “stronger” instead. List
them in `05b-restored/references.csv` after stage 1; run once stage 3 has written `source.palette.*`:

```bash
python3 $S/restore_colors.py --references 05b-restored/references.csv --tokens tokens.json \
        --out 05b-restored --image 04-prepared/measure.png --into tokens.json   # deglare: 04-prepared/deglare/measure.png
```

Paper row, checking points, reading the report, almost grey maps, the tailoring question: `references/restore.md`.

### 2 · Analyse

Coarse to fine (`references/analysis.md`): sheet layout → plates and colour climate (tint series!) →
line stacks in mm → symbols by form → type roles → generalisation and minimum sizes → what is missing.
A drawn map or an image without a map adds its visual language (`references/visual-language.md`); a
vector source skips the measuring and only names its values and groups them into roles.
Note for stage 5 the source's legend groups and their order, which areas border each other (`touches`) and the
drawings that are no stack of layers (scale bar, north arrow: `form: special`, one SVG each).

```bash
python3 $S/colors.py 04-prepared/measure.png --out 05-colors --k 12 --area x,y,w,h \
        --sample "water=x,y,25" --core "title=x,y,w,h:chroma" --core "type=x,y,w,h:dark"
python3 $S/measure.py 04-prepared/measure.png stroke --px-per-mm 12 --area … --darker-than 0.5 --ink "#…" --json 06-measurements/measurements.json
python3 $S/measure.py 04-prepared/measure.png blobs  --px-per-mm 12 --area … --darker-than 0.42 --min-mm 2 --json 06-measurements/measurements.json
python3 $S/measure.py 04-prepared/measure.png width  --px-per-mm 12 --across x1,y1,x2,y2 --ink "#…" --json 06-measurements/measurements.json
python3 $S/measure.py 04-prepared/measure.png streets --px-per-mm 12 --area … --color "#…" --json 06-measurements/measurements.json
python3 $S/measure.py 04-prepared/photo.png ruler --area x,y,w,h --tick-mm 1 --json 06-measurements/measurements.json
```

Check samples for plausibility: a “building” sample that returns paper white missed its target.
For `stroke`, pass the line's colour from `05-colors` as `--ink`; without it, blur makes thin strokes
read too wide, and the log marks them `"width_is_upper_bound": true` when the line's core is weaker than
90 % of a clearly thicker stroke of the same ink in the area, or, when there is none (and for `width`), when its
cross-section is rounded instead of flat-topped. A reference lighter than the
line's core (a centroid that took in edge pixels) reads slightly wide: 20 % towards paper ≈ +0.03 mm.
`width` is for lines that give no clean mask, for example at an area edge: one profile across one stroke
(`--across` in px, ending on the background on both sides), each side against its own background.
`streets` measures streets drawn as an area between casings (mask from the street fill, one entry per street).
`ruler` takes the scale from a ruler photographed with the sheet (ticks only, no digits in the strip) instead
of control points on the sheet, and stops with “no clear tick period” rather than guess.

**Scale and projection from control points, not from the scale bar.** A printed bar can be wrong (Landpartie: bar
1:506 000, content 1:436 000). Measure three or more well-spread points on the rectified sheet whose coordinates you
know (stations, towers, bridges) and let `frame_fit.py` fit them in candidate projections; the one with rotation ≈ 0 and
the smallest residuals is the map's projection. Record the fit as `map.scale` and `map.projection` (root extension,
`tokens-format.md`, *Map geometry*) with the fit as evidence; round only to a value that keeps the layout (check
that the area still fits the sheet). Only for `surveyed` geometry: a schematic map has no projection to fit.

**World maps:** `--world` scans Robinson, Winkel Tripel, Eckert IV, Mollweide, Miller, Plate Carrée and Natural Earth
over central meridians (`--world-meridians`, default `-180:180:10`) instead of Transverse Mercator. A map centred on
the Pacific shows in the winner's `lon_0`. Where the edges have no graticule intersections, take coastal points (capes,
river mouths, isthmuses): at least six, spread over all four quadrants, collected in one CSV with the header
`name,u_mm,v_mm,lon,lat` (`--points FILE`, combinable with `--point`). Cylindrical projections cannot tell `lon_0` apart
(it only shifts the map); of equal fits the script takes the `lon_0` nearest the middle of the points. A projection
without an inverse (Winkel Tripel in older PROJ) gives `centre_lonlat: null` and the centre in `centre_projected_m`.

```bash
python3 $S/frame_fit.py --point "name=u_mm,v_mm,lon,lat" … [--scale <rounded>] --json 06-measurements/frame.json
python3 $S/frame_fit.py --world --points 06-measurements/points.csv [--scale <rounded>] --json 06-measurements/frame.json
```

### 3 · Write the source into tokens.json and prepare the questions

Write what the source has under the group **`source`** (`references/tokens-format.md`):
`source.palette` (OKLCH + hex, status, evidence), `source.size`, `source.typography`, `source.symbol`.
Invent nothing: year, publisher, printing process, scale only from the source or a cited reference.
A new file starts with `"formatVersion": "1.0"` in `$extensions["de.sternprodukt"]`; tokens-format.md ends with a
complete 1.0 file to copy the shape from.

```bash
python3 $S/build_tokens.py tokens.json --out 07-build          # checks the source, writes report.md
python3 $S/steps.py tokens.json --out 07-build --source --ink source.palette.<ink> --paper source.palette.<paper>
python3 $S/reference_board.py --image 04-prepared/view.png --colors 05-colors/colors.json [more …] \
        --extra 02-rectified/sheet.png --out 07-build --title "<source title>"
python3 $S/match_colors.py tokens.json --out 07-build --source [--library <their-library>.ase]
```

**Are the colours already defined?** (`references/colour-standards.md`) Look for the publisher's
corporate design manual first (web search; it names Pantone/HKS/CMYK/RGB/RAL with a page to cite),
then match against libraries: bundled RAL Classic approximations and whatever the user owns.
A match is a hypothesis for the tailoring round, not a replacement of the measurement.

`steps.md` groups the source's own values per family (strokes, symbol sizes, dashes, type sizes) into
a few named steps, shows which value falls where, and offers three systems for them — rounded, whole
multiples of one module, a modular scale — with how much each changes and merges; it picks the
coherent one when it stays within ~12 %. It also recognises casings (a street's edge: width per
side, layer kind `casing`, its own `clearance` family) and tones that are tint steps of one ink. Values
too small for the family's precision (0.004 mm) are listed under “rounds to 0”, not turned into steps. Lengths and formats in mm (sheet size,
scale-bar length, spacings) get no steps; `steps.md` lists them under “not a step family”.
Outside grids (ISO pens, a pt scale) only with `--grid`, when the user asks for one.
`reference-board.jpg` shows where each measurement was taken. Without `--check` here: the coverage check would fail until stage 5
(the plain run still lists the uncovered source elements; that is expected).

- Vector source: paper tone for `steps.py --paper`, no reference board — `references/sources.md`.
- The publisher's manual needs a publisher: if the source does not name one, ask who made it.
- A faded source **with references**: run stage 1b's `restore_colors.py` now.

### 4 · Tailor with the user

The core of the skill: `references/tailoring.md`, read before the first round. Show the reference
board, `steps.md` and the source report; then ask in this order:

1. Brief (confirms stage 0)
2. Rights
3. Catalogue match
4. Steps and names
5. Palette (measured, restored or stronger)
6. Symbols per legend group
7. Type
8. Relief per sheet type
9. Additions
10. Close

**No limit on rounds**; one AskUserQuestion call holds at most 4 questions, recommended option first.
A visual question shows its picture first (`compare_variants.py` on renderings of the same crop,
or a Design artifact). After every round write the decisions to `tokens.json` and the round to
`work/<project>/findings.md`. User not reachable: `QUESTION:` block, take the recommendation, record `"by": "assumption"`.

### 5 · Write the design system, build, check

From the answers: `palette`, `role`, `size`, `typography`, `symbol` — kept tones may alias
`{source.palette.x}`, steps are `derived` with their members as evidence, and symbol layers refer to
steps by alias: a line to `{size.stroke.thin}` (`widthMeaning: stroke`), a casing to `{size.clearance.thin}`
(`clearance-per-side`). Every symbol gets `group` and `order` (round 3). In the root extension: every decision under
`tailoring` (brief with `products`, round 1; decisions), one `content` class per drawn symbol (label, symbol, legend
text), `print` when the paper is printed. Format 1.0, field by field: `references/tokens-format.md`.

```bash
python3 $S/build_tokens.py tokens.json --out 07-build --check
python3 $S/steps.py tokens.json --out 07-build   # → steps-design.md: raw numbers left in the design system?
```

`--check` fails on a source element without a decision, a decision pointing nowhere, contrast errors,
missing status, hex/OKLCH drift, unresolved aliases, a tint with meaning lighter than luma 0.88, a pair of
touching areas (`touches`) closer than 0.05 luma without a form feature, an unknown format version and,
from format 1.0, a missing symbol group or order, width meaning or product list (before 1.0 these are
warnings "(required from format 1.0)"). Fix the cause in `tokens.json`, never in the
outputs. `report.md` lists the decisions and every assumption still to confirm. **Greyscale** findings
(`## Greyscale`): darken the tint, add a hatch or pattern, or name touching areas in `touches`;
`print.greyscale: false` only when the user says the style need not read in grey.

**An existing file** (no `formatVersion`: format 0.x): run `--check` first; each warning "(required from format 1.0)" is
one gap. Ask whether to migrate to 1.0 (recommended; stay on 0.x only while the project builds with its own older
`build_tokens.py`). Then follow `tokens-format.md`, *Migrating a project*: move what the file already decides, ask
what it lacks (rights, products, groups and order, content texts) as the tailoring rounds would, invent none of it,
set `formatVersion` last, and rebuild the design system (stage 6).

### 6 · Design System

The design system's files are built the same everywhere; how they are shown depends on where the
skill runs (see *Where this runs*). README order, specimens, rights and QGIS craft:
`references/outputs.md`.

```bash
mkdir -p <dir>/project/assets && cp 07-build/reference-board.jpg <dir>/project/assets/   # only if the rights round allowed the board
python3 $S/build_specimens.py tokens.json --out <dir>/project [--board assets/reference-board.jpg] [--size-family abmessungen] [--readme <dir>/project/README.md]
# after the hand-written components exist, once more with:  --single-page <dir>/project/preview.html
```

`--readme` fills the tables of the README between its `<!-- gen:NAME -->` markers (source, palette, roles, symbols,
type, assumptions, tailoring) and touches nothing else; with an unclosed marker it writes nothing and exits 1. Start
the README from the skeleton in `references/outputs.md` (*README skeleton*). `<dir>`: `design-system/` beside `tokens.json`,
or the existing one (`references/outputs.md`, *Where the folder lives*).
`--single-page` ends the page with the rights footer from `source.rights`.

The script writes the cards `B0_Palette`, `B1_Roles`, `C0_TypeRoles`, one `D01_<group>` per legend group (symbols in
`order`, each drawn by form) and `E0_Legend`, plus `F0_SourceReference` with `--board`; the chapter prefixes sort
them. The page titles the sizes section from its key: name it in the page's language (`--size-family`, default
`dimensions`, a–z only, no umlauts). `build_specimens.py` keeps cards it did not write (`--force` replaces them), so a hand-made card survives a
re-run.

- **Showcase first:** a component `A0_Showcase` (the prefix sorts it first) draws the whole sheet from the tokens on
  real data, plus a 1:1 detail — the system at work. When the sandbox cannot reach the data, give the user a recipe
  that filters for the scale on their machine and keeps the file small (≈ 50 MB; the desktop bridge times out on
  ≈ 100 MB). Private data still missing (hosts) may be fictional dummies, labelled as such in the card.
- **Symbol cards as a classic catalogue:** a row per symbol — legend swatch 1:1, the same ×4 (casings, caps, joins,
  dashes, hatch; translucent symbols half over a test strip of base areas), construction layer by layer, legend label.
  Tiles of real geometry did not read (Landpartie).
- **Readable furniture:** at 1:1 on screen a legend or info panel is illegible — show it ×2–2.5 beside the 1:1.

By hand: the rest of `README.md` (character, principles, sheet, tools, measurement log; the tables come from `--readme`), **E1_MapFragment** (every symbol together on invented
geometry, reading size), **E2_SheetLayout**, **Cover**, `components/bundle.css`, `design-system.json`
(last). Minimum for every system: the README's hand sections and E1_MapFragment; the others when the run has what
they need (data, a sheet product, the Design System type), else named as open (`references/outputs.md`).
`project/tools/`: the DTCG `tokens.json`, the build outputs, `steps.md`, the handover files, and a `.txt` twin of every
`.gpl`, `.typ`, `.yaml` and `.qml` (`palette.gpl.txt`; the viewer refuses the raw formats with 415, `references/outputs.md`).
`project/assets/`: the reference board if the tailoring allowed it. The run log (measurements, colour
samples, scripts written for this run) stays in the work folder, never in the artifact; hand it over
beside it (the folder, or a zip in a sandbox). Then show it:

1. Artifact tool lists the type **Design System** → create from it and follow the type's instructions.
2. Artifact tool without that type (e.g. Claude Code) → publish `project/preview.html` (one
   self-contained page, ≤ 16 MiB — scale the reference board down if needed).
3. No artifact tool, or a headless run → `project/` and `preview.html` stay local; say where.

Look at the specimens before calling it done.

### 6b · Probe on real data

The style meets real data before it is handed over, while it can still change. From the work folder, see what is there:

```bash
K=<skill>/../kanevas                                                        # kanevas sits beside this skill in the atelier plugin
ls "$K/SKILL.md"                                                            # no such file: kanevas is not installed; stop here
python3 "$K/scripts/qgis_run.py" env --tokens tokens.json; echo "exit $?"   # only with kanevas · 0: QGIS runs · 3: no QGIS
```

`qgis_run.py` is kanevas's: without kanevas there is nothing to run, and "kanevas not installed" alone chooses the
second branch.

- **kanevas there and exit 0:** read kanevas's `SKILL.md`, *Probe mode*, and its `references/probe.md`, and run the
  probe for each product kanevas builds (print with QGIS, screen with MapLibre), everything under
  `work/<project>/probe/`, the result in `probe/findings.md` (test sheet with its greyscale page, symbol check,
  greyscale report). The probe's `export/<name>.png` is then the `A0_Showcase` of stage 6.
- **No kanevas, exit 3, or no product kanevas builds:** the probe is the specimens and `A0_Showcase` drawn on real data
  by a run script (`references/outputs.md`, *A0_Showcase without QGIS*). Look at both at 1:1 for what a build would
  show: names that collide, classes that look alike, greys that merge, symbols too small for the scale. Write
  `probe/findings.md` in the shape of kanevas's (a section of findings, then *Proposals for the tailoring*); it and the
  reply start with the sentence `no test print and no QGIS check in this run`, followed by why (kanevas not installed,
  no QGIS, no such product). With kanevas but no QGIS, its `references/probe.md`, *Without QGIS*, adds what runs
  without it.

**The area**, the same in both branches: the place the brief names, else ask; with nobody to ask, the densest part of
the data (most features and most content classes in one box). Data smaller than that box is probed whole, when its
extent fits the page at the product's scale.

**Style or data.** A finding that changes `tokens.json` is about the style and becomes a tailoring question: a symbol,
tone, size or role, and a content class the data needs but the style lacks, such as the visible catch-all for an area
layer's unmatched values (*Ways by source type*, data first). A finding that changes only `data-sources.yaml` or the data
goes into the handover: which value maps to which existing class, which class a layer's `else` names, an `else:` count,
a floor, a class without data. A layer whose values all have a class still names an `else`: its most general class.

**Findings back into the tailoring.** Each style finding is a tailoring question (stage 4, same rules: its picture
first, the probe's `stages/<n>.png` or the showcase crop; user not reachable → `QUESTION:` block, the recommendation,
`"by": "assumption"`). Record the answer as a decision with a reason starting `probe:`. A changed token is `adapt`, with
`from` its `source` path when it grew from one, else its own path (`from` and `to` both `symbol.chapel`); a new token is
`add`. A new role takes an existing tone first (round 5): a halo for names is `role.text.halo`, usually the paper tone,
which kanevas draws as a 0.4 mm label buffer. Then run stages 5 and 6 again and look once more: with kanevas rebuild the
probe (`make stage5` or `make style` in `probe/<product>`; it reads `../../tokens.json`), without it redraw the
showcase, and note in `findings.md` what changed.

No data for the area (the sandbox cannot reach it, the user has none at hand): give the user a fetch recipe (stage 7,
shell recipes); until the data is there the probe is open, and the handover says so. Headless benchmark runs skip 6b
(task skipped, reason: headless).

### 7 · Handover: where the work goes next

The brief names the target(s); `references/handover.md` says what each gets. Usually:
- **Claude Code** builds the map. Both kickoffs name the contract: format 1.0, `tailoring.brief.products`, the
  `content` classes (what the map shows) and the rights.
  - **With kanevas** (beside this skill, as in 6b): the short kickoff `kanevas-kickoff.md`. kanevas takes
    `design/tokens.json` and writes `data-sources.yaml` and `.claude/rules/map-style.md` itself (its scaffold).
  - **Without kanevas:** the long kickoff `claude-code-kickoff.md` (the build prompt for a fresh session),
    `data-sources.yaml` (format 1.0: every layer with its file, fields, licence, attribution, CRS, fetch and prepare
    commands, and the content class or classes it fills; look sources up with geodaten-quellen) and
    `.claude/rules/map-style.md`.
- **Claude Design** — a brief for `/design` (Claude Code) or a Design artifact (app).
- **Figma** — `tokens.json` plus the import rules (no `source`, count check, units).
- **An existing project** — merge into its `tokens.json`.

**When the source is not a map** (an image without a map, a text brief), there is no reproduction
prompt and no legend of the source: the handover names the visual language and the content from data,
“a map of X in the visual language of Y”, never “redraw Y”.

Templates in `assets/handover/`; the filled files go to `project/tools/handover/` (`kanevas-kickoff.md`, or
`claude-code-kickoff.md` with `data-sources.yaml` and `map-style.md`; `claude-design-brief.md`, `figma.md`).
Fill every slot, then check:

```bash
grep -nE '<[^>]*$|^[^<]*>|<[^>]+>' project/tools/handover/*
```

**The handover holds data and text, no code from the run.** With kanevas there is no code to hand over. Without it,
the only code is the skill's own `build_tokens.py` with the three modules it imports (`tokens_io.py`, `map_assets.py`,
`colorspace.py`, shared with kanevas), which the receiving session copies (long kickoff, section 3). Scripts written during the run carry its paths and stay in
the run log; the receiving session writes its own. Code worth reading goes separately, labelled as reading material.
Nothing may sound like “copy this and run it” to the user.

Shell recipes the user pastes (data the sandbox cannot reach) must run in bash and zsh: arrays for optional flags
(`U=(); [ -f x ] && U=(-update -append); … "${U[@]}"`), no `#` comments inside pasted functions, `curl -f` so an error
page is not saved as data. OSM extracts from Geofabrik (2026) are GeoPackages, `*-latest-free.gpkg.zip` (layers
`gis_osm_*_free`, geometry `geom`, CRS84); take the URLs from `https://download.geofabrik.de/index-v1-nogeom.json` —
the old `.shp.zip` paths redirect to the start page. Filter with `-dialect OGRSQL` and `-t_srs` (`OGR_GEOM_AREA` counts
in source units: square degrees), then `-simplify` in metres on the projected copy.

Hand over in this order: decisions and assumptions → what the checks and the probe found → one copyable block per
target → the files (`project/tools/handover/`) → where the run log is. Close with which values are measured,
which assumed, and what to photograph or measure next to turn assumptions into measurements.

## Where this runs

- **Claude Code in the terminal** (the main place; install the skill as described in the README, *Install*): local files,
  QGIS and the photos are at hand. Python: if `make -C <skill> deps` (or `deps-images` for the photo stages) fails, run `make -C <skill> venv`
  and use the interpreter it prints (a virtualenv under the cache directory, not in the skill folder). Questions via AskUserQuestion; visual variants for the
  tailoring via `/design` or a comparison page with a "Copy as prompt" button; artifacts as in stage 6.
- **Windows:** `python` or `py` instead of `python3`, and no `make`: `python -m venv <dir>`, then
  `<dir>\Scripts\python -m pip install -r requirements.txt`, tests with `python -m unittest discover -s tests`.
  The scripts read and write UTF-8 themselves; the reference board falls back to Arial.
- **Claude app** (claude.ai, desktop): the Design System and Design types, the reference board in the
  artifact; the skill is uploaded as a package (`make package`).
- **Headless** (`claude -p`, e.g. `bench/bench.sh`): no questions and no artifacts — only benchmark
  runs in scripted mode.

## Conventions

- Files, identifiers and prose in English; established German map terms in parentheses where they help. QGIS menu paths in the English UI. Talk to the user in their language.
- `tokens.json` follows format 1.0 (`formatVersion`); a file without it is 0.x and is migrated, not rewritten.
- Print in mm and pt, screen in px; both where both are needed.
- Free fonts (OFL/Apache), one family per role with the needed cuts, woff2; licence noted.
- Work files and photos stay in the work folder.

## Benchmark runs

A message starting with `benchmark <name>` (e.g. `benchmark neuruppin` with the six leaflet photos)
is a benchmark run: read `evals/<name>-benchmark/benchmark.md` and follow it — settings from the start
line, run rules, the scripted answer sheet, the report format. The skill's version is the `version` in `../../.claude-plugin/plugin.json` (the plugin manifest), else `unversioned`.

## Tests

- `make test` — unit tests (token checks, format 1.0 and the 0.x migration warnings, tailoring coverage, steps, colour matching).
- `make synthetic` — stages 1–2 on the synthetic phone photos against the known truth (buildings #918eaa, courtyards #d0cede, water #aba7af within ΔE_OK 0.03, solid #3c3955 within 0.04), in three passes: normal; glare (three copies of the overview with a reflection each, fused with `mosaic.py --deglare`: the same limits, and at most 0.5 % glare-left); faded (bleached photos in `evals/faded-photo-restore/files/`, solid and water as references, the paper cluster nearest the neutral paper target: buildings and courtyards after `restore_colors` within ΔE_OK 0.05 of the truth, and where unrestored they are off by 0.02 or more, at most half of that left). Run it after changing an image script.
- `evals/`: scenario cases (synthetic photos, a MapLibre style as source, a vector SVG as source, a text brief, faded photos to restore, data first with CLC) and the Neuruppin benchmark (`bench/bench.sh`, log in `runs-<name>.tsv` next to the runs).

## References

| file | read when |
|---|---|
| `references/findings.md` | once at the start; when a decision is contested; arguing why a rule exists |
| `references/sources.md` | stage 0, any non-photo source, rights questions |
| `references/image-prep.md` | stage 1; mosaic problems, colour casts, glare |
| `references/restore.md` | stage 1b: faded colours, `references.csv`, reading `restore-report.md` |
| `references/analysis.md` | stage 2 |
| `references/visual-language.md` | stage 2 for an image without a map or a drawn map: line, hatching, type, ornament, narrative devices |
| `references/tokens-format.md` | stages 3 and 5; an existing `tokens.json` (*Changes from 0.x*, *Migrating a project*); the example 1.0 file at its end |
| `references/colour-standards.md` | stage 3: are the colours defined somewhere (CD manual, spot inks, RAL)? |
| `references/tailoring.md` | stage 4 — always |
| `references/catalogue.md` | stage 4, round 3: reference catalogue per theme, legend groups, style per group, inset maps |
| `references/glossary.md` | explaining a technical term to the user (first use in a question) |
| `references/outputs.md` | stages 5–6: cards, README skeleton, the minimum by hand; QGIS and MapLibre details |
| `references/reading-python.md` | reading or changing a script |
| kanevas's `SKILL.md` (*Probe mode*) and `references/probe.md` | stage 6b with kanevas installed |
| `references/handover.md`, `assets/handover/` | stage 7: kanevas kickoff or long Claude Code kickoff, Claude Design brief, Figma import |
| `data/` | bundled RAL Classic approximations (MIT, with attribution) |
| `README.md` | for people: how to use, install, test run, review, diagrams of stages and tokens.json |
