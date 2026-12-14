# Analysis: what to read off a map source

Work from coarse to fine. Every stage ends in entries in `tokens.json`, each with status and
evidence. Keep established cartographic terms precise: symbol (German *Signatur*), tint/wash
(*Kolorit*), legend (*Zeichenerklärung*), generalisation, hillshade (*Schummerung*), hachures
(*Schraffen*) versus hatching (*Schraffur*).

## 1 · Sheet layout (outside in)

The sheet first, then the map. Record:

- **format and division**: sheet size, folds, map field(s), side column, head, foot.
- **map fields**: how many, scale of each (read the scale statement, else `assumed`), insets, overview maps, continuation maps.
- **frame**: single/double, graduation, search grid (letters/numbers — is “I” or “J” skipped?), zebra.
- **margin elements**: title, legend, scale bar (its division!), north arrow, imprint, source line, index.
- **grids**: a sheet grid names a place on the sheet, a map grid names a place on the ground. If one is missing, record that too.

## 2 · Plates and colour climate

A printed map is made of printing plates. Find the plates first, then the colours:

1. `colors.py` on **measure.png**, whole map field, k = 10–14. Then once per sub-map (other scales have other classes).
2. Read the **tint series** (`colors.py` reports them): clusters of one hue on the mixing line to the paper are **one** ink in steps → `violet`, `violet-50`, `violet-20`, not three colours.
3. **Low-chroma clusters** carrying a hint of the main hue: often shadow, fold or a grey component rather than an ink. Cross-check with `--sample` at several places; if the value drifts across the sheet it is light.
4. **Core colours of thin symbols** (type, lines) with `--core "name=x,y,w,h:dark|chroma"`. Edge pixels are mixtures; only the core counts.
5. Write the **plate model** down: e.g. “one ink (violet) in 3 steps + signal red” (Neuruppin), “grey base plate + carmine plate” (a 1952 atlas thematic sheet), “four-colour washes over paper” (atlas).

Colours go into `tokens.json` as OKLCH (L, C, h) plus hex. Status `measured`, evidence = object +
measurement file. Derived intermediate steps (for screen states) lie on the same mixing line and
are `derived`.

## 3 · Line hierarchy

For every kind of line: purpose, colour, width (mm), pattern, stack.

- **Stack bottom → top** (casing): e.g. major street = casing 2.1 mm solid + fill 1.8 mm paper; the visible casing is then (2.1 − 1.8)/2 = 0.15 mm.
- **Patterns** in mm (`[dash, gap]`), ladders (railway), ticks (sleepers), dotted lines (borders).
- Write the **hierarchy as a rule**, not just values: “more powerful = wider + more saturated” (borders), “water has rank” (river/stream/brook), “a border is a band with a core”.
- Measure with `measure.py stroke`. Below 0.15 mm the value is “hairline”, not an invented decimal.
- Where a line gives no clean mask (a line at an area edge, a line between two fills), take one profile across it:
  `measure.py width --px-per-mm 12 --across x1,y1,x2,y2 --ink "#…"` (start and end on the background, 3 px or more beyond
  the stroke). `width_mm` is the integral of the ink share, `fwhm_mm` the width at half maximum; each side is unmixed
  against its own first plateau after the edge, so a fill on one side does not widen the line.
- Known limit: the edge of a stroke is where its profile falls to half of its own height. A tint band beside the line whose
  contrast to the ink is less than half (a very dark tint) never reaches that edge, so the band is not read as the
  background and the line reads a little too wide; use `--ink` and check such lines by eye. Beside a dark tint band of 2 px
  or less the line still reads about +0.05 mm too wide, even with `--ink` (a blurred 0.4 mm line on such a band reads
  ≈ 0.45 mm); on a band of 3 px or more it reads within 0.02 mm.
- Without `--ink`, anti-aliased sharp lines of about 2.4-3.6 px (0.2-0.3 mm at 12 px/mm) and 1 px lines may get
  `width_is_upper_bound` too, because their cross-section is as rounded as a blurred one; that is the cautious side,
  and `--ink` removes the doubt.
- Streets drawn as an area between casings: `measure.py streets --px-per-mm 12 --area … --color "#…"` (the street fill).
  One entry per street with `median_mm`, `p10_mm`, `p90_mm`; widths are 2 × the distance to the edge along the centre line,
  without junctions and street ends. They are whole-pixel distances: read them to ±1 px (≈ 0.08 mm at 12 px/mm).
- A ruler photographed with the sheet gives the scale of that photo without control points on the sheet:
  `measure.py ruler --area x,y,w,h --tick-mm 1` reads the tick spacing from the strip (ticks only, no digits) and
  stops with “no clear tick period” rather than guess.

## 4 · Symbols (a symbol catalogue in the Diercke tradition)

Every symbol gets a basic form:

| form | what | in tokens.json |
|---|---|---|
| **line** | street, railway, border, river | `layers` (stack), width mm, dash |
| **point** | place, sight, parking, church | shape, size mm, fill, outline, content (number, letter) via a type role |
| **area** | buildings, water, forest, tint | fill, outline, **texture** (so greyscale print still reads) |
| **special** | anchor, signpost arrow, shield, cross on dot | SVG next to tokens.json, redrawn — never cut out of the photo |
| **label** | street name, place name, water | type role (§5) + placement (along line, spaced across area, with/without halo) |

Groups in the order a map is built (`references/catalogue.md`): water · relief · vegetation and land use ·
settlement · transport · boundaries · places · economy · tourism and services · margin · small scales.

Sizes with `measure.py blobs` (point symbols) and `distance`. For discs with content (a number)
read the bounding box, not the area.

## 5 · Type roles

One role per object class: class → character → cut → size → tracking → case → colour → placement.
The classic order (Andrees 1912 and earlier systems built on it):

- water **italic**, in the water colour; landscapes spaced italic; states and regions spaced capitals; places upright, size by rank; technical text in grotesque or mono.
- **few size steps** (5–7), floor 5.5–6 pt.
- modern town maps: one humanist sans in two or three widths carries everything; hierarchy from weight and width.

Identifying type: note the features (serifs, contrast, axis, a/g shapes, width, figures), then pick
a **free** approximation (OFL/Apache), status `derived`, and name what differs. Never rebuild a
publisher's or a town's typeface; logos and word marks never.

Proven free families: Fira Sans (+ Condensed, Extra Condensed) · Source Sans 3 / Source Serif 4 ·
EB Garamond · Cormorant · Libre Franklin · Arimo/Tinos (metric Helvetica/Times) · Bitter (slab) ·
Gentium · Noto Sans Mono · BetecknaGS (cartographic).

## 6 · Generalisation and scale

- smallest objects drawn per map field (mm on the sheet) → generalisation threshold (e.g. 0.3 mm).
- what disappears at smaller scales, what is merged (block mass instead of buildings)?
- minimum sizes: stroke, point symbol, type.
- **screen translation**: not mechanically mm × 3.78 (px at 96 dpi); a screen size is its own decision, and symbols under 2 mm need a larger screen step (`references/tokens-format.md`, *Units*). Both values go into `tokens.json`.

## 7 · What is missing

Absence is a finding: no north arrow (north-up), no relief, no halo around type, no colour for
green. These choices of the source go into the README under “Character”; otherwise the next model
adds them unasked.
