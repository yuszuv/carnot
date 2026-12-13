# Sources: what a map style can be distilled from

Every source needs its own way in, but they all end in the same `tokens.json`. The table says what
a source yields and which status its values get.

| Source | yields | colour status | size status | way in |
|---|---|---|---|---|
| **Phone photo** of a printed map | everything, but noisy | `measured` after white balance, with an assumption about the paper | `measured` if the sheet size is known, else relative | `image-prep.md` |
| **Scan / digitised copy** (IIIF, PDF, JPEG) | clean colour and line; scan calibration often unknown | `measured`; evidence: “digitised copy, calibration unknown” | `measured` via dpi or scale bar | as photo, from `enhance.py` on |
| **Vector style** (QML, SLD, MapLibre/Mapbox style JSON, basemap.de style, CartoCSS) | exact values, classes, zoom levels | `adopted` | `adopted` (mind the unit: px vs mm) | read values, do not measure |
| **Official symbol catalogue** (ATKIS-SK DTK10/25/50/100, ALKIS-SK, PlanzV) | binding classes, symbols, sizes | `adopted` | `adopted` | read the catalogue; **the foreign catalogue wins** |
| **Data first** (OSM, CLC, ATKIS Basis-DLM, DEM) | classes, no design | – | – | class list → one symbol per class (`derived`) |
| **Mixed**: source for the look, data for the content | the usual case for map apps | per value | per value | distil the source first, then map data classes onto its roles |

## Rights before technique

Settle this before the first step and record it in `$extensions["de.sternprodukt"].source.rights`:

- **public domain** (author dead > 70 years, or officially free): the reference board may go into the artifact, with work, page, scale, source and licence in the caption.
- **protected or unclear** (modern town maps, publishers' maps, leaflets, logos): reference only. The artifact gets redrawn specimens and measured values. Photos, mosaics and crops stay in the work folder. Coats of arms, logos and word marks are not rebuilt, not even “in the style of”.
- **data**: the data licence (ODbL, dl-de/by-2-0, CC BY 4.0) belongs in the source line of every map built with the system, not in the palette.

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
2. **Merge** classes until the palette carries them (rule of thumb: at most 7 area classes per sheet; the rest becomes one visible catch-all class).
3. Design one symbol per class from the basic forms (line/point/area/special/label), with a role, never a literal.
4. Raster: **resampling by data type** — categorical `nearest`/`mode`, analytic DEM `bilinear`, hillshade `cubicspline`, photos `lanczos`, counts `sum`, means `average`.
5. Relief: hypsometry on the DEM (QML with discrete classes) or hillshade in multiply mode; slope classified as a tint. **Hachures are not hatching**: hachures carry relief, hatching is an area pattern.
6. Status `derived`, evidence = data source + rule (“CLC 2xx merged into arable land”).
