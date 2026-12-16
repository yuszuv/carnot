# Tailoring — from the source to your design system

The distillation is faithful: it records what the source *has*. The design system is what the user
*wants*: a farm map does not need the leaflet's parking squares, a web map needs halos the print
never had, and measured values (5.1 mm, oklch(0.857 0.022 291)) want a tidy grid. Tailoring is the
step between, done **with the user**, as a questionnaire in rounds. Claude drafts, the user decides.

## Where it sits

    3 tokens (source)  →  4 tailoring  →  5 tokens (design system) + build  →  6 artifact  →  7 handover

Stage 3 writes the source into `tokens.json` under the group `source` (palette, sizes, type, symbols —
measured, derived, adopted; never touched again). Stage 4 asks and records the decisions. Stage 5
writes the design system (`palette`, `role`, `size`, `typography`, `symbol`) from the answers.

## Before the first round

Prepare, then ask — never ask about values the user cannot see.

- `reference-board.jpg` (`reference_board.py`): the prepared source with every measurement located.
- `colour-standards.md` (`match_colors.py`) and the publisher's corporate design manual if one exists: which colours are already defined.
- `steps.md` (`steps.py`): the source's values grouped into a few named steps per family, casings recognised, tones that are tint steps of one ink; lengths and formats in mm listed apart.
- `07-build/report.md` of the source: contrast, provenance, assumptions; with `restored`, `05b-restored/restore-report.md`.
- **The source lacks a family the rounds need** (no `source.size`, `source.typography` or `source.symbol`): go back to stage 2 and measure it if the images allow. If they do not, say so in the round; its answers become `add` decisions with assumed values.
- **Time budget:** name it before round 1 (for example 45 minutes for all rounds) and say when a round will take longer (catalogue, symbols). When it runs out, offer “rest as recommended”.
- **Resuming after a break:** start from `work/<project>/findings.md` and the last `report.md`. Say the state (rounds done, decisions, assumptions still open) and the open points, then continue with the next round. Decided rounds are not asked again unless the scope grew (*Round rules*).

## The rounds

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

**1 Brief.** Confirm in one bundled question what stage 0 settled: purpose, products with medium (print and screen are equal) and tool, audience, extent and scale, data that will fill it (OSM, ALKIS, own GeoPackage …), and **where it goes next** (Claude Code, Claude Design, Figma, QGIS directly, an existing project — `references/handover.md`). A target format or scale other than the source's sheet changes the sheet layout, not the reading sizes in mm. The brief decides most later answers; it goes to `tailoring.brief`, the products as a list `tailoring.brief.products`, one object each (every deliverable the user names is its own product with its own tool, a GIMP palette apart from the QGIS style library) with `name`, `medium` (`print` | `screen`), `tool`, `format`, `scale` and `extent` (`tokens-format.md`, *Brief and products*). Fill the last three only with what the user or the data said; with nobody to ask, leave them out and name them as an open question.

**2 Rights.** May the reference board go into the artifact? Public domain: yes. Protected source: recommended “yes, private artifact, note in the README”; alternatives “downscaled crops only”, “none”. The answer binds every output (artifact, ZIP, proof sheet).

**3 Catalogue match.** Compare the source's legend groups with the reference catalogue of the brief's theme (`references/catalogue.md`): what is missing, what is extra, what is grouped differently. One question per finding kind, `multiSelect` for the symbols to add per group. The catalogue's group names become `symbol.*.group`, and its order the `order` of every symbol, one number over the whole catalogue (`catalogue.md`, *Legend groups and their order*).

**4 Steps and names.** Per family, are the proposed steps right (merge two, split one), which system holds them, and are the names good? `steps.md` offers three systems per family, each with its largest and mean change and the steps it would merge: *rounded* (nice numbers), *module* (whole multiples of one unit, e.g. symbols 3× · 5× · 8× · 10× of 0.5 mm) and *ratio* (a modular scale, e.g. type at 4:3 from the body size). Recommended: the coherent system (module, for type the scale) when it changes no step by more than ~12 % and merges none, else the rounded values — and offer the coherent alternative when it merges two steps the user may not need apart (strokes as multiples of the 0.15 mm hairline: thin and regular become one). Tint step names follow lightness: a tint lighter than another gets the lighter step name (`steps.py` fits tints and other tones in different spaces and can name them out of order; rename, and say so in the decision). Casings become `casing` layers stated per side. Only if the user wants it: an outside grid (ISO pens, a pt scale shared with other maps).

**5 Palette.** Per tone, bundled for the tones that share an answer: **measured** (`source.palette.*`), **restored** (`restored.palette.*`) or **stronger** (`adapt`, reason “stronger than the original”). Which one is recommended, when restored is not offered, and how each is recorded: `references/restore.md`, *The tailoring question*; the alias format: `references/tokens-format.md`, *Restored palette*. When the brief argues for stronger (a nearly grey source for print and screen), keep restore.md's recommendation and say in the question that the brief argues for stronger. Then: adopt defined colours where `colour-standards.md` or the publisher's manual names them (the document as evidence)? Keep the ink count? Which tones become roles, which go? New roles the brief needs from existing tones first. For greyscale and office print: a tint that carries meaning stays at luma ≤ 0.88, touching area classes differ by ≥ 0.05 luma or have a hatch or pattern (name them in `touches`; `--check` tests both); a printed paper tone goes to `print`. And colour-blind safety if the medium or audience needs it.

**6 Symbols per legend group.** Group by group, in the catalogue's order: the group's style (geometric, pictogram, code in a shape, the source's own language, pattern — `references/catalogue.md`, *Style per legend group*), then keep / adapt (to what) / drop per symbol. Write the style to `legendGroups.<Group>.style` and point a decision at it (`to: "$extensions.legendGroups.<Group>.style"`). Map the brief's data classes onto symbols; every class without a source symbol gets an `add`. Each class becomes a `content` entry with its label and legend text (`tokens-format.md`, *Content classes*).

**7 Type.** Font families (free licence), cuts, sizes on their scale (pt for print); if the screen is a medium, the screen sizes as their own steps in whole px (not pt × 4/3); label rules the medium needs (halo for web, clearance for names over patterns in print). What kanevas can draw of it: a role `role.text.halo` (an existing tone, usually the paper) gives the text of the map a 0.4 mm buffer in that tone, and its `media` (`["print", "screen"]` by default) says which media draw it. The fine rule is a halo for the screen (`media: ["screen"]`), no halo in print, and `knockout: true` on the type roles of area, place and water names, which frees them from the lines and patterns below in print (`tokens-format.md`, *Text halo and knockout*). Offer the role only when a buffer is wanted; offer the knockout where names stand over patterns or lines in print. A source without measurable type: the family is a resemblance chosen by eye and the sizes come from a scale for the medium; both are assumptions, say so.

**8 Relief per sheet type.** Per sheet type the brief names (town plan, thematic page, physical or overview page): none · contours (index, intermediate, supplementary) · height bands · hachures on steep slopes; hillshade only if asked for. First check the tone allocation: which class uses which tone on which sheet type. A height band that shares a tone with forest, or contours as heavy as the area edges, need their own feature (contours dotted) or no relief on that sheet type. A flat area without terrain data: one question, “no relief (Recommended)”, without a picture (there is nothing to render; say so) — relief can still be tried in the map build on real data (kanevas). Write the answer per sheet type to `relief.<sheetType>` (`kind`, `note`) and point a decision at it (`to: "$extensions.relief.<sheetType>"`).

**9 Additions.** What the source lacks and the brief needs: scale bar, north arrow, grid/graticule, legend, attribution, data credit, inset maps (at most two per sheet, `references/catalogue.md`, *Inset maps*). The inset rule goes to `inset.rule`, with a decision `to: "$extensions.inset"`.

**10 Close.** Show the decision table (from `report.md`) and confirm the assumptions bundled per legend group: one question per group, “which of these should be reopened?” (`multiSelect`).

## Round rules

- **Picture before the question.** Every visual question (palette, symbols, type, relief) shows its picture first; the question text names the file, and the options carry the tiles' labels. Make it with `compare_variants.py "A measured=…" "B stronger=…" --box x,y,w,h --mark --out 07-build/variants/<round>.png` (*Making the variants* below). `--box` takes fractions (all four values 0..1) or pixels; a pixel box whose values are all 0 or 1 reads as fractions (`0,0,1,1` = the whole image). When the variants differ everywhere (a palette change), leave `--mark` off: the red would cover the tile.
- **“actually”, “maybe”, “eigentlich”, “evtl.”:** a preference with a reservation is not a decision. Offer the mixed variant it points to and ask again before writing.
- **A stage-3 reading proves wrong** (two tones' names swapped, building read as courtyard): `source` stays untouched. Name the contradiction in the decision's reason and in `findings.md`, and give the design tokens the right reading. If a measured value itself is wrong and it matters, go back to stage 2 and measure again.
- **Delegated** (“you decide”, “egal”): record it as `"by": "assumption"`, with the reason for your choice.
- **Assumptions are confirmed bundled per legend group**, never line by line.
- **Growing scope reopens the character.** A new product or a new scale (a town plan becomes an atlas) reopens the decisions on the source's character per product: ink count, monochrome, style per group.
- **Explain technical terms the first time** they appear in a question, in half a sentence in the user's language; `references/glossary.md` has them.
- **One AskUserQuestion call = at most 4 questions** (tool limit), 2–4 options each, the recommended option first with “(Recommended)”. `multiSelect` keeps or drops many elements in one question.
- **Only questions whose answer changes the result**; the brief already decides some. Each question stands on its own: name the element, show the measured value, say what the options lead to.
- **Ask, do not assume:** purpose, media, audience, extent/scale, data, rights, anything costly to reverse (a different ink count, a new font family). **Assume** what is cheap to reverse (rounding of one value) and record it as `assumption`.
- **Rounds without a limit.** Keep asking while answers raise new questions that change the result; stop when every source element has a decision and the brief is complete. The user can end it at any time (“rest as recommended”).
- **User not reachable:** write the same questions as a `QUESTION:` block with the recommendation, take the recommendation, record it as `assumption`. Exception: a product's `format`, `scale` and `extent` stay empty in `tailoring.brief.products` and are named as an open question; a working scale the run needs (say, to size the class merge) goes under `assumptions` and into the reply (`tokens-format.md`, *Brief and products*).

## Making the variants

`compare_variants.py` needs renderings of the same sheet at the same size.

- **Palette of a photo source.** Measured: the image `restore_colors.py --image` read (`04-prepared/measure.png`, with glare `04-prepared/deglare/measure.png`). Restored: `05b-restored/restored-view.png`; it is taller than its input by a caption band at the bottom, so crop it to the input's height first. Stronger or another tone choice: no skill script recolours a photo. Write a short run script that replaces each pixel's nearest measured tone with the option's tone (a tone mapping, no mask drawn by hand), label the tile “recoloured, not measured”, and keep the script in the run log.
- **Symbols, type, relief before stage 5.** No rendering of design tokens exists yet. Draw the options on one SVG template of invented geometry with the values filled in, render to PNG at the same size (rsvg-convert, cairosvg or the Inkscape CLI, else Pillow in a run script; quote family names such as `'Source Sans 3'`: `references/sources.md`, *Way in: text brief*, step 4), and show the legend group's crop of the reference board beside it. A Design artifact with one frame per option works as well; name the frames exactly as the options.

## Writing as you go

After every round, also when the user breaks off:

1. **`tokens.json`:** the round's decisions under `tailoring.decisions` (round 1: `tailoring.brief`). Design tokens are written in stage 5; write one now only where the answer fixes it completely (a kept tone as an alias).
2. **`build_tokens.py tokens.json --out 07-build`**, without `--check`. Expected until stage 5: “'to' … does not exist” for decisions whose design token comes in stage 5, and “no tailoring decision” for source elements of later rounds. Fix every other error now; `--check` belongs to stage 5.
3. **`work/<project>/findings.md`:** one block per round, in the order round → question → decision → evidence → script. The run log (pictures, run scripts) uses the same round numbers.
4. **Two or three lines to the user:** what is open, which round comes next.

```markdown
## Round 5 · Palette
- Question: violet, red, water: measured, restored or stronger? Picture: 07-build/variants/palette.png
- Decision: violet restored (user); red stronger, adapt (user); water measured (assumption: delegated, the restored water is barely different)
- Evidence: 05b-restored/restore-report.md (median 0.018, max 0.041, two strong references per ink)
- Script: restore_colors.py; run log: recolour.py (stronger tile)
```

## Example questions

| round | question | options (recommended first) |
|---|---|---|
| brief | What is the map for? | farm overview for print (Recommended) · web map with zoom levels · both |
| rights | The leaflet is protected. May the reference board go into the (private) artifact? | yes, private, note in README (Recommended) · downscaled crops only · none |
| catalogue | A town map usually shows bus stops, pedestrian zones and cycle paths; the source has none, your OSM data has all three. Which do we add? (multiSelect) | bus stop · pedestrian zone · cycle path · none |
| steps | Type sizes as a 4:3 scale from 28 pt: 6.5 · 9 · 12 · 21 · 28 pt (title 20 → 21)? | 4:3 scale (Recommended) · rounded 7 · 9 · 12 · 20 · 28 · even sizes 6 · 8 · 12 · 20 · 28 |
| steps | Strokes: rounded 0.15 · 0.3 · 0.35 · 0.6 · 1.0 · 1.8 mm, or multiples of the hairline 0.15 (1× 2× 4× 7× 12×; thin and regular merge, 1.0 → 1.05)? | rounded, six steps (Recommended) · multiples of 0.15, five steps · keep every measured width |
| palette | Picture `07-build/variants/palette.png`: the red measured #c25a52, restored #d8423a (residual 0.02), or stronger towards the flag red #e30613? | restored (Recommended) · measured · stronger |
| palette | The source prints one violet in three tints plus red. Keep that? | keep one ink + red as signal (Recommended) · add a green for vegetation · two inks |
| symbols | Which leaflet symbols stay? (multiSelect) | numbered sights · parking · church · railway ladder |
| relief | Picture `07-build/variants/relief.png`: relief on the thematic pages? Height band 1 would share its tone with forest. | none on thematic pages, bands on the physical page (Recommended) · contours dotted on every page · bands everywhere |
| additions | The source has no scale bar or north arrow. Add? | scale bar only (Recommended) · both · none |

## How it is recorded (tokens.json)

```jsonc
"$extensions": {"de.sternprodukt": {
  "tailoring": {
    "brief": {"purpose": "farm overview for print", "audience": "staff, visitors",
              "data": "ALKIS, own GeoPackage", "handover": "claude-code, figma", "by": "user",
              "products": [{"name": "Farm map", "medium": "print", "tool": "QGIS",
                            "format": "A3 landscape", "scale": "1:10000", "extent": "the whole farm"}]},
    "decisions": [
      {"from": "source.palette.violet",  "decision": "keep",  "to": "palette.violet",   "by": "user",       "reason": "the one ink carries the style"},
      {"from": "source.palette.violet-50","decision": "adapt", "to": "palette.violet-50","by": "user",       "reason": "set to the 50 % tint step of violet"},
      {"from": "source.palette.red",     "decision": "adapt", "to": "palette.red",      "by": "user",       "reason": "stronger than the original"},
      {"from": "source.symbol.street-minor","decision": "adapt","to": "symbol.street-minor","by": "user",   "reason": "widths as steps, edge as casing {size.clearance.hairline}"},
      {"from": "source.symbol.parking",  "decision": "drop",                            "by": "assumption", "reason": "no parking on the farm map"},
      {"decision": "add", "to": "symbol.bus-stop",                                      "by": "user",       "reason": "catalogue match: town map, OSM has stops; drawn in the source's own language"},
      {"decision": "add", "to": "symbol.contour",                                       "by": "user",       "reason": "relief: contours on the town plan only, none on thematic pages"},
      {"decision": "add", "to": "symbol.scale-bar",                                     "by": "user",       "reason": "the source has none"}
    ]
  }
}}
```

- `keep` — the design value is the source value (alias `{source.palette.violet}` or identical), or its restored tone (`{restored.palette.violet}`).
- `adapt` — the design value grows out of the source element (`from` a path under `source`) but differs (put on a step, recoloured, renamed, stronger); after the probe, a design token without a source path is adapted from its own path (*Decisions from the probe*, below). Its status is `derived` — or `adopted` when it takes over a defined standard (the publisher's manual, a library colour; `references/colour-standards.md`) — and its evidence names the source path and the rule (“step size.symbol.l, median of source.size.poi.diameter 5.1 mm …”).
- `drop` — the source element has no counterpart; no `to`.
- `add` — new in the design system, no `from`.
- **Decisions from the probe** (stage 6b, `references/probe.md`): the reason starts with `probe:`. A changed token is `adapt`; `from` is its `source` path when it grew from one, else its own path (`from` and `to` both `symbol.chapel`), which `--check` accepts. A new token (a role, a catch-all class's symbol) is `add`.
- `by` — `user` (answered in a round) or `assumption` (Claude decided or the user delegated; confirm later).
- A group's style, the relief per sheet type and the inset rule have a field in the root extension (`tokens-format.md`, *Rules under $extensions*): `legendGroups.<Group>.style` (round 6), `relief.<sheetType>` (round 8) and `inset` (round 9, inset maps). The decision points at it with `to: "$extensions.…"`, e.g. `{"decision": "add", "to": "$extensions.relief.thematic", "by": "user", "reason": "relief: none on thematic pages"}`; the reason and `findings.md` still say why.

`build_tokens.py --check` fails if a source element has no decision, a decision names a path that
does not exist, or a field is malformed. The report shows the decision table and lists every
assumption. Without a `source` group (data-first styles) there is no coverage check: the brief is
still recorded in `tailoring.brief` and the class merge is agreed with the user (rounds 1, 3 and 6),
but no decision per source element is required.

## Common mistakes

| mistake | instead |
|---|---|
| the reference board as the only picture for a visual question | the options as variants in the same crop, before the question |
| `--mark` on palette variants: the tile turns red | `--mark` only when the variants differ in a few places |
| a hand-drawn mask for a variant (a lake that covers the legend) | recolour by tone mapping; label it “recoloured, not measured” |
| no catalogue match because the source is not an official catalogue | round 3 always, against `catalogue.md` |
| assumptions confirmed one by one, or all at once at the end | bundled per legend group |
| decisions written only at the end of the rounds | `tokens.json` and `findings.md` after every round |
| stage-5 design tokens written early to silence “'to' … does not exist” | run `build_tokens.py` without `--check` until stage 5 |
| “actually B” taken as B | offer the mixed variant, then ask again |
| one ink kept for the atlas because it was decided for the town plan | a new product or scale reopens the character |
| relief decided once for every sheet | per sheet type, after checking which class holds which tone |
| tint names out of order (water named “60” but lighter than “50”) | name tint steps by lightness; say the rename in the decision |
| the paper adapted, the tints still fitted to the old paper | re-derive the tints against the new paper in stage 5; note it in the decision |
| a stage-3 reading proves wrong (building and courtyard swapped), and `source` gets edited | leave `source`; name the contradiction in the decision's reason and in `findings.md` |
| type sizes presented as measured when the source has none | say they come from a scale, record them as assumptions |
| “casing”, “luma”, “ΔE_OK” in a question without a word of explanation | explain on first use (`glossary.md`) |
