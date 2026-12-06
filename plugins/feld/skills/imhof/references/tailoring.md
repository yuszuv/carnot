# Tailoring — from the source to your design system

The distillation is faithful: it records what the source *has*. The design system is what the user
*wants*: a farm map does not need the leaflet's parking squares, a web map needs halos the print
never had, and measured values (5.1 mm, oklch(0.857 0.022 291)) want a tidy grid. Tailoring is the
step between, done **with the user**, as a questionnaire in rounds. Claude drafts, the user decides.

## Where it sits

    3 tokens (source)  →  4 tailoring  →  5 tokens (design system) + build  →  6 artifact  →  7 handover

Stage 3 writes the source into `tokens.json` under the group `source` (palette, sizes, type, symbols —
measured, derived, adopted; never touched again). Stage 4 asks. Stage 5 writes the design system
(`palette`, `role`, `size`, `typography`, `symbol`) from the answers and records every decision.

## What the user sees before the first round

Prepare, then ask — never ask about values the user cannot see.

- `reference-board.jpg` (`reference_board.py`): the prepared source with every measurement located.
- `colour-standards.md` (`match_colors.py`) and the publisher's corporate design manual if one exists: which colours are already defined.
- `steps.md` (`steps.py`): the source's values grouped into a few named steps per family, casings recognised, tones that are tint steps of one ink; lengths and formats in mm listed apart.
- `07-build/report.md` of the source: contrast, provenance, assumptions.
- **A Design artifact with variants is welcome** whenever the choice is visual: "as measured" vs
  "on the proposed steps" vs "one alternative" side by side, as the same map fragment. Make it from the
  Design type (`list_types` → `create_from_type`), keep each variant a separate frame, and name the
  variants exactly as the question's options. Link it in the question text.

## How to ask

- **Rounds without a limit.** Keep asking while answers raise new questions that change the result; stop when every source element has a decision and the brief is complete. The user can end it at any time ("rest as recommended").
- **One AskUserQuestion call = at most 4 questions** (tool limit), 2–4 options each, the recommended option first with "(Recommended)". Use `multiSelect` to keep or drop many elements in one question ("Which of these symbols stay?").
- **Only questions whose answer changes the result.** Do not ask about things the brief already decides.
- **Ask, do not assume:** purpose, media, audience, extent/scale, data, rights, anything costly to reverse (a different ink count, a new font family). **Assume** what is cheap to reverse (rounding of one value) — but record it with `"by": "assumption"`; the report lists all of them under "Decided by assumption".
- Each question stands on its own: name the element, show the measured value, say what the options lead to.
- **User not reachable:** write the same questions as a `QUESTION:` block with the recommendation, take the recommendation, record it as `assumption`.

## Order of the rounds

1. **Brief** — purpose (what the map is for), media (print / QGIS / web / all), audience, extent and scale, data that will fill it (OSM, ALKIS, own GeoPackage …), and **where it goes next** (Claude Code builds the map, Claude Design, Figma, QGIS directly, an existing project — `references/handover.md`). The brief decides most later answers; it goes to `tailoring.brief`.
2. **Rights** — may the reference board go into the artifact? Public domain: yes. Protected source: recommended "yes, private artifact, note in the README"; alternatives "downscaled crops only", "none".
3. **Steps, system and names** — per family, are the proposed steps right (merge two, split one), which system holds them, and are the names good? `steps.md` offers three systems per family, each with its largest and mean change and the steps it would merge: *rounded* (nice numbers), *module* (whole multiples of one unit, e.g. symbols 3× · 5× · 8× · 10× of 0.5 mm) and *ratio* (a modular scale, e.g. type at 4:3 from the body size). Recommended: the coherent system (module, for type the scale) when it changes no step by more than ~12 % and merges none, else the rounded values — and offer the coherent alternative when it merges two steps the user may not need apart (strokes as multiples of the 0.15 mm hairline: thin and regular become one). Casings become `casing` layers stated per side. Only if the user wants it: an outside grid (ISO pens for technical drawings, a pt scale shared with other maps).
4. **Palette** — adopt defined colours where `colour-standards.md` or the publisher's manual names them (with the document as evidence)? Keep the ink count? Which source tones become roles, which go? New roles the brief needs (green for the farm, a field colour …) from existing tones first. Greyscale or colour-blind safety if the medium needs it.
5. **Symbols** — by legend group: keep / adapt (to what) / drop. Map the brief's data classes onto symbols; every class without a source symbol gets an `add`.
6. **Type** — font families (free licence), cuts, sizes on their scale (pt for print); if the screen is a medium, the screen sizes as their own steps in whole px (not pt × 4/3); label rules the medium needs (halo for web).
7. **Additions** — what the source lacks and the brief needs: scale bar, north arrow, grid/graticule, legend, attribution, data credit.
8. **Close** — show the decision table (from `report.md`), ask once whether any assumption should be revisited.

## Example questions

| round | question | options (recommended first) |
|---|---|---|
| brief | What is the map for? | farm overview for print (Recommended) · web map with zoom levels · both |
| rights | The leaflet is protected. May the reference board go into the (private) artifact? | yes, private, note in README (Recommended) · downscaled crops only · none |
| steps | Strokes: rounded 0.15 · 0.3 · 0.35 · 0.6 · 1.0 · 1.8 mm, or multiples of the hairline 0.15 (1× 2× 4× 7× 12×; thin and regular merge, 1.0 → 1.05)? | rounded, six steps (Recommended) · multiples of 0.15, five steps · keep every measured width |
| steps | Type sizes as a 4:3 scale from 28 pt: 6.5 · 9 · 12 · 21 · 28 pt (title 20 → 21)? | 4:3 scale (Recommended) · rounded 7 · 9 · 12 · 20 · 28 · even sizes 6 · 8 · 12 · 20 · 28 |
| palette | The source prints one violet in three tints plus red. Keep that? | keep one ink + red as signal (Recommended) · add a green for vegetation · two inks |
| symbols | Which leaflet symbols stay? (multiSelect) | numbered sights · parking · church · railway ladder |
| additions | The source has no scale bar or north arrow. Add? | scale bar only (Recommended) · both · none |

## How it is recorded (tokens.json)

```jsonc
"$extensions": {"de.sternprodukt": {
  "tailoring": {
    "brief": {"purpose": "farm overview for print", "media": "print, qgis", "audience": "staff, visitors",
              "extent": "farm, 1:10 000", "data": "ALKIS, own GeoPackage", "handover": "claude-code, figma", "by": "user"},
    "decisions": [
      {"from": "source.palette.violet",  "decision": "keep",  "to": "palette.violet",   "by": "user",       "reason": "the one ink carries the style"},
      {"from": "source.palette.violet-50","decision": "adapt", "to": "palette.violet-50","by": "user",       "reason": "set to the 50 % tint step of violet"},
      {"from": "source.symbol.street-minor","decision": "adapt","to": "symbol.street-minor","by": "user",   "reason": "widths as steps, edge as casing {size.stroke.hairline}"},
      {"from": "source.symbol.parking",  "decision": "drop",                            "by": "assumption", "reason": "no parking on the farm map"},
      {"decision": "add", "to": "symbol.scale-bar",                                     "by": "user",       "reason": "the source has none"}
    ]
  }
}}
```

- `keep` — the design value is the source value (alias `{source.palette.violet}` or identical).
- `adapt` — the design value grows out of the source element but differs (put on a step, recoloured, renamed). Its status is `derived` — or `adopted` when it takes over a defined standard (the publisher's manual, a library colour; `references/colour-standards.md`) — and its evidence names the source path and the rule ("step size.symbol.l, median of source.size.poi.diameter 5.1 mm …").
- `drop` — the source element has no counterpart; no `to`.
- `add` — new in the design system, no `from`.
- `by` — `user` (answered in a round) or `assumption` (Claude decided; confirm later).

`build_tokens.py --check` fails if a source element has no decision, a decision names a path that
does not exist, or a field is malformed. The report shows the decision table and lists every
assumption. Without a `source` group (data-first styles) there is no coverage check: the brief is
still recorded in `tailoring.brief` and the class merge is agreed with the user (rounds 1 and 5), but
no decision per source element is required.
