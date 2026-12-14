# Findings: what earlier cartographic systems teach

These notes come from a review (4 Dec 2026) of ten earlier cartographic design systems and
projects, and from the first trial of this skill on a town-map leaflet (Neuruppin). The systems are
not named here; where it helps, a lesson says what kind of project it came from. Each line is either
**keep** (proved itself) or **avoid** (did harm). The rules in SKILL.md are condensed from this
page; this is where they come from. The conclusions and the lessons of the first trial are at the end.

## The gold (keep)

1. **Provenance on every value.** Status `measured | derived | assumed | adopted` plus evidence (source, place, measurement file). An earlier symbol catalogue used a three-level version (attested / derived / unattested), a colour system the four-level one; both are applied to tokens here. It replaces the prose claim “all colours sampled pixel-exact” with a checkable line.
2. **Measure on the measurement version.** White balance yes; contrast, saturation, sharpening no. The view version is for looking. (lesson from an earlier town-map project: colours were sampled on a contrast- and saturation-boosted copy and toned down by hand afterwards, so the measurement could not be reproduced)
3. **One source: `tokens.json` in DTCG.** Everything else (CSS, `.gpl`, QGIS library, MapLibre table, Typst, the artifact's own token list) is generated from it and checked for drift. Provenance, units and symbols live in `$extensions`. (the youngest earlier systems already worked this way; the older ones kept colours in CSS per theme, in QML literals or in prose)
4. **Roles before palettes.** Maps and components see only `role.*`; palette tones are named after the tone (`violet-50`, `ochre`), roles after the meaning (`role.map.building`) — never after a country or a project.
5. **Recognise tint series.** Several area colours on the mixing line paper → solid are **one** ink in steps. Model them as steps, not as n independent colours.
6. **Think in plates.** A map is made of printing plates with a job: base plate, theme plate (for example the single carmine plate of the thematic sheets in a 1952 atlas), signal colour (Neuruppin red). Find the plates first, then the colours per plate.
7. **Symbol catalogue, five basic forms, mm.** Line (stack bottom → top), point, area (fill + texture so greyscale still reads), special (SVG), label (type role per object class); groups in the order a map is built. Everything in mm. (lesson from an earlier symbol catalogue in the Diercke tradition, which also kept a column for intended deviations and check scripts that only report)
8. **Type shows the object class.** Water italic, landscapes spaced italic, states and regions spaced capitals, places upright, technical text in grotesque or mono; few size steps; floor 5.5–6 pt.
9. **Write the disclaimer.** A section “What this system does not claim”: approximation not facsimile, print inks not recorded, font substitutes, intended additions. (Done well by a system built from Andrees 1912 and by one built from a Banat map.)
10. **Invent nothing.** No years, editors, printing processes or scales from memory. Whatever is not on the source or in a cited reference is `assumed` or absent.
11. **Foreign works are reference, not assets.** Specimens are redrawn, never traced. The source itself appears only as the reference board: public-domain scans with a caption; protected sources only by an explicit tailoring decision, in a private artifact, with a note. (One earlier project kept photos of a protected work strictly out of its artifact; another shipped a protected 9.8 MB image inside one.)
12. **Where an official catalogue binds, it wins.** For ATKIS-, ALKIS- or PlanzV-bound maps the system only supplies frame, type and paper; it does not recolour. “Cell size before sheet size”; two grids, two purposes (ISO 5457 sheet fields vs map grid).
13. **Rethink at screen scale.** A 0.8 mm symbol is 3 px on screen. The system names print mm and a separate screen size, and shows the reading size.
14. **QGIS craft:** mm not px, `referencescale`, label priority as a ladder (10/8/7/6/5/4/2), a field contract at the top of every QML (document the field names per QML), an ELSE rule as a visible class, SVG as base64 inside QML (safe for QField), the “All Categories” trap (solved with PyQGIS `loadNamedStyle`), menu paths in the English UI. Generate the QGIS project with PyQGIS from the tokens and let a test fail on hand edits or drift. Choose the `gdal` resampling method (`-r`) by a small decision matrix.

Further habits worth copying from the strongest earlier systems: keep the **source measurements apart** from the design tokens (a separate collection or group that nothing consumes), let odd values **snap to the next step** of a scale, compare design candidates side by side on the real map before deciding, keep a plate index for the reference scans, and drive a theme legend from data (a new plate is a new dataset, not a new component). General sheet principles the earlier systems share: water has rank (sea, river, lake and stream differ in tone and weight, not only in name), a border is a band (a tinted strip along the line, not a hairline alone), land stays unprinted (the paper is the land; only bands and themes are tinted), water names are set in italics; and reference images are rated by type (public-domain scan, phone photo, rendering) before their colours are trusted.

## The traps (avoid)

- **One source, two truths** (two systems built from the same 1952 atlas read it differently: in one the land is paper and only bands are tinted, in the other territories get washes) → ship `colors.json`/`measurements.json` with the system, so a measurement log can settle it — as the run log beside the artifact, not inside it (see the last line of this list).
- **Inventing context** (a system dated its 1952 source to “~1895, lithography”) → metadata only from the source or a cited reference.
- **Huge font packs** (64 font files, 123 MB) → one family per role with the cuts needed, woff2, licence noted.
- **Contradictions inside one README** (“dashed” railway in one place, “sleepers” in another) → a value lives in exactly one place (`tokens.json`); prose quotes it.
- **Colours named after regions** (territory tints named after historical countries) → name by tone and role; the region goes in the description.
- **Assumed scale** (px/mm from an “assumed print width of 40 cm”) → measure the scale bar (`measure.py scale`) or mark the value `assumed`.
- **Measuring after beautifying** (see gold rule 2) → measurement version.
- **Colour literals outside the source** (an earlier project's area-colour QML had its own literals) → generate, test for drift.
- **Generated and hand-kept styles mixed** (well documented, still error-prone) → separate by folder and add a drift test for the generated ones.
- **A second source in front of the source** (this skill's first draft had a `destillat.json` before `tokens.json`) → there is one source, and it is `tokens.json`.
- **A source/design split that no check sees** (the source measurements lived in a Figma collection, not in `tokens.json`) → keep them in `tokens.json` as the `source` group, where the coverage check covers them.
- **Unrecorded contradictions between projects** (railway red in one system, sepia dashed in another) → record an intended deviation with its reason.
- **Source = design system** (every earlier system; the Neuruppin trial) → raw values become `source`, the design system is tailored from it with the user, decision by decision (`tailoring.md`).
- **Messy values** (every symbol with its own number; 26.67 px from a pt → px conversion) → name and group first: `steps.py` clusters the source's own values into a few named steps, symbols refer to them by alias, casings are stated per side; type stays in pt. An outside grid (ISO pens) only on request.
- **Trusting the scale bar** (Landpartie, Dec 2026: bar ≈ 1:506 000, content ≈ 1:436 000 in a TM at 12° E) → fit control points (`frame_fit.py`); the rotation tells the projection.
- **Cards nobody can read** (Landpartie: legend and info panel at 1:1 on screen; area tiles of real geometry) → classic catalogue rows (1:1 · ×4 · construction · legend label), furniture ×2–2.5 beside the 1:1.
- **Generators overwriting hand work** (Landpartie: a re-run of `build_specimens.py` would have replaced the catalogue cards) → a generated card carries a mark; cards without it are kept.
- **Code in the handover** (Neuruppin: the kickoff package held the run's generator scripts with sandbox paths, and the prompt read like “copy and run”) → the handover holds data and text; scripts stay in the run log, reading code goes separately and labelled.
- **The run log in the artifact** (Neuruppin: 47 of 88 files were measurements, scripts and duplicates) → the artifact carries tokens, docs, specimens, symbols and build outputs; the run log travels beside it.

## Small scales

A style taken from a large-scale sheet gets restless when the same symbols fill an overview or atlas
page. These rules carried in a one-ink system that grew from a town plan into atlas pages; they hold
for any style taken to smaller scales (the symbols themselves: `catalogue.md`, *The group “Small scales”*).

- **Pattern density follows the scale.** A glyph raster at full density covers everything at a small scale; halve it (or more) on overview pages.
- **Forest as a tone area with an edge.** A pale tone plus a hairline edge reads as one mass at every scale; glyphs on top only tell the forest type, in a half tone so they stay quiet.
- **A type pattern only where the data knows the type.** An area whose data has no leaf type gets tone and edge only; no glyph pretends a type.
- **Every area has a clear edge.** Areas without a ground tone (meadow on paper) still get a hairline edge.
- **Drop the lowest level.** The finest boundary level (municipal boundaries) goes on small-scale pages; drop a class only where leaving it out gains legibility.
- **Veil what lies outside.** Areas outside the topic area sit under a paper veil (about half strength), so the topic area stands out.
- **Lines of the same ink and width need a second feature.** Rivers, boundaries and railways in one ink at about the same width cannot be followed. A paper halo (about 0.3 mm) on the strong lines and a pale band under boundaries tell them apart; in general every line class needs a form feature that works without tone and colour.
- **Check the tone allocation per sheet type before adding relief.** In a one-ink system relief runs out of tones: a height band shares its tone with forest, contours drown among area edges of the same weight, an overlay greys the page. Decide relief per sheet type (none on thematic pages, height bands on physical or overview pages), and give contours their own feature (dotted) when areas carry hairline edges.

## Conclusions

1. **The systems converge on one idea, but only the youngest live by it.** The youngest earlier systems have a single token source; the older ones keep colours in CSS per theme, in QML literals or in prose. The value of a system grows with how much of it is generated.
2. **Reproducibility is the largest gap.** Only one system named a source per colour; nobody shipped the measurement itself. That is why two systems can read the same 1952 atlas differently and nobody can settle it, and why hand-toned values cannot be re-derived.
3. **Source and design system were rarely separated.** Most systems carry their source's values 1:1 into the design system, or silently depart from them. The exception is the model: it measured its two sources apart from its tokens and let only what is adopted enter the tokens. Both extremes are wrong: the first gives messy values (5.1 mm, 26.67 px), the second loses the evidence. The fix is two layers in one `tokens.json`, `source` (what the original has) and the design system (what the user wants), with a recorded decision per element (`tailoring.md`).
4. **The best QGIS practice is isolated.** One project generates its QGIS project with PyQGIS and fails a test on drift; another solved QField-safe SVG and the “All Categories” trap; a third has the field contracts. None of the others reuses these. The kickoff stage carries them into every new map (`assets/handover/map-style.md`, `assets/handover/claude-code-kickoff.md`).
5. **Rights are handled inconsistently.** One project was strict (photos never into an artifact), another shipped a protected image. One rule now: the reference board goes in only by an explicit tailoring decision, the artifact stays private, the README says so.
6. **Two provenance vocabularies.** One system says attested / derived / unattested, the token systems measured / derived / assumed / adopted. They map 1:1 (attested ≈ measured or adopted, unattested ≈ assumed); keep the token vocabulary in `tokens.json` and note the mapping where the older vocabulary is the source.
7. **Messy values are mostly a naming and grouping problem.** The first trial carried seven different stroke numbers that are really five steps plus a casing, and showed 26.67 px that were only a conversion of 20 pt. Raw measurements belong to `source`; the design system names a few steps taken from the source itself (`steps.py`), symbols refer to them by alias, casings are stated per side, type stays in pt. An outside grid (ISO pens, a pt scale) is an option the user can choose, not the default: it would change the source's character without evidence.

## From the first trial

- Run the trial from the raw photos in an empty folder, ideally by an agent that has not seen the development: the photos were development material here and are no longer an unbiased test.
- The trial's values were raw measurements carried straight into the design system; with the tailoring stage and `steps.py` they become a few named steps and decisions.
- The trial artifact lacked any view of the source; the reference board fixes that, inside the rights rule.
- Units were mixed: type sizes converted from pt into fractional px (26.67 px) to satisfy DTCG's `fontSize`. Now: mm and pt for print, em for tracking, % for tints, whole px only for screen decisions (`tokens-format.md`, *Units*); the build warns on fractional px.
- The first draft had a `destillat.json` in front of `tokens.json`; removed — one source.
