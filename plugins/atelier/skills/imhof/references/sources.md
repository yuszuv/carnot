# Sources: what a map style can be distilled from

Every source needs its own way in, but they all end in the same `tokens.json`. The table says what
a source yields and which status its values get; SKILL.md, *Ways by source type*, says which stages
each way runs.

| Source | yields | colour status | size status | way in |
|---|---|---|---|---|
| **Phone photo** of a printed map | everything, but noisy | `measured` after white balance, with an assumption about the paper | `measured` if the sheet size is known, else relative | `image-prep.md` |
| **Scan / digitised copy** (IIIF, PDF, JPEG) | clean colour and line; scan calibration often unknown | `measured`; evidence: “digitised copy, calibration unknown” | `measured` via dpi or scale bar | as photo, from `enhance.py` on |
| **Vector PDF / SVG** of a finished map (an export, not a style) | every drawn object's fill, stroke and type; no classes, no zoom levels | `adopted`; evidence: file + object reference | `adopted` in mm if the file has a physical size, else user units | `read_vector.py`, below |
| **Drawn or schematic map** (Tabula Peutingeriana, mappae mundi, picture maps, a treasure map) | colour, line, type, and a visual language; geometry not true to the ground | `measured`, as photo or scan | `measured`, but no scale or projection | as photo or scan without `frame_fit.py`, below |
| **Image without a map** (comic, magazine feature, poster, book illustration) | colour, line, type, ornament, narrative devices; no legend | `measured` | `measured` for lines; rules `derived` | `visual-language.md` |
| **Text brief** (“a 1970s school atlas”) | nothing measured: a genre as you know it | `assumed` | `assumed` | variants first, below |
| **Vector style** (QML, SLD, MapLibre/Mapbox style JSON, basemap.de style, CartoCSS) | exact values, classes, zoom levels | `adopted` | `adopted` (mind the unit: px vs mm) | read values, do not measure |
| **Official symbol catalogue** (ATKIS-SK DTK10/25/50/100, ALKIS-SK, PlanzV) | binding classes, symbols, sizes | `adopted` | `adopted` | read the catalogue; **the foreign catalogue wins** |
| **Data first** (OSM, CLC, ATKIS Basis-DLM, DEM) | classes, no design | – | – | class list → one symbol per class (`derived`) |
| **Mixed**: source for the look, data for the content; or palette from one source, type from another | the usual case for map apps | per value | per value | each source its own way; distil the source first, then map data classes onto its roles |

## Rights before technique

Settle this before the first step and record it in `$extensions["de.sternprodukt"].source.rights`:

- **public domain** (author dead > 70 years, or officially free): the reference board may go into the artifact, with work, page, scale, source and licence in the caption.
- **protected or unclear** (modern town maps, publishers' maps, leaflets, logos): reference only. The artifact gets redrawn specimens and measured values. Photos, mosaics and crops stay in the work folder. Coats of arms, logos and word marks are not rebuilt, not even “in the style of”.
- **data**: the data licence (ODbL, dl-de/by-2-0, CC BY 4.0) belongs in the source line of every map built with the system, not in the palette. `source.rights` holds the licence id **and** the attribution line verbatim (the provider's credit line as the provider words it, not a licence id alone). The design system README (*Source*), the footer of `preview.html`, the kickoff prompt and `data-sources.yaml` carry that line unchanged; take it from the provider or from `geodaten-quellen`, never from memory, except the provider's standard credit line below, marked unchecked. When the provider's page cannot be fetched (offline, 503), write the provider's standard credit line (for CLC the EEA/Copernicus line) in `source.rights` and everywhere above, mark it unchecked in `assumptions`, and name the check as an open question; the line is never left out. The licence of open data is published by the provider, so this is no invented licence. Palette and QGIS files need not.

The design itself (colour climate, line hierarchy, roles) is not protected. Copying the map image,
a logo or the typesetting is.

## Good places for sources (public domain or open)

Paths, no promises about single sheets — check the licence on the object.

- **Wikimedia Commons**: Andrees, Stieler, Meyers, early Putzger; Polona mirror (Biblioteka Narodowa)
- **e-rara** (Swiss libraries): e.g. the Ryhiner collection's Rhine maps 1702–1801 (*Cursus Rheni*, doi:10.3931/e-rara-96655) incl. Pedetti 1794 — Public Domain Mark per object
- **David Rumsey Map Collection**: high resolution, licence per object (mostly CC BY-NC-SA)
- **SLUB Kartenforum / Deutsche Fotothek**: Saxon survey sheets, historic town plans, georeferenced
- **Arcanum / Mapire**: Habsburg military surveys — tiles are token-protected, view and georeference only
- **IIIF servers** of large libraries: full-resolution crops through the Image API (`/full/max/0/default.jpg`)
- **Official**: TopPlusOpen and basemap.de (BKG) as living vector styles; their style JSON is a “vector style” source

Getting geodata itself: skill `geodaten-quellen`. Statistics per area: `statistik-quellen`.

## Way in: vector style

1. Fetch the style (MapLibre `style.json`; QGIS `.qml`/`.qpt`/style DB; SLD).
2. Extract every layer colour and map it to **roles**: layers that share a colour and a meaning are one role.
3. Line widths: MapLibre gives px **per zoom** (interpolation expressions). For print convert to mm, but treat it as a judgement, not arithmetic: 1 px ≙ 0.2646 mm at 96 dpi, yet screen styles are drawn for screens. Record the conversion in the evidence.
4. Type: `text-font` stacks → families; italic water names and similar conventions → type roles.
5. Status `adopted`, evidence = file + layer id.

## Way in: data first

1. Pull the class list from the data (OSM tags, CLC codes, ATKIS object types). Per class: geometry type, frequency, scale range.
2. **Merge** classes until the palette carries them: at most 7 area classes plus one visible catch-all. Every area symbol is a legend entry, so a class drawn in variants, such as forest by leaf type, counts each variant as a class; everything else goes into the catch-all, which is drawn and named in the legend.
3. Design one symbol per class from the basic forms (line/point/area/special/label), with a role, never a literal.
4. Raster: **resampling by data type** — categorical `nearest`/`mode`, analytic DEM `bilinear`, hillshade `cubicspline`, photos `lanczos`, counts `sum`, means `average`.
5. Relief: hypsometry on the DEM (QML with discrete classes) or hillshade in multiply mode; slope classified as a tint. **Hachures are not hatching**: hachures carry relief, hatching is an area pattern.
6. Status `derived`, evidence = data source + rule (“CLC 2xx merged into arable land”).

## Way in: vector PDF or SVG of a map

An export of a finished map (from Illustrator, Inkscape, QGIS, a print shop's PDF) carries the drawn
values themselves. Nothing is measured; everything is read.

1. Read it: `python3 read_vector.py map.svg --out 06-measurements [--sheet-mm 420x297]` (PDF: `--page N`,
   needs pdfplumber, `make deps-vector`). `vector.md` lists fills, strokes and type by frequency, each
   with up to five object references (the SVG `id` or `<tag>#n`, for PDF `p<page>:<kind>#n`). Symbol
   instances and clones (`<use>`) are followed and referenced as the use (`id` or `use#n`); a note
   names any `<use>` whose target is missing — those objects are not in the tables.
2. **Size.** With a physical width/height (mm, cm, in, pt) the widths are in mm. Without one the file
   has `units: "user"` and a note: ask for the sheet size and read again with `--sheet-mm`; never
   guess mm. A `px` inside an SVG is a user unit, not a screen pixel — `read_vector.py` converts it
   through the viewBox.
3. **Colours.** Group the fills and strokes into tones by function (water, built-up area, text), not by
   hex order. A PDF's CMYK stays in the evidence (`cmyk`, naive hex, no ICC profile); spot colours
   keep their separation name. The paper is the page or background fill; a file without one gets
   `source.palette.paper` white with status `assumed` (“no background in the file”) — `steps.py
   --paper` needs a tone. An entry with `opacity` below 1 (a 30 % forest fill) is the paint as given,
   not the colour seen on paper: keep the hex and carry the opacity into the layer style
   (`fill.opacity`, `line.opacity`). A PDF's transparency is only noted (ExtGState values), not read
   per object.
4. **Type.** `size_pt` goes to `printSize` (pt). The DTCG `fontSize` is the screen size in whole px, a
   decision of its own (`tokens-format.md`, *Units*), never pt × 4/3.
5. Status `adopted`, evidence = file + object references from `examples`. Stage 2 is short: no
   `colors.py` or `measure.py`, no reference board (there is no image to locate measurements in).
6. A fragment (a handful of objects, one per family) gives no steps worth naming: ask for the full
   export before the tailoring.

## Way in: drawn or schematic map

A map drawn by eye or bent on purpose (a road strip stretched east–west, important places drawn big)
is prepared and measured like a photo or scan (`image-prep.md`), with two differences:

- Its geometry is not true to the ground: no `frame_fit.py`, no scale from control points. Record
  `$extensions["de.sternprodukt"].map` with `"geometry": "schematic"` and a sentence in `distortion`
  (“east–west stretched about 20-fold; important places drawn large”).
- Its look lives as much in how it is drawn as in its colours: analyse its visual language as well
  (`visual-language.md`).

## Way in: image without a map

A comic page, a magazine feature, a poster or a book illustration can lend a map its visual
language. Colours and lines are measured as on a scan; there is no legend to read, so the analysis
follows `visual-language.md` instead of the legend groups. Its rules become `derived` values with
the image as evidence. There is no reproduction prompt: the handover asks for “a map of X in the
visual language of Y”, with the content from data.

## Way in: text brief

Only words (“like a 1970s school atlas”, “a calm map for hikers”):

1. What the genre looks like is your knowledge, not a measurement. Every value is `assumed`, evidence
   = the brief plus “genre convention, not measured”. Do not cite a year, publisher or ink set as fact.
2. **Stage 0 first.** Products (medium and tool each), scope, rights and geometry decide what the
   variants have to show; settle them before drawing anything. They go to `tailoring.brief`.
3. **Stage 3 is the variants.** There is no `source` group. Draft two or three named variants, each
   a small design system of its own in `variants/<name>/tokens.json`, and check each with
   `build_tokens.py --check`. A variant holds, before any tailoring:
   - root `$extensions["de.sternprodukt"]`: `name`, `prefix`, `source` with `title` (“text brief: …”,
     the brief quoted) and `rights` (“no source; genre convention”), `tailoring.brief` from stage 0,
     `map` if the products are maps;
   - `palette`: the paper and every tone the crop uses, each `assumed` with the evidence above;
   - `role`: the roles the symbols and type use (colours in symbols are role aliases);
   - `size`: a few stroke steps (mm) and type steps (pt);
   - `typography`: at least a label role and a title role, free fonts;
   - `symbol`: one per content class the crop shows — the classes the products need most.
4. **Draw them comparably.** The same crop for every variant: invented geometry (one SVG template
   with the token values filled in, like the E1_MapFragment of stage 6), the same content, rendered to
   PNG at the same size. Renderer: `rsvg-convert -w 1600 in.svg -o out.png` (librsvg), else
   `cairosvg` (pip) or the Inkscape CLI (`inkscape in.svg --export-type=png --export-width=1600`);
   the skill ships none. Without any of them, draw the template with Pillow in a run script (shapes
   and text at the token values) and keep the script in the run log. **Quote family names:**
   `font-family="'Source Sans 3', sans-serif"`. Unquoted, a word that starts with a digit (`3`) is
   not a valid CSS name, the whole declaration is dropped and the renderer silently falls back to
   its default font. Real data comes later, in the map build, not in the variants. Then
   `compare_variants.py "A muted=variants/a.png" "B bright=variants/b.png" "C relief=variants/c.png" --box 0,0,1,1 --out 07-build/variants.png`
   (`--mark` only when the variants differ in a few places). Show that image (and a Design artifact
   with the variants as frames, where there is one) **before** the first question.
5. **Stage 4, round 1:** the user picks one or mixes (“palette from A, type from B”). The chosen file
   becomes `tokens.json`; the values stay `assumed`; each top-level group gets one decision
   `{"decision": "add", "to": "palette", "by": "user", "reason": "variant A chosen"}`. The unchosen
   variants stay in the work folder. The other rounds follow as usual.
6. `build_tokens.py --check` passes even when every value is assumed; the report's assumption list is
   the only sign. Say in the handover that the system rests on assumptions.
7. Offer a way to evidence: a public-domain example of the genre (*Good places for sources* above; for
   recent genres mostly protected, so reference only) or a copy the user owns. That source then takes
   its own way, and its values replace the assumptions.
8. The handover names the visual language and the content; there is no source to reproduce.

## Way in: mix

Each source runs its own way (palette from A by photo, type from B by vector export, content from
data). The status and evidence per value keep them apart: name the source in every evidence. Rights
are settled per source.

