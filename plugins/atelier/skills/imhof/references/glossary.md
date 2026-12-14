# Glossary

Technical terms the skill uses, with the German map term in parentheses. In a tailoring question,
explain a term the first time it appears, in half a sentence and in the user's language.

| term | meaning |
|---|---|
| **area pattern** (Flächenmuster) | a fill that tells an area class by texture, not by tone alone: hatching, dots, a raster of small glyphs (trees, crosses). Keeps classes apart in greyscale. Hachures that show relief are not an area pattern |
| **casing** (Randlinie) | the edge line on both sides of a line symbol, a street's outline. Stated per side: a 0.1 mm casing adds 0.1 mm left and right. In `tokens.json` a layer of kind `casing` whose width is a `size.clearance.*` step (`widthMeaning: clearance-per-side`), never a `size.stroke.*` step |
| **clearance** (Freistellung) | the paper-coloured space kept free around a label or symbol so it reads over a busy ground. A width per side: drawn as a stroke around the glyph, the stroke is twice that width, half of it lies under the type |
| **halo** (Halo, Schriftumrandung) | a clearance drawn as a thin outline in the paper colour around type or a line; usual on screen maps, in print often replaced by a knockout of the ground |
| **tint step** (Tonwertstufe) | a lighter tone of one ink, printed as a raster of that ink on the paper: violet at 50 % is a tint step of violet, not a colour of its own. `steps.py` recognises tones that lie on the line paper → solid ink |
| **luma** (Grauwert) | the grey value a printer driver or a greyscale conversion gives a colour: `0.2126 R' + 0.7152 G' + 0.0722 B'` (Rec. 709) on the gamma-coded sRGB values 0…1. A tint that carries meaning stays at luma ≤ 0.88 (lighter ones vanish in office print); touching area classes differ by ≥ 0.05 |
| **ΔE_OK** (Farbabstand) | the distance between two colours in OKLab, a perceptually even colour space; 0 is the same colour. The skill's checks are stated in it, e.g. a restored reference above 0.05 is an outlier |
| **provenance status** (Herkunftsstatus) | where a value comes from, required on every palette tone, size and type role, with evidence: |
| — measured (gemessen) | measured on the source; the evidence names the measurement file |
| — derived (abgeleitet) | concluded from measured values by a rule (a step, a tint, a restored tone); the evidence names the rule |
| — assumed (angenommen) | set without measurement; the evidence gives the reason |
| — adopted (übernommen) | taken from a foreign style, catalogue or manual; the evidence names file or page |
| **location quotient** (Standortquotient) | a region's share of a class divided by the share in the whole area: above 1 the class is concentrated there. Picks focus areas for thematic symbols (a crop where its share is ≥ 1.3 times the average) |
| **surveyed / schematic** (lagetreu / schematisch) | `surveyed`: the geometry follows the ground, so scale and projection can be fitted. `schematic`: simplified or distorted (a network diagram, a picture map); one sentence says what is not true to the ground. In `$extensions["de.sternprodukt"].map.geometry` |
| **restored palette** (restaurierte Palette) | the presumed original colours of a faded print, estimated by `restore_colors.py` from references in the image; the group `restored` beside the measured `source.palette`, never replacing it (`references/restore.md`) |
| **content class** (Inhaltsklasse) | one kind of thing the map shows (farm track, meadow, chapel), with its symbol, legend label and legend text; `content` in `tokens.json`. The map build chooses data for each class |
| **legend group** (Legendengruppe) | a theme block of the legend and catalogue (water, transport, places …), in the order a map is built (`references/catalogue.md`); in `tokens.json` the `group` of a symbol, with its `order` |
| **inset map** (Nebenkarte) | a small map on the sheet beside the main map: location or overview, detail, second topic; at most two per sheet |
| **tailoring decision** (Zuschnittsentscheidung) | `keep`, `adapt`, `drop` or `add` between a source element and the design system, by `user` or `assumption` (`references/tailoring.md`) |
