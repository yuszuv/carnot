# Stage 7 — handover

The design system is done when someone can build with it. Stage 7 packs it for where the work
goes next. The target is part of the tailoring brief (round 1: *where does this go next?*); more
than one target is fine. Every package is filled from `tokens.json` and the tailoring decisions —
nothing is retyped by hand — and every `<…>` slot is filled or removed (the long kickoff's `<date>` and `<topic>` too: today's
date and a short slug of the project, in `docs/plans/<date>-<topic>-plan.md` and `feat/<topic>`):

```bash
grep -nE '<[^>]*$|^[^<]*>|<[^>]+>' <handover files>
```

| target | what to hand over | template |
|---|---|---|
| **Claude Code with kanevas** (kanevas sits beside this skill, `<skill>/../kanevas/SKILL.md`, and the brief has a product it builds: print with QGIS, screen with MapLibre) | the short kickoff; kanevas scaffolds `data-sources.yaml` and `.claude/rules/map-style.md` per product, and the rule once more in the map folder when the tokens lie in its `design/` (an existing one stays) | `assets/handover/kanevas-kickoff.md` |
| **Claude Code otherwise** (no kanevas, or no product it builds; build the map: QGIS project, print layout, web style) | the long kickoff prompt for a fresh session + `data-sources.yaml` + `.claude/rules/map-style.md` | `assets/handover/claude-code-kickoff.md`, `data-sources.yaml`, `map-style.md` |
| **Claude Design** (leaflet, poster, cover, screens) | a brief for `/design` (Claude Code) or a Design artifact (app) | `assets/handover/claude-design-brief.md` |
| **Figma** | `tokens.json` + import rules (no `source`, count check, units) | `assets/handover/figma.md` |
| **QGIS directly** | `qgis-symbols.xml` + the Style Manager steps from `references/outputs.md`; for a whole project use the Claude Code target | — |
| **An existing project** | merge into *its* `tokens.json`, run its own checks; no second token file | — |

Hand over in this order: decisions and assumptions → what the checks found (the probe of stage 6b too) → the handover
text as a copyable block per target → the files (also under `project/tools/handover/`). Close with what is
measured, what assumed, and what to photograph or measure next.

## Short kickoff (with kanevas)

kanevas reads the contract from `tokens.json` itself (its stage 0, *Take over*): format 1.0, `tailoring.brief.products`,
`content`, the rights. The short kickoff only points there and carries what `tokens.json` does not hold. The text halo (`role.text.halo` and its `media`) and the print knockout (`knockout: true` on a type role) are in `tokens.json`, so the kickoff does not repeat them (the text of the map's furniture never has a halo). Fill
`assets/handover/kanevas-kickoff.md` into `project/tools/handover/kanevas-kickoff.md`, slot by slot. The filled file
stays within 25 lines: the template has 22, so up to four products fit at one line each, the first on the slot's own
line; more products share lines.

| slot | filled with |
|---|---|
| `<map name>` | `name` in the root extension, or the brief's purpose in a few words |
| `<tokens.json path>` | the finished `tokens.json` as the user will find it: the work folder's (`work/<project>/tokens.json`, its `symbols/` beside it), or `project/tools/tokens.json` in a handed-over zip; drop the `symbols/` half of the sentence when the tokens name no SVG |
| `<map folder>` | a folder for the map, beside the work folder (`<project>-map`): the map folder of kanevas (`design/`, `data/`, one folder per product) |
| `<product names>` | the `name` of every product kanevas builds (print with QGIS, screen with MapLibre), as in the brief; a product that is imhof's own output (a GIMP palette, the QGIS style library) is not listed, it is already in `project/tools/` |
| `<artifact link>` | the Design System artifact's URL; without one (no artifact tool, headless) the local `preview.html` with its path |
| `<one line per product: name, medium, tool, format, scale, extent>` | one indented line per listed product, the fields from `tailoring.brief.products`; an empty field is written `open`. Name the kind when the brief says it (`town plan with street index`, `atlas with overview and register`, `sheet`, `web map`), in the product's words: kanevas chooses its template (`sheet-inset`, `town-plan`, `atlas`, `web-map`) from them; the template is kanevas's choice, not a field of the tokens |
| `<content class keys>` | the keys of `content`, comma-separated, in legend order |
| `<data from tailoring.brief>` | `tailoring.brief.data` and each class's `data` hint, provider by name (OSM, ALKIS, CORINE Land Cover 2018); none named → `none yet: look the sources up with geodaten-quellen` |
| `<credit line from source.rights>` | the credit line from `source.rights`, verbatim (for data first, the data provider's line that stage 0 wrote there); with no credit line there (protected photos, a text brief, no `source.rights` at all), replace the whole sentence with `The style has no source credit line; the map's rights come from its data.` |
| `<audience from tailoring.brief>` | `tailoring.brief.audience`; none recorded → `open: ask before anything is shown or published` |
| `<data findings from probe/findings.md>` | the probe's findings about the data, not the style (an `else:` count, a layer below its floor, a class without data), each with its layer; none → remove the line |

## Long kickoff (no kanevas, or no product it builds)

Data sources for this target come from the brief; look them up (skill
`geodaten-quellen`) — licence and attribution per layer — instead of writing them from memory.

`data-sources.yaml` follows format 1.0 (`formatVersion: "1.0"`): per layer `id`, `file`, `layer`, `geometry`,
`fields`, `crs`, `licence`, `attribution`, `resampling`, `fetch`, `prepare` and `floor`, and either `content` (one
content class of `tokens.json`) or `classes` (`field`, `map` value → content class, `else`). The template has a comment
per field. Name the classes from `tokens.json`'s `content`, not symbol paths; `fields` is the field contract (only
these attributes reach the map). `fetch` writes the downloaded data into the layer's `file` and `layer`, `prepare`
changes that file in place; there is no `data/raw/`. Data the user already has is fetched by copying it into `file`
(`ogr2ogr`), and `prepare` clips it to the extent. Data without a known provider or licence (the user's own, test data)
says so in `licence` and `attribution` in words, and the rights stay an open question. kanevas's `datasources.py --check`
checks the file when kanevas is installed later.
