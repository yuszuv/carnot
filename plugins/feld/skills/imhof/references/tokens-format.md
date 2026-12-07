# tokens.json — the single source (DTCG 2025.10)

A map style lives in one file: `tokens.json` in the Design Tokens Community Group format 2025.10.
Everything DTCG has no type for (provenance, print units, symbols, the source, assumptions) goes in
`$extensions["de.sternprodukt"]`, the namespace earlier projects already use. In an
existing project the project's own `tokens.json` is the source — extend it, do not open a second
one. `build_tokens.py` and `build_specimens.py` only read it.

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
        "color": "{role.text.signal}",         // optional
        "background": "{role.map.poi}"         // optional (number on a disc)
      }}
    }
  },

  "symbol": {                                  // catalogue: groups without $value, the symbol in $extensions
    "street-major": {
      "$description": "Street (major)",
      "$extensions": {"de.sternprodukt": {"symbol": {
        "form": "line",                        // line | area | point | special | label
        "group": "Transport",                  // legend group, in map-building order
        "layers": [                            // bottom → top; numbers as steps (see "Steps")
          {"kind": "casing", "width": "{size.stroke.hairline}", "color": "{role.map.street-casing}"},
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
| DTCG `typography.$value.fontSize`, `letterSpacing` | **px** (DTCG allows only px and rem) | this is the screen size in whole px; the print size lives in `printSize` (pt) |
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

`de.sternprodukt` is a reverse-domain key for the skill's own `$extensions`; the scripts read exactly
this key, so keep it as is. `tests/fixtures/tailored.json` is a complete example (source group,
design system with stroke steps and symbol aliases, tailoring decisions).

## Steps: few named sizes, referred to by alias

Sizes are grouped into a few named steps under `size`, taken from the source (`steps.py`), and
symbols and type roles refer to them instead of carrying raw numbers:

```jsonc
"size": {
  "stroke": {"hairline": {"$type": "number", "$value": 0.15, "$extensions": {"de.sternprodukt": {"unit": "mm", "status": "derived", "evidence": "median of street casings 0.15, lake outline 0.15"}}},
             "strong":   {"$type": "number", "$value": 1.0,  "$extensions": {"de.sternprodukt": {"unit": "mm", "status": "derived", "evidence": "…"}}}},
  "symbol": {"l":  {"$type": "number", "$value": 5.1, "$extensions": {"de.sternprodukt": {"unit": "mm", "status": "measured", "evidence": "…"}}}},
  "type":   {"xs": {"$type": "number", "$value": 7,   "$extensions": {"de.sternprodukt": {"unit": "pt", "status": "derived", "evidence": "…"}}}}
},
"symbol": {"street-minor": {"$extensions": {"de.sternprodukt": {"symbol": {"form": "line", "layers": [
  {"kind": "casing", "width": "{size.stroke.hairline}", "color": "{role.map.street-casing}"},
  {"kind": "line",   "width": "{size.stroke.strong}",   "color": "{role.map.street}"}
]}}}}
```

Any number in a layer (`width`, `size`, `outlineWidth`, `dash` entries, `interval`, `tick.length`,
`tick.width`, `spacing`, `offset`) may be such an alias; `printSize` of a type role may alias a pt step
(`"printSize": "{size.type.xs}"`). The build resolves them and fails on an alias that does not lead
to a number in the expected unit. Type stays in pt and tracking in em — never converted to px in the
source.

## Layer kinds

| kind | keys |
|---|---|
| `line` | `width` (mm), `color`, `dash` [mm, mm …], `cap` flat\|round\|square, `join` miter\|round\|bevel, `offset`, `opacity` |
| `casing` | `width` (mm **per side**), `color` — lies directly under a `line` layer; drawn as that line's width + 2 × `width`, takes over its cap, join and dash |
| `fill` | `color`, `outline`, `outlineWidth`, `opacity` |
| `hatch` | `color`, `angle` (° as QGIS reads it: 0 horizontal, 90 vertical, counter-clockwise), `spacing`, `width` |
| `marker` | `shape` circle\|square\|diamond\|triangle\|cross\|line, `size`, `color`, `outline`, `outlineWidth`; the content, if any: `label` (a digit, `i`, `P`), `labelColor` (default white), `labelSize` (mm, default 0.7 × `size`), `labelFont` — drawn on top in the specimens and the legend, a FontMarker layer in QGIS |
| `ticks` | `interval`, `tick` {`length`, `width`, `color`} — cross ties along a line (sleepers) |

## Rules

- **status** is required on palette tones, sizes and type roles: `measured` (on the source, name the measurement file) · `derived` (concluded from measured values, name the rule) · `assumed` (set, give the reason) · `adopted` (from a foreign style or catalogue, name file/page).
- **Colours in symbols and type roles are role aliases**, never palette names or hex — recolouring then never touches a symbol.
- Palette `hex` must agree with the OKLCH components; `build_tokens.py --check` fails otherwise.
- Special symbols (form `special`) live as SVG next to `tokens.json` (`symbols/<id>.svg`, colours as `param(fill)`/`param(outline)` for QGIS) and are linked from the README; the generator does not embed them yet.
- The Design System artifact needs its own list-format `project/tokens.json`. That file is a generated view (`build_specimens.py`); the DTCG source travels as `project/tools/tokens.json`.
