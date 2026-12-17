# tokens.json — the single source (DTCG 2025.10)

A map style lives in one file: `tokens.json` in the Design Tokens Community Group format 2025.10.
Everything DTCG has no type for (provenance, print units, symbols, the source, assumptions) goes in
`$extensions["de.sternprodukt"]`, the namespace earlier projects already use. In an
existing project the project's own `tokens.json` is the source — extend it, do not open a second
one. `build_tokens.py` and `build_specimens.py` only read it.

## Format version

`$extensions["de.sternprodukt"].formatVersion` names the format the file follows. Known: `"1.0"`.

- **Missing:** the file counts as a 0.x file. Every requirement that is new in 1.0 is then only a warning, marked
  "(required from format 1.0)", and `--check` still exits 0. Errors that 0.8 already knew stay errors.
- **`"1.0"`:** the 1.0 requirements are errors.
- **Anything else** (`"2.0"`, `"1"`, a number): an error, `formatVersion '<v>' is unknown` (for the number `1.0`:
  `write the string "1.0"`). The build treats the file as 0.x for the rest of the run.

`report.md` states the format under its heading: `**Format:** 1.0`, or `**Format:** 0.x` with a pointer to *Changes from 0.x*.
A 0.x file with migration warnings also gets that pointer on stdout, after the warnings.

## Shape

```jsonc
{
  "$description": "One sentence: what kind of map style.",
  "$extensions": {"de.sternprodukt": {
    "name": "Neuruppin Town Map Leaflet",     // display name
    "prefix": "nrp",                           // short prefix for files
    "qgisPrefix": "Neuruppin",                 // prefix of QGIS symbol names
    "source": {                                // only what is evidenced
      "title": "…", "publisher": "…", "year": "unknown",
      "rights": "public domain | protected — reference only",
      "capture": "…", "processing": "…"
    },
    "assumptions": ["Sheet size A4 landscape — not measured", "…"]
  }},

  "palette": {                                 // tones; named by tone, never by region or project
    "violet": {
      "$type": "color",
      "$value": {"colorSpace": "oklch", "components": [0.36, 0.048, 289], "hex": "#3c3955"},
      "$description": "Solid of the one ink.",
      "$extensions": {"de.sternprodukt": {
        "status": "measured",                  // measured | derived | assumed | adopted
        "evidence": "heading, railway, head of the tint series",
        "measurement": "colors-overall.json"
      }}
    }
  },

  "role": {                                    // meanings → palette (or another role)
    "text": {
      "primary": {"$type": "color", "$value": "{palette.violet}", "$description": "…",
                  "$extensions": {"de.sternprodukt": {"on": ["{palette.paper}"]}}},       // grounds for the contrast check
      "signal":  {"$type": "color", "$value": "{palette.signal-red}",
                  "$extensions": {"de.sternprodukt": {"on": ["{palette.paper}"], "contrast": "large"}}}  // 3:1, large type only
    },
    "map": {"building": {"$type": "color", "$value": "{palette.violet-50}", "$description": "…"}}
  },

  "size": {                                    // print sizes: DTCG dimension only knows px/rem, so number + unit
    "poi": {"diameter": {"$type": "number", "$value": 5.1,
            "$extensions": {"de.sternprodukt": {"unit": "mm", "status": "measured", "evidence": "…"}}}}
  },

  "typography": {
    "street-label": {
      "$type": "typography",
      "$value": {"fontFamily": ["Fira Sans Condensed", "sans-serif"], "fontWeight": 400,
                 "fontSize": {"value": 11, "unit": "px"}, "lineHeight": 1.25,      // the SCREEN size, whole px
                 "letterSpacing": {"value": 0, "unit": "px"}},
      "$description": "Street names in the plan.",
      "$extensions": {"de.sternprodukt": {
        "printSize": "6.5pt", "source": "condensed sans, following the street, no halo",
        "status": "derived", "sample": "Karl-Marx-Str.",
        "textTransform": "uppercase",          // optional
        "letterSpacingEm": 0.28,               // optional, print tracking
        "group": "Places",                     // optional, the label kind: the type card groups roles by it
        "color": "{role.text.signal}",         // optional
        "background": "{role.map.poi}",        // optional (number on a disc)
        "knockout": true                       // optional, default false: print frees the text from line and pattern ground (Text halo and knockout)
      }}
    }
  },

  "symbol": {                                  // catalogue: groups without $value, the symbol in $extensions
    "street-major": {
      "$description": "Street (major)",
      "$extensions": {"de.sternprodukt": {"symbol": {
        "form": "line",                        // line | area | point | special | label
        "group": "Transport",                  // legend group (required from 1.0)
        "order": 10,                           // a number over the whole catalogue (required from 1.0)
        // "touches": ["wood"],                // area only, optional: areas that border this one (see "Greyscale check")
        "layers": [                            // bottom → top; numbers as steps (see "Steps")
          {"kind": "casing", "width": "{size.clearance.hairline}", "color": "{role.map.street-casing}"},
          {"kind": "line",   "width": "{size.stroke.heavy}",    "color": "{role.map.street}"}
        ]
      }}}
    }
  }
}
```

## Units — which one where

Each quantity has the unit it is designed in. Never convert one medium into another mechanically;
a screen size is a decision of its own (`references/outputs.md`, MapLibre).

| quantity | unit | why |
|---|---|---|
| line widths, casings, symbol sizes, dashes, offsets, sheet margins (print) | **mm** | measured physically on the sheet; QGIS symbols in `MM`; valid at the reference scale |
| type size and leading (print) | **pt** | how type is set; QGIS labels and Typst use pt; never 26.67 px |
| tracking | **em** | scales with the type size |
| tints | **% of one ink** | how a screen tint is specified in print |
| colours | **OKLCH** (+ hex for tools) | perceptual steps and distances; hex is what QGIS, GIMP and CSS take |
| hatch and label angles | **°** | |
| map scale, reference scale | **1 : n** | every mm above holds at this scale |
| screen: MapLibre widths, text, UI | **px** (CSS px) per zoom | its own scale, set once (small symbols larger), not mm × 3.78 |
| DTCG `typography.$value.fontSize`, `letterSpacing` | **px** (DTCG allows only px and rem) | this is the screen size in whole px; the print size lives in `printSize` (pt), a different thing from the sizes section of the Design System view (`--size-family`, default `dimensions`) |
| measurements in images | **px** + `px_per_mm` | the conversion is part of the measurement log |

DTCG's `dimension` type knows only px and rem, so print sizes are `$type: "number"` with the unit in
`$extensions` (`"unit": "mm"` or `"pt"`). The build warns when a `fontSize` has fractional px — the
sign of a pt → px conversion instead of a screen decision. Specimens show mm and pt as CSS units;
on a screen they are only nominally 1:1 (96 dpi) — check reading size with a ruler or a print.

## Source and design system in one file

When the style is distilled from a source, `tokens.json` has two parts:

- **`source`** — what the original has, written in stage 3: `source.palette`, `source.size`,
  `source.typography`, `source.symbol`, same shapes as above, statuses `measured`/`derived`/`adopted`.
  Never edited after tailoring starts. No output is generated from it.
- **the design system** — `palette`, `role`, `size`, `typography`, `symbol`, written in stage 5 from
  the tailoring answers. A kept tone may alias the source (`"$value": "{source.palette.violet}"`).

The root extension holds `tailoring` (`brief` + `decisions`, see `references/tailoring.md`); every
element under `source` needs a decision, which `build_tokens.py --check` enforces. A data-first
style has no `source` group, so there is no coverage check; the brief is still recorded and the class
merge agreed (`tailoring`). A foreign style adopted 1:1 does have a `source` group (status
`adopted`, evidence file + layer) and is tailored as usual.

**A mix** (palette from source A, type from source B, content from data) still has one `source`
group; the status and evidence of every value say which source it came from, and the rights name
each source:

```jsonc
"$extensions": {"de.sternprodukt": {
  "source": {"title": "A: town plan leaflet (photos) · B: atlas page (vector PDF) · content: OSM",
             "rights": "A protected — reference only; B protected — reference only; OSM ODbL"}
}},
"source": {
  "palette": {"water": {"$type": "color", "$value": {"colorSpace": "oklch", "components": [0.801, 0.057, 242.8], "hex": "#9fc3e0"},
    "$extensions": {"de.sternprodukt": {"status": "measured", "evidence": "A: colors.py sample water=812,430,25 on measure.png"}}}},
  "typography": {"label": {"$type": "typography", "$value": {"fontFamily": ["Source Sans 3", "sans-serif"], "fontWeight": 400,
      "fontSize": {"value": 11, "unit": "px"}, "lineHeight": 1.2, "letterSpacing": {"value": 0, "unit": "px"}},
    "$extensions": {"de.sternprodukt": {"printSize": "7pt", "status": "adopted", "evidence": "B: atlas.pdf p1:char#12, 7.0 pt"}}}}
},
"symbol": {"forest": {"$description": "Forest: OSM landuse=forest + natural=wood merged (data); colour role from A",
  "$extensions": {"de.sternprodukt": {"symbol": {"form": "area", "layers": [{"kind": "fill", "color": "{role.map.forest}"}]}}}}}
// tailoring: keep/adapt for source.palette.water and source.typography.label; "add" for symbol.forest (no source symbol)
```

`de.sternprodukt` is a reverse-domain key for the skill's own `$extensions`; the scripts read exactly
this key, so keep it as is. `tests/fixtures/tailored.json` is a complete example (source group,
design system with stroke steps and symbol aliases, tailoring decisions).

## Restored palette

Print colours fade. `restore_colors.py` estimates the presumed original state from references in
the image and writes it as the group `restored` (`--into tokens.json`). Three values stay apart,
and none overwrites another:

| value | where | status |
|---|---|---|
| measured (today) | `source.palette.*` | `measured`, never touched |
| restored (presumed original state) | `restored.palette.*`, each tone with `from` pointing at its measured value | `derived`; evidence: method, references, residual ΔE_OK |
| stronger | `palette.*` in the design system | tailoring decision `adapt`, reason "stronger than the original" |

```jsonc
"restored": {"palette": {
  "violet": {
    "$type": "color",
    "$value": {"colorSpace": "oklch", "components": [0.417, 0.069, 287.4], "hex": "#4a4670"},   // same layout as source.palette.*
    "$extensions": {"de.sternprodukt": {
      "status": "derived",
      "from": "{source.palette.violet}",       // required: the measured tone it restores
      "clipped": false,                         // true if a coverage was above 100 % after dividing by its factor and was clamped
      "evidence": {
        "method": "ink fade model per process ink (naive CMYK, no ICC profile), least squares from in-image references",   // required
        "references": ["heading", "railway"],
        "residual_dE_ok": {"median": 0.012, "max": 0.031},
        "outliers": [], "recommend_restored": true
        // plus what the script records about the fit: factors, unconstrained, bounded, paper,
        // references_per_ink, spare_references, recommend_reason (why not restored, or null),
        // limits ({median, max, outlier}: the thresholds the script judged by, printed in the report)
      }
    }}
  }
}}
```

Rules for `restored`:

- Optional. A `tokens.json` without it stays valid; nothing in it is mandatory.
- `build_tokens.py --check` fails on a tone with a status outside the four values, a hex that
  disagrees with its OKLCH components, a missing `from` or one that names no `source.palette.*`, or a
  missing `evidence.method`. The report gets a `## Restored palette` table (source, measured, restored,
  ΔE_OK as the shift between the two).
- The status is `derived` when ink references were fitted and `assumed` when only the paper row exists
  (white point only: `evidence.residual_dE_ok` is null and `recommend_restored` false). The report shows
  the recommendation, the outlier references and clipped tones, with the thresholds from `evidence.limits`
  (`median`, `max`, `outlier`; without them 0.03, 0.06 and 0.05).
- `restored` is not a source element: no tailoring decision is required for it. And it is not a
  design system: no CSS, GPL, QGIS, MapLibre or Typst output is generated from it.
- The design system uses it by alias: `"palette": {"violet": {"$value": "{restored.palette.violet}", …}}`.
  The decision `keep` from `source.palette.violet` to such a tone is fine (restored is the original
  state of the same ink); a `keep` to any other value that differs from the source still gets the
  warning "call it adapt". A tone that is deliberately stronger than the original is `adapt`.

## Map geometry

Whether the original map is true to the ground decides what may be measured on it. The optional
`map` object in the root extension says so:

```jsonc
"$extensions": {"de.sternprodukt": {
  "map": {
    "geometry": "schematic",                    // surveyed | schematic
    "distortion": "Railway lines straightened to 45° and 90°; distances between stops not to scale.",
    "scale": "1:25000",                         // optional, surveyed maps: the fitted scale (frame_fit.py)
    "projection": "EPSG:25833"                  // optional, surveyed maps: the fitted projection
  }
}}
```

- `surveyed` — the geometry follows the ground (a surveyed or georeferenceable plan). Nothing else is needed.
- `schematic` — the geometry is simplified or distorted (a network diagram, a leaflet sketch).
  `distortion` is then required and must say in a sentence what is not true to the ground.
- `scale` and `projection` are allowed keys: the fit from control points (SKILL.md, *Scale and
  projection*), with its evidence. A schematic map has neither.
- The group is optional. `build_tokens.py --check` fails on a `map` with another `geometry` value or
  a `schematic` one without a non-empty `distortion`. A `map` without `geometry` (a file from before
  0.8 that recorded only `map.scale`) passes with a warning: add the geometry.

## Steps: few named sizes, referred to by alias

Sizes are grouped into a few named steps under `size`, taken from the source (`steps.py`), and
symbols and type roles refer to them instead of carrying raw numbers:

```jsonc
"size": {
  "stroke":    {"hairline": {"$type": "number", "$value": 0.15, "$extensions": {"de.sternprodukt": {"unit": "mm", "widthMeaning": "stroke", "status": "derived", "evidence": "lake outline 0.15"}}},
                "strong":   {"$type": "number", "$value": 1.0,  "$extensions": {"de.sternprodukt": {"unit": "mm", "widthMeaning": "stroke", "status": "derived", "evidence": "…"}}}},
  "clearance": {"hairline": {"$type": "number", "$value": 0.15, "$extensions": {"de.sternprodukt": {"unit": "mm", "widthMeaning": "clearance-per-side", "status": "derived", "evidence": "median of street casings, per side"}}}},
  "symbol": {"l":  {"$type": "number", "$value": 5.1, "$extensions": {"de.sternprodukt": {"unit": "mm", "status": "measured", "evidence": "…"}}}},
  "type":   {"xs": {"$type": "number", "$value": 7,   "$extensions": {"de.sternprodukt": {"unit": "pt", "status": "derived", "evidence": "…"}}}}
},
"symbol": {"street-minor": {"$extensions": {"de.sternprodukt": {"symbol": {"form": "line", "group": "Transport", "order": 11, "layers": [
  {"kind": "casing", "width": "{size.clearance.hairline}", "color": "{role.map.street-casing}"},
  {"kind": "line",   "width": "{size.stroke.strong}",   "color": "{role.map.street}"}
]}}}}
```

Any number in a layer (`width`, `size`, `outlineWidth`, `dash` entries, `interval`, `tick.length`,
`tick.width`, `spacing`, `offset`) may be such an alias; `printSize` of a type role may alias a pt step
(`"printSize": "{size.type.xs}"`). The build resolves them and fails on an alias that does not lead
to a number in the expected unit. Type stays in pt and tracking in em — never converted to px in the
source.

### What a width means

A width step says what it measures, in `$extensions["de.sternprodukt"].widthMeaning` on the step:

| `widthMeaning` | the number is | used by |
|---|---|---|
| `stroke` | the width of the drawn stroke | `line`, `hatch`, `ticks` (`tick.width`) and the outlines of `fill` and `marker` |
| `clearance-per-side` | the free band on each side of a line | `casing` |

The same number means different things in the two uses: a clearance of 0.15 mm per side is 0.30 mm in
total. Taken over as a total, a clearance arrived half as wide as the original, and nothing in the file
looked wrong.
So the build reads the step's meaning: a width given as an alias to a step without `widthMeaning` is a
migration warning in a 0.x file and an error in 1.0; a casing on a `stroke` step, or any other width on a
`clearance-per-side` step, is an error in both. A plain number needs no meaning; the layer kind gives it.
Keep the two families apart (`size.stroke.*`, `size.clearance.*`) even when a value is the same.

### Group and order

Every symbol has a `group` (the legend group, a non-empty string) and an `order` (a number). `order` runs
over the whole catalogue, not within a group: groups appear in the order of their smallest `order`, and the
symbols inside a group by their own `order`. Two symbols of one group with the same `order` give a warning.
Required from 1.0; a 0.x file gets a warning per symbol. Take the groups from `catalogue.md` (*Legend groups and their
order*) and number by the group's place there times 10 (Water 10, 11 …; Transport 50 …), so a symbol added later fits in.

## Layer kinds

| kind | keys |
|---|---|
| kind | required | optional |
|---|---|---|
| `line` | `width` (mm), `color` | `dash` [mm, mm …], `cap` flat\|round\|square, `join` miter\|round\|bevel, `offset`, `opacity` |
| `casing` | `width` (mm **per side**), `color` | — lies directly under a `line` layer; drawn as that line's width + 2 × `width`, takes over its cap, join and dash |
| `fill` | `color` | `outline`, `outlineWidth`, `opacity` |
| `hatch` | `color` | `angle` (° as QGIS reads it: 0 horizontal, 90 vertical, counter-clockwise), `spacing`, `width` |
| `marker` | `size`, `color` | `shape` circle\|square\|diamond\|triangle\|cross\|line, `outline`, `outlineWidth`; the content, if any: `label` (a digit, `i`, `P`), `labelColor` (default white), `labelSize` (mm, default 0.7 × `size`), `labelFont` — drawn on top in the specimens and the legend, a FontMarker layer in QGIS |
| `ticks` | `interval`, `tick` {`length`, `width`, `color`} | — cross ties along a line (sleepers) |
| `pattern` | `tile` (an SVG, path relative to `tokens.json`), `color` (role alias, the ink), `size` (mm, one mark), `spacing` (mm, centre to centre) | `ground` (role alias, the tone under the marks), `angle` (° as for `hatch`), `density` {`"1:n"`: spacing in mm} for other scales |

`--check` fails on a layer of another kind (`unknown layer kind glow`) and on a missing required key,
named by its path (`tick.length`), in every format version. An unknown key is a warning. `form` is one of
`line`, `area`, `point`, `special`, `label`; another value is an error. A `point` symbol is drawn from `marker` layers only: a layer
of another kind in it is an error (`point symbol <id>: layer kind line is not drawn in a point`), and the specimens leave it out.

### Pattern and special symbols

A `pattern` layer repeats a small SVG over an area: the marks of a heath, of an orchard, of a swamp. Give the tile
`param(fill)` and `param(outline)` for its colours (as QGIS reads them); both take the layer's `color`. `size` is the
mark and `spacing` the distance from centre to centre, so `spacing` below `size` is an error (*marks overlap*), and so
is any `density` entry below `size`. A `tile` that does not exist is an error in every format, naming the path. A
tone under the marks is `ground`, not a `fill` layer: it is no tint with meaning for the greyscale check, and the
pattern counts as a form feature that tells two touching areas apart.

A symbol of `form: "special"` is one drawing that is not a stack of layers (scale bar, north arrow, a sight): `svg`
(a path relative to `tokens.json`) and `size` (mm, the longer side as printed at the reference scale), optional `color`
and `outline` (role aliases for `param(fill)` and `param(outline)`). A scale bar's `size` is a round ground distance at
`map.scale` (1 km at 1:25 000 = 40 mm), not the SVG's viewBox. Without `map.scale` there is no ground distance: ask for
the scale (SKILL.md stage 0, *Geometry and size*). If nobody can answer, take the bar's length as printed on the source
when it shows one, else 40 mm, and write to `assumptions` "scale bar <n> mm: placeholder, no map scale known". Required from 1.0. A 0.x file without `svg` gets a warning and uses
`symbols/<id>.svg` beside `tokens.json` if that exists; an `svg` that is given and not there is an error in every format.

The specimens draw both from the files: a pattern in its group card and the legend, a special symbol in its group card
(1:1 and ×4, or less where ×4 would not fit the column; the row says so) and the legend. A special symbol keeps the aspect
of its drawing: `size` on the longer side, the other side from the SVG's viewBox (without one, its `width` and
`height`). A missing file leaves a dashed placeholder `missing: <path>` and an error line, no abort.

`qgis-symbols.xml` carries both. A pattern layer is a point-pattern fill (`spacing` as the distance in both directions,
`angle` as written) whose mark is the tile, embedded in the library after the same cleaning the specimens apply (only
drawing is kept: no script, style, image or reference that leaves the file), over a plain fill from `ground` when
there is one. A special symbol is one SVG marker, `size` on its longer side. A tile or drawing that cannot be read is
left out with a warning (`symbol.heath: pattern tile … not readable`), and the pattern keeps its ground. The `density`
spacings for other scales are not in the library: kanevas builds the project, the layer styles and the MapLibre style.

## Brief and products

`tailoring.brief.products` says what the style is for: one object per product. Required from 1.0 (a non-empty
list); a 0.x file gets a warning.

```jsonc
"tailoring": {"brief": {
  "purpose": "farm map", "by": "user",
  "products": [
    {"name": "Farm map",  "medium": "print",  "tool": "QGIS",     "format": "A3 landscape",    "scale": "1:10000",       "extent": "the whole farm"},
    {"name": "Web map",   "medium": "screen", "tool": "MapLibre", "format": "full-width page", "scale": "zoom 11 to 16", "extent": "the farm and a 2 km margin"}
  ]
}}
```

`name`, `medium` (`print` or `screen`) and `tool` are required in every format; a missing one or another
`medium` is an error. `format`, `scale` and `extent` are free text; a product without them gives a warning,
because kanevas asks for them when it builds the map. Fill them from the brief, or from the source's sheet
and `map.scale` where the user confirmed those; never invent a sheet format, scale or extent. A finished 1.0 run may
keep this warning only when the user could not be asked: leave the fields out, and name them as an open question in
the reply and in `findings.md`.

## Content classes

`content` in the root extension lists what the maps show, one entry per class. It is the bridge to
kanevas (0.10): that skill chooses data over these classes and draws each with its symbol. imhof
writes no data source into the file; `data` is a hint in words, nothing more.

```jsonc
"content": {
  "farm-track": {
    "label": "Farm track",                           // required, non-empty: the name in the legend
    "symbol": "{symbol.track}",                      // required: an alias to a symbol of the catalogue
    "legend": "Track of the farm, passable by tractor",   // required, non-empty: the legend text
    "data": "OSM highway=track, or the farm's own survey"   // optional: where such data tends to come from, in words
  }
}
```

Furniture of the sheet (scale bar, north arrow, legend frame) is no content class; a special symbol that stands for
something on the ground (a chapel, a viewpoint) is one.

`content` is optional. A `symbol` that points at no symbol group, or an empty `label` or `legend`, is an error in
every format. A catalogue with drawn symbols (line, area, point) and no `content` gives a warning, in a 0.x file
as in a 1.0 file.

## Print

The optional `print` object in the root extension sets how the style meets paper. `ground` and `greyscale`
are read by the greyscale check below; `paper` is reported in the contract section of `report.md`.

```jsonc
"print": {
  "paper": "unprinted",                 // unprinted (default): the paper is the ground · printed: the ground is an ink tone
  "ground": "{role.surface.ground}",    // a colour alias; default {role.surface.ground} if that role exists
  "greyscale": true                     // default true: the style must still read when printed in grey
}
```

An unknown `paper`, a `ground` that does not resolve or a `greyscale` that is not true or false is an error.
Without `print`, the defaults hold, and the `Print:` line of the contract section in `report.md` shows them
(`Print: paper unprinted, ground #…, greyscale on`).

## Greyscale check

A map is often printed in grey (an office printer, a photocopy), so `--check` asks whether the style still reads
without colour. It runs unless `print.greyscale` is `false` and writes its findings to the `## Greyscale` section
of `report.md`.

**Luma** is the grey value of a colour, Rec. 709 on the gamma-coded sRGB values 0…1: `0.2126 R' + 0.7152 G' + 0.0722 B'`.
It is not the relative luminance of the contrast check, which works on linear light.

**The colour of an area** is its `fill` colour mixed with the ground by the layer's `opacity`, on the gamma-coded
values (as QGIS blends). The ground is `print.ground`; without one, white. An area with several `fill` layers
counts with its top one.

| rule | limit | finding |
|---|---|---|
| A fill other than the ground itself (a tint with meaning) | luma ≤ 0.88 | requirement from 1.0 |
| Two areas named in `touches` | luma differs by ≥ 0.05, or one has a form feature | requirement from 1.0 |
| Two areas of one legend group, not named in `touches`, closer than 0.05 and without a form feature | — | warning "if they touch, …" |
| Two lines of one legend group alike in tone (< 0.05), dash, build and width | — | warning, a hint, never an error |

A fill that is the ground itself (a tinted ground on printed paper, a ground role used as an area) is no tint with
meaning and is not checked against 0.88.

`touches` is an optional list in the symbol object of an area. Name the areas that border this one on the map, by
symbol id (`"wood"`, `"symbol.wood"` and `"{symbol.wood}"` are the same):

```jsonc
"symbol": {"form": "area", "group": "Land use", "order": 3, "touches": ["wood"],
           "layers": [{"kind": "fill", "color": "{role.map.meadow}"}]}
```

The pair is declared once, in either symbol. An id that names no symbol, no area symbol, or a `touches` that is
not a list of strings is an error in every format.

**A form feature** tells an area apart without its tone: a `hatch` layer, a `pattern` layer, or an `outline` whose
luma differs by ≥ 0.05 from both fills of the pair. A symbol that has one is let off the 0.05 rule.

**Lines** are only hinted at, because a line class often differs in meaning and place rather than in look. Two lines of
one group are alike when their top colours differ by < 0.05 luma, they have the same `dash`, both or neither has a
casing, ticks or marker layer, and their widths (casings added per side) are within a factor of 1.5. Then a
dash, a casing or a different width tells them apart.

In a 0.x file the two requirements are warnings "(required from format 1.0)"; set `print.greyscale` to `false`
for a style that need not read in grey.

## Screen zoom rule

The optional `screen.zoom` in the root extension says how sizes grow with the zoom level on screen. imhof
checks it and builds `maplibre-sizes.json` from it; without the rule there is no such file.

```jsonc
"screen": {"zoom": {
  "reference": 14,      // 0–24: the zoom level at which the print sizes hold
  "pxPerMm": 3.78,      // > 0: px per mm at that level
  "perZoom": 1.41,      // > 0: the factor per zoom step
  "minPx": {"line": 1, "point": 6, "text": 10}   // optional, > 0: the least size in px by kind
}}
```

Once `screen.zoom` is there, `reference`, `pxPerMm` and `perZoom` are required: a missing one, a wrong type or a value
out of range is an error. `minPx` is optional; an unknown `minPx` key is a warning.

**What is built from it.** Every size step (`size.*`) and every type role with a `printSize` in pt gets one
MapLibre expression under its alias, `"{size.stroke.thin}"` or `"{typography.label}"`:
`["interpolate", ["exponential", perZoom], ["zoom"], z, px, …]`. The stops are whole zoom levels from
`reference − 6` to `reference + 6`, kept inside 0 to 24, and

```
px(z) = max(minPx[kind], mm × pxPerMm × perZoom ** (z − reference))      rounded to 0.01
```

A step in pt (a type size) is taken as mm × 25.4 / 72 first. `kind` is `line` for `size.stroke.*` and
`size.clearance.*`, `point` for `size.symbol.*` and `text` for a size in pt and for a type role; any other step has
no floor, and so has a kind without a `minPx` entry. A type role is sized by its `printSize`, the print size the rule
scales; its `fontSize` is already a screen size in px and is not used.

## Rules under $extensions

Decisions that are not a token live as small objects in the root extension
(`$extensions["de.sternprodukt"]`). A tailoring decision points at one with `to: "$extensions.<path>"`; the
path is read inside that root extension, so `$extensions.relief.thematic` means `relief` → `thematic` there.
`--check` fails if the target does not exist, like any other `to`.

| where | what | values |
|---|---|---|
| `legendGroups.<Group>.style` | the symbol style of one legend group (`catalogue.md`, *Style per legend group*); optional `note` | `geometric` · `pictogram` · `code-in-shape` · `source-language` · `pattern` |
| `relief.<sheetType>` | the relief on one sheet type: `{"kind": …, "note": …}` | `kind`: `hillshade` · `contours` · `hachures` · `tints` · `none` |
| `inset` | the inset rule (`catalogue.md`, *Inset maps*): `{"rule": "…"}`, the rule as text | free text |
| `visualLanguage.<name>` | rules of the source's visual language, as since 0.8 (`visual-language.md`) | `rule`, `status` as there |

```jsonc
"$extensions": {"de.sternprodukt": {
  "legendGroups": {"Transport": {"style": "geometric"}},
  "relief": {"thematic": {"kind": "none", "note": "a height band would share its tone with forest"}},
  "inset": {"rule": "location map on every town plan, hairline frame, own scale bar"},
  "tailoring": {"decisions": [
    {"decision": "add", "to": "$extensions.relief.thematic", "by": "user", "reason": "relief: none on thematic pages"}
  ]}
}}
```

An unknown `style` or relief `kind` is an error in every format. A `legendGroups` key without a symbol of
that group in its `group` gives a warning. The fields are optional in a 0.x file and in a 1.0 file; the
catalogue and the tailoring rounds say when to fill them.

## Text halo and knockout

Two optional answers about how text keeps clear of the map. Both are read by `tokens_io.py` (`halo_media`,
`knockout_roles`); `--check` reports a wrong shape in every format.

- **`role.text.halo`** is a colour role, usually the paper tone. With it, kanevas draws a 0.4 mm buffer in that tone around
  the text of the map. Its extension may name the media that draw it:

  ```jsonc
  "role": {"text": {"halo": {"$type": "color", "$value": "{palette.paper}",
    "$extensions": {"de.sternprodukt": {"media": ["screen"]}}}}}      // a halo on the web map only
  ```

  `media` is a non-empty list of `print` and `screen`, each at most once. Missing means both, which is what 0.10 drew.
  kanevas reads each output as one medium: QGIS (the layer styles) is `print`, MapLibre is `screen`. A halo in QGIS
  needs `print` in the list, a halo in MapLibre needs `screen`. A style without the role has no halo anywhere. The text of
  a QGIS layout's furniture (legend, scale bar, credit line, grid labels, street index, page numbers) never has a halo,
  whatever the role says: it sits on paper, not on the map.
- **`knockout: true`** in the extension of a type role asks for a print knockout: kanevas frees the text of that role from the
  lines and patterned fills below it (a mask of 0.4 mm around the letters, QGIS selective masking) instead of drawing a halo
  over everything. It is for names on areas, places and waters. Missing or `false` means no knockout. MapLibre has no
  knockout, and needs none, because the `screen` halo does the job there.

The usual choice: a halo for the screen (`"media": ["screen"]`), no halo in print, and `knockout: true` on the area, place
and water names.

## Rules

- **status** is required on palette tones, sizes and type roles: `measured` (on the source, name the measurement file) · `derived` (concluded from measured values, name the rule) · `assumed` (set, give the reason) · `adopted` (from a foreign style or catalogue, name file/page).
- **Colours in symbols and type roles are role aliases**, never palette names or hex — recolouring then never touches a symbol.
- Palette `hex` must agree with the OKLCH components; `build_tokens.py --check` fails otherwise.
- Special symbols (form `special`) and pattern tiles live as SVG next to `tokens.json` (`symbols/<id>.svg`, colours as `param(fill)`/`param(outline)`) and are named by `svg` and `tile`; the specimens and the legend draw them from there, and `qgis-symbols.xml` embeds them (*Pattern and special symbols*). kanevas builds the project, the layer styles and the MapLibre style from them.
- The Design System artifact needs its own list-format `project/tokens.json`. That file is a generated view (`build_specimens.py`); the DTCG source travels as `project/tools/tokens.json`.

## Changes from 0.x

| change | 0.x | 1.0 | migrate |
|---|---|---|---|
| formatVersion | field missing | `"formatVersion": "1.0"` in `$extensions["de.sternprodukt"]` | add the field last, once `--check` shows no migration warning |
| symbol `group` and `order` | `group` optional, `order` unknown | every symbol has a `group` (non-empty string) and an `order` (number over the whole catalogue) | give each symbol both; groups and their order from `catalogue.md`, *Legend groups and their order* (*Group and order*) |
| layer schema (every format) | an unknown layer kind stopped the build; `form` and the required keys were not checked | `form` one of five, a known layer `kind` with its required keys: an error naming the path (`tick.length`), in 0.x as in 1.0; an unknown key a warning | fix what the error names (*Layer kinds*) |
| `widthMeaning` | width steps carry no meaning | every step that a layer width aliases has `widthMeaning`: `stroke` or `clearance-per-side`; a casing needs the latter | tag each step; move casing widths to a `size.clearance.*` step (*What a width means*) |
| rules under `$extensions` (optional) | a group's style, the relief and the inset rule only in the reasons of decisions; `to` reaches tokens only | `legendGroups.<Group>.style`, `relief.<sheetType>`, `inset` in the root extension; `to: "$extensions.…"` points at them | move the answer from the reason into the field when you next touch the group (*Rules under $extensions*) |
| `brief.products` | no list of products | `tailoring.brief.products`, a non-empty list; each product has `name`, `medium`, `tool` (and should have `format`, `scale`, `extent`) | list what the style is for, as tailoring round 1 does (*Brief and products*) |
| `content` (optional, with a warning) | not known | a class id → `label`, `symbol`, `legend`, optional `data`; no `content` at all while the catalogue has line, area or point symbols is a warning in 0.x and 1.0 alike, without the "(required …)" mark | write one class per drawn symbol (*Content classes*) |
| `print` (optional) | not known | `paper`, `ground`, `greyscale`, with defaults | add it when the paper is printed or the style need not read in grey (*Print*) |
| greyscale check | not run | a tint with meaning at luma ≤ 0.88, areas named in `touches` ≥ 0.05 apart or with a form feature; lines only hinted at | darken the tint, add a hatch or pattern, name touching areas in `touches`, or set `print.greyscale` to `false` (*Greyscale check*) |
| layer `pattern` (optional) | not known | `tile`, `color`, `size`, `spacing`; `ground`, `angle`, `density` optional; the tile must exist, `spacing` ≥ `size` | add it where an area is told apart by marks (*Pattern and special symbols*) |
| `form: special` with `svg` and `size` | the drawing is any file the project keeps; the build does not read it | `svg` (path) and `size` (mm) on the symbol; a missing `svg` key is a warning in 0.x (it uses `symbols/<id>.svg` if that exists) and an error in 1.0; a given path that is not there is an error in both | write `svg` and `size` on each special symbol (*Pattern and special symbols*) |
| `role.text.halo.media`, type role `knockout` (optional) | the halo is drawn in print and on screen; no knockout | `media`: non-empty list of `print`/`screen` without repeats; `knockout`: `true` or `false` | add them when the halo is for one medium or a print name needs clearance (*Text halo and knockout*) |
| type role `group` (optional) | not known | `group` in a type role's extension, the label kind ("Places", "Water"); the type card groups by it | add it when there are more than a handful of type roles (*Shape*) |
| screen zoom rule `screen.zoom` (optional) | not known | `reference`, `pxPerMm`, `perZoom` required inside it, `minPx` optional | add it when a screen product needs sizes by zoom (*Screen zoom rule*) |
| specimen cards (the view, not the tokens) | cards by form: `Palette`, `LineSymbols`, `AreaSymbols`, `PointSymbols`, `TypeRoles`, `Legend`, `SourceReference` | chapter prefixes and one card per legend group: `B0_Palette`, `B1_Roles`, `C0_TypeRoles`, `D01_<group>` …, `E0_Legend`, `F0_SourceReference` | re-run `build_specimens.py`: it removes the old cards it wrote and keeps hand-written ones (`outputs.md`) |
| preview limit (the view) | a card could grow past what the artifact shows | every `preview.html` ≤ 256 KB; a big group card comes in parts `D01_<group>-2` … | nothing to do; read the `split into` lines (`outputs.md`, *Preview limit*) |
| sizes section key (the view, optional) | the view's sizes section was keyed `printsize` | `dimensions` by default (`build_specimens.py --size-family`), so it cannot be mistaken for `printSize`, the pt size of a type role | pass `--size-family` for another key; nothing in the DTCG source changes |
| README tables, rights footer, raw formats (the view) | README tables and the footer by hand; `.gpl`/`.typ` refused by the viewer | `--readme` fills `<!-- gen:NAME -->` blocks; `--single-page` adds the footer from `source.rights`; a `.txt` twin beside each raw format | put the `gen` markers into the README (`outputs.md`, *README skeleton*), write the twins |

A row marked neither "optional", "every format" nor "the view" is a 1.0 requirement: in a 0.x file a warning ending in
"(required from format 1.0)", in a 1.0 file an error. An optional row is no requirement; the file is valid without it,
and a warning it gives is named in the row. Rows marked "every format" or "the view" behave the same for 0.x and 1.0.

### Migrating a project

1. Run `build_tokens.py tokens.json --out build/ --check` on the 0.x file. Every warning ending in "(required from format 1.0)" names one thing to add, and so does `content missing`; `report.md` says `**Format:** 0.x`.
2. Fix them one by one; each row of the table above says where. What the file already decides is moved, not asked
   again (a casing on a stroke step → its own `size.clearance.*` step). What it does not decide is a tailoring question
   (`references/tailoring.md`): products (round 1), legend groups and order (round 3), the content classes' labels and
   legend texts (round 6), the paper (round 5). With the user not reachable: take the recommendation and list the
   value under `assumptions` (content labels from the symbols' `$description`); products only with what the file or
   the brief already says, the rest stays an open question (*Brief and products*).
   **Rights:** a file without `source.rights` gets the rights question of stage 0 (`sources.md`, *Rights before
   technique*). Never write a licence nobody gave you for a source the user brought; for open data the provider publishes the licence and credit line (`sources.md`, *Rights before technique*, *data*). Until it is answered, the README's `gen:source` block shows only
   what `source` holds (a file with a `source` group but no title, publisher, year or rights gets the line "source not described yet", one
   without any source "no source recorded (a style built from data)"), `--single-page` writes no footer (`no source.rights: no footer`), and the rights are the first
   open question in the reply.
3. Read `## Greyscale` in `report.md` and resolve each finding (row *greyscale check*).
4. When `--check` runs without a migration warning, set `formatVersion` to `"1.0"` and run `--check` once more. From then on the same gaps are errors.
5. Re-run `build_specimens.py` into the existing design-system folder, with `--readme` once the README has its `gen` markers.

A project with its own copy of `build_tokens.py` stays on that copy, or sets `formatVersion` only after the new script runs `--check` without a migration warning. An old script does not know the field and ignores it. From 0.10 the script imports three sibling modules shared with kanevas (`tokens_io.py`, `map_assets.py`, `colorspace.py`): a new copy takes all four files.

## Example: a format 1.0 file

Built on `tests/fixtures/format-1-0.json`, with orders numbered by catalogue place (Land use 30 …, Transport 50 …).
Beside the fixture's `symbols/` folder (`chapel.svg`, `dot.svg`) it passes `--check` without a warning, and `qgis-symbols.xml`
holds the heath (ground and marks) and the chapel. The source group holds one tone and one symbol, each with a decision.

```json
{
  "$description": "Farm map style: one violet ink, two greens for land use.",
  "$extensions": {"de.sternprodukt": {
    "formatVersion": "1.0",
    "name": "Kieselbach Farm Map", "prefix": "kb",
    "source": {"title": "Kieselbach farm plan (invented)", "rights": "own work, no restrictions"},
    "map": {"geometry": "surveyed", "scale": "1:10000"},
    "tailoring": {
      "brief": {"purpose": "farm map", "by": "user", "products": [
        {"name": "Farm map", "medium": "print", "tool": "QGIS", "format": "A3 landscape", "scale": "1:10000", "extent": "the whole farm, Kieselbach to Brunnhagen"},
        {"name": "Web map", "medium": "screen", "tool": "MapLibre", "format": "full-width page", "scale": "zoom 11 to 16", "extent": "the farm and a 2 km margin"}]},
      "decisions": [
        {"from": "source.palette.violet", "decision": "keep", "to": "palette.violet", "by": "user", "reason": "the one ink carries the style"},
        {"from": "source.symbol.street", "decision": "adapt", "to": "symbol.track", "by": "user", "reason": "farm tracks instead of streets; edge as casing per side"},
        {"decision": "add", "to": "symbol.meadow", "by": "user", "reason": "land use from the farm's data"},
        {"decision": "add", "to": "symbol.wood", "by": "user", "reason": "land use from the farm's data"},
        {"decision": "add", "to": "symbol.heath", "by": "user", "reason": "land use from the farm's data"},
        {"decision": "add", "to": "symbol.chapel", "by": "user", "reason": "sights on the farm"},
        {"decision": "add", "to": "$extensions.relief.thematic", "by": "user", "reason": "relief: none on thematic pages"}]},
    "legendGroups": {"Land use": {"style": "pattern"}, "Sights": {"style": "pictogram"}},
    "relief": {"thematic": {"kind": "none", "note": "a height band would share its tone with wood"}},
    "content": {
      "farm-track": {"label": "Farm track", "symbol": "{symbol.track}", "legend": "Track of the farm, passable by tractor", "data": "OSM highway=track, or the farm's own survey"},
      "meadow": {"label": "Meadow", "symbol": "{symbol.meadow}", "legend": "Meadow and pasture"},
      "wood": {"label": "Wood", "symbol": "{symbol.wood}", "legend": "Wood and copse"},
      "heath": {"label": "Heath", "symbol": "{symbol.heath}", "legend": "Open heath with scattered shrubs"},
      "chapel": {"label": "Chapel", "symbol": "{symbol.chapel}", "legend": "Chapel or wayside shrine"}},
    "print": {"paper": "unprinted", "ground": "{role.surface.ground}", "greyscale": true},
    "screen": {"zoom": {"reference": 14, "pxPerMm": 3.78, "perZoom": 1.41, "minPx": {"line": 1, "point": 6, "text": 10}}}
  }},
  "source": {
    "palette": {"violet": {"$type": "color", "$value": {"colorSpace": "oklch", "components": [0.36, 0.048, 289], "hex": "#3c3955"},
      "$extensions": {"de.sternprodukt": {"status": "measured", "evidence": "heading"}}}},
    "symbol": {"street": {"$description": "Street", "$extensions": {"de.sternprodukt": {"symbol": {"form": "line", "group": "Transport",
      "layers": [{"kind": "line", "width": 1.0, "color": "{source.palette.violet}"}]}}}}}
  },
  "palette": {
    "paper":  {"$type": "color", "$value": {"colorSpace": "oklch", "components": [0.97, 0.004, 91.4], "hex": "#f6f5f2"},
               "$extensions": {"de.sternprodukt": {"status": "assumed", "evidence": "offset white"}}},
    "violet": {"$type": "color", "$value": "{source.palette.violet}", "$extensions": {"de.sternprodukt": {"status": "measured", "evidence": "kept from source"}}},
    "meadow": {"$type": "color", "$value": {"colorSpace": "oklch", "components": [0.854, 0.063, 120.562], "hex": "#c9d6a8"},
               "$extensions": {"de.sternprodukt": {"status": "assumed", "evidence": "light green for open land"}}},
    "wood":   {"$type": "color", "$value": {"colorSpace": "oklch", "components": [0.773, 0.077, 127.892], "hex": "#a7bf8a"},
               "$extensions": {"de.sternprodukt": {"status": "assumed", "evidence": "darker green for forest"}}}
  },
  "role": {
    "text": {"primary": {"$type": "color", "$value": "{palette.violet}", "$extensions": {"de.sternprodukt": {"on": ["{palette.paper}"]}}}},
    "map": {"track": {"$type": "color", "$value": "{palette.violet}"},
            "meadow": {"$type": "color", "$value": "{palette.meadow}"},
            "wood": {"$type": "color", "$value": "{palette.wood}"}},
    "surface": {"ground": {"$type": "color", "$value": "{palette.paper}"}}
  },
  "size": {
    "stroke":    {"regular":  {"$type": "number", "$value": 0.5,  "$extensions": {"de.sternprodukt": {"unit": "mm", "widthMeaning": "stroke", "status": "derived", "evidence": "step"}}}},
    "clearance": {"hairline": {"$type": "number", "$value": 0.15, "$extensions": {"de.sternprodukt": {"unit": "mm", "widthMeaning": "clearance-per-side", "status": "derived", "evidence": "step from source casings"}}}},
    "dash":      {"long":  {"$type": "number", "$value": 2, "$extensions": {"de.sternprodukt": {"unit": "mm", "status": "assumed", "evidence": "track dash"}}},
                  "short": {"$type": "number", "$value": 1, "$extensions": {"de.sternprodukt": {"unit": "mm", "status": "assumed", "evidence": "track gap"}}}}
  },
  "symbol": {
    "track": {"$description": "Farm track", "$extensions": {"de.sternprodukt": {"symbol": {"form": "line", "group": "Transport", "order": 50, "layers": [
      {"kind": "casing", "width": "{size.clearance.hairline}", "color": "{role.map.track}"},
      {"kind": "line", "width": "{size.stroke.regular}", "color": "{role.text.primary}", "dash": ["{size.dash.long}", "{size.dash.short}"]}]}}}},
    "meadow": {"$description": "Meadow", "$extensions": {"de.sternprodukt": {"symbol": {"form": "area", "group": "Land use", "order": 30, "touches": ["wood"],
      "layers": [{"kind": "fill", "color": "{role.map.meadow}"}]}}}},
    "wood": {"$description": "Wood", "$extensions": {"de.sternprodukt": {"symbol": {"form": "area", "group": "Land use", "order": 31,
      "layers": [{"kind": "fill", "color": "{role.map.wood}"}]}}}},
    "heath": {"$description": "Heath", "$extensions": {"de.sternprodukt": {"symbol": {"form": "area", "group": "Land use", "order": 32, "layers": [
      {"kind": "pattern", "tile": "symbols/dot.svg", "color": "{role.map.track}", "ground": "{role.map.meadow}", "size": 1.2, "spacing": 2.5}]}}}},
    "chapel": {"$description": "Chapel", "$extensions": {"de.sternprodukt": {"symbol": {"form": "special", "group": "Sights", "order": 90, "layers": [],
      "svg": "symbols/chapel.svg", "size": 4, "color": "{role.map.wood}", "outline": "{role.text.primary}"}}}}
  }
}
```
