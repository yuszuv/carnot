# Visual language: what an image or a drawn map lends a map style

Read in stage 2 for an **image without a map** (comic page, magazine feature, poster, book
illustration) — instead of the legend analysis — and for a **drawn or schematic map** (picture map,
medieval world map, treasure map) — in addition to it. Such a source has no legend to copy; what it
lends is how it is drawn. The style takes that manner over, never the picture.

## The analysis grid

Go through it coarse to fine; write down per aspect what you see, where (a crop), and what it becomes.

| aspect | look at | becomes |
|---|---|---|
| **Line** | tool (pen, brush, ruler); stroke width that swells and tapers or stays even; line ends; how outlines close | stroke steps measured with `measure.py stroke` (the range, not one width); a rule “lines swell from x to y mm along the stroke”, “outlines left open” |
| **Hatching and screen** | hatching angle, spacing, crossed or single; stipple; halftone dots or flat colour | `hatch` layers (angle, spacing, width) on area symbols; a rule where hatching carries shade or relief |
| **Colour climate and print inks** | how many inks (count flat colours and their overprints), paper showing through, the temperature of the whole | `measured` palette tones; the ink count as a rule (“three inks plus paper, overprints as mixes”) |
| **Type** | set type or hand lettering; capitals only; slant, weight, spacing; type that follows a curve | typography roles; hand lettering → the nearest free font (OFL/Apache) as an `adopted` assumption: status `adopted`, evidence names the font and “nearest free font to the hand lettering, chosen by eye”, decision `by: assumption` until the user confirms |
| **Ornament** | borders, flourishes, repeated motifs, compass roses | special symbols (`form: special`, redrawn SVG, `tokens-format.md`) or a rule for where ornament goes |
| **Frame and cartouche** | sheet edge, title box, scale box, their weight against the map | a layout rule; the cartouche artwork itself goes to bildlook (below) |
| **Narrative devices** | jokes in the margin, figures in the map, captions that talk, a fold-in that changes the picture when folded | rules with their place and frequency (“one figure per district at most”, “margin captions in hand lettering”); figures to bildlook |

## Token or rule

- **A token** is a value you can reuse: a colour, a width, a size, a font, a hatch. It goes into
  `source` like any measured value (`measured` with the measurement as evidence).
- **A rule** is a way of using values: “lines swell”, “three inks”, “one figure per district”. It goes
  under `$extensions["de.sternprodukt"].visualLanguage.<name>` with `rule` (one sentence), `status`
  `derived`, `evidence` (the crops it was read from) and its ledger entry: `decision`, `by` and
  `reason`, written on the rule itself and in `findings.md`. (A tailoring decision cannot point at an
  `$extensions` path yet: `build_tokens.py --check` resolves only token and group paths.)

## Vignettes and figures

Figures, vignettes and cartouche art are pictures, not symbols. Do not trace or redraw them into the
style. Write an image brief for them and hand it to bildlook: the manner (line, hatching, inks), the
subject the new map needs, its size on the sheet, and the rights note.

## What does not happen

- **No reproduction.** The design system does not copy the image, its figures or its jokes; the
  reference board shows it only as the rights round allows.
- **No legend of the source** for an image without a map: it has none, and none is invented for it.
  The content comes from data and the brief; symbols are designed for that content in the source's
  manner. (A drawn map's own legend is analysed as usual in `analysis.md`.)
- The handover asks for “a map of X in the visual language of Y” — the manner and the content from
  data — and never for a redrawing of the source.
