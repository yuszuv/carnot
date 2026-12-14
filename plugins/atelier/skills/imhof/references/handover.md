# Stage 7 — handover

The design system is done when someone can build with it. Stage 7 packs it for where the work
goes next. The target is part of the tailoring brief (round 1: *where does this go next?*); more
than one target is fine. Every package is filled from `tokens.json` and the tailoring decisions —
nothing is retyped by hand — and every `<…>` slot is filled or removed (the kickoff's `<date>` and `<topic>` too: today's
date and a short slug of the project, in `docs/plans/<date>-<topic>-plan.md` and `feat/<topic>`):

```bash
grep -nE '<[^>]*$|^[^<]*>|<[^>]+>' <handover files>
```

| target | what to hand over | template |
|---|---|---|
| **Claude Code** (build the map: QGIS project, print layout, web style) | kickoff prompt for a fresh session + `data-sources.yaml` + `.claude/rules/map-style.md` | `assets/handover/claude-code-kickoff.md`, `data-sources.yaml`, `map-style.md` |
| **Claude Design** (leaflet, poster, cover, screens) | a brief for `/design` (Claude Code) or a Design artifact (app) | `assets/handover/claude-design-brief.md` |
| **Figma** | `tokens.json` + import rules (no `source`, count check, units) | `assets/handover/figma.md` |
| **QGIS directly** | `qgis-symbols.xml` + the Style Manager steps from `references/outputs.md`; for a whole project use the Claude Code target | — |
| **An existing project** | merge into *its* `tokens.json`, run its own checks; no second token file | — |

Hand over in this order: decisions and assumptions → what the checks found → the handover text as a
copyable block per target → the files (also under `project/tools/handover/`). Close with what is
measured, what assumed, and what to photograph or measure next.

Data sources for the Claude Code target come from the brief; look them up (skill
`geodaten-quellen`) — licence and attribution per layer — instead of writing them from memory.

`data-sources.yaml` follows format 1.0 (`formatVersion: "1.0"`): per layer `id`, `file`, `layer`, `geometry`,
`fields`, `crs`, `licence`, `attribution`, `resampling`, `fetch`, `prepare` and `floor`, and either `content` (one
content class of `tokens.json`) or `classes` (`field`, `map` value → content class, `else`). The template has a comment
per field. Name the classes from `tokens.json`'s `content`, not symbol paths; kanevas's `datasources.py --check`
checks the file.
