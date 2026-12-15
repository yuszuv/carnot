# Stage 6b — the probe on real data

The probe shows the style on real data while it can still change. SKILL.md, stage 6b, says which branch runs: the
kanevas probe (kanevas's `references/probe.md`) or the specimens and `A0_Showcase`. This file holds what both branches
share.

## The area

The place the brief names; else ask. With nobody to ask, the densest part of the data: most features and most content
classes in one box. Data smaller than that box is probed whole, when its extent fits the page at the product's scale.

## What the probe looks at

- **kanevas branch:** per print product the test sheet with its greyscale page and the greyscale report; per product
  the symbol check; for a web map the style and tiles (no viewer without `make vendor` and a browser). A print product's
  `export/<name>.png` is the `A0_Showcase` of stage 6. A brief whose only kanevas product is a web map has no such
  picture: draw the showcase as in the other branch.
- **Specimens branch** (no kanevas, no QGIS, or no product kanevas builds): the specimens and `A0_Showcase`, drawn by a
  run script (`references/outputs.md`, *A0_Showcase without QGIS*). Look at both at 1:1 for what a build would show:
  names that collide, classes that look alike, greys that merge, symbols too small for the scale. With kanevas but no
  QGIS, kanevas's `references/probe.md`, *Without QGIS*, adds what runs without it.

`probe/findings.md` has a section of findings, then *Proposals for the tailoring*, in the shape of kanevas's. In the
specimens branch it and the reply start with `no test print and no QGIS check in this run`, followed by why.

## Style or data

A finding that changes `tokens.json` is about the style and becomes a tailoring question: a symbol, tone, size or
role, and a content class the data needs but the style lacks, such as the visible catch-all for an area layer's
unmatched values (SKILL.md, *Ways by source type*, data first). A finding that changes only `data-sources.yaml` or the
data goes into the handover: which value maps to which existing class, which class a layer's `else` names, an `else:`
count, a floor, a class without data. A layer whose values all have a class still names an `else`: its most general
class.

## Back into the tailoring

Each style finding is a tailoring question (stage 4, same rules: its picture first, the probe's `stages/<n>.png` or
the showcase crop; user not reachable → `QUESTION:` block, the recommendation, `"by": "assumption"`). Record the answer
as `references/tailoring.md`, *Decisions from the probe*, says. Then run stages 5 and 6 again and look once more: in the
kanevas branch rebuild the probe (`make stage5` or `make style` in `probe/<product>`; it reads `../../tokens.json`), in
the specimens branch redraw the showcase, and note in `findings.md` what changed.

## No data for the area

The sandbox cannot reach it and the user has none at hand: give the user a fetch recipe (SKILL.md stage 7, shell
recipes). Until the data is there the probe is open, and the handover says so.
