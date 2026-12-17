# Build rules

What earlier map projects learned while building, one rule per line with its reason. The scripts and templates keep
most of them already; the list is for the code a project changes (`build_project.py`, a template's constants, a
script of its own) and for what no script checks.

## The style

- **`tokens.json` is the one source; `design/build/` is generated and never edited.** A hand edit is lost at the next build, and the drift goes unseen until then.
- **Change a colour, size or font only in `tokens.json` (through imhof), then rebuild.** The checks see only the tokens; a value changed elsewhere has no provenance.
- **Colours only through roles and token variables.** No hex, `rgb()` or colour name in `.qml`, `.qpt`, `.qgs`, `.typ` or `style.json`, except the static value equal to the token beside its `var('tok_…')`: a literal does not follow the next token change.
- **Layer styles are generated from the tokens, never clicked together.** A clicked style cannot be rebuilt and drifts from the legend.
- **Print sizes in mm, type in pt; screen pixels are their own decisions in the tokens** (`screen`, the zoom rule, `maplibre-sizes.json`), never mm × 3.78: a converted print width is too heavy or too thin on screen.
- **The scale is written once: `project.scale` in `data-sources.yaml`.** The layer styles' reference scale and the layout read it; `map.scale` in the tokens is the scale of the source map, not of this one, and a number copied twice drifts.
- **Every data class has exactly one symbol; a value without a class falls into the visible else class and is counted in the build log.** A value dropped in silence is a hole nobody sees.
- **Furniture is made by the build from the tokens, never drawn by hand:** the scale bar and the inset frame are QGIS layout items in the colour of a token role (`FURNITURE_ROLE` in `build_project.py`), the scale bar's numbers in the tokens' type. A drawing outside the build is not rebuilt and not checked.
- **Hand-drawn SVGs live in `symbols/` beside `tokens.json` and are named by it.** A file the tokens do not name is lost at the next build.
- **The source map is reference, not asset: never trace, embed or publish it.** Its rights are not the map's.
- **The tailoring decisions are the agreed scope.** A dropped symbol stays dropped; a decision marked `assumption` is asked about before the map relies on it.

## Media, print and greyscale

- **Print and screen are equal; a product's print and screen views come from one geometry.** Two geometries drift apart.
- **Greyscale must work: colour is never the only difference.** Office printers and copiers print grey.
- **Touching areas differ by at least 0.05 in luma, or one has a form feature (hatch, pattern, edge).** Below that they merge in grey.
- **A tint with meaning is no lighter than about 0.88 luma.** A laser printer's screen drops lighter tints.
- **Every print product is tested once in grey** (the greyscale page of the test sheet, its last page; the greyscale report). The token check sees only declared pairs; the data shows which areas really touch.
- **Type survives “shrink to printable area” (about 92 %): no print type under 6.5 pt.** 6.5 pt at 92 % is about 6 pt, the least that still reads.
- **The graphic scale bar is the authority; a scale number only as “1:10 000 at 100 % print”.** A shrunk print keeps the bar right and the number wrong.
- **Paper stays unprinted in print** (the screen ground is a tint, print paper white; `print.paper`). A printed ground is the user's decision, not a default.
- **Test sheets have exactly the page size and a 50 mm control bar, measured in the PDF.** The layout says what QGIS meant; the PDF is what the printer gets.
- **Street names sit inside the band; print without halo, screen with a paper halo; area, place and water names with a knockout of about 0.4 mm per side.** A halo in print eats the lines beneath it. kanevas draws the halo per medium: `role.text.halo` gives the labels a 0.4 mm buffer in its colour in QGIS (print) only when its `media` include `print`, and in MapLibre (screen) only when they include `screen`; without `media` both, without the role neither. A type role with `knockout: true` knocks its labels out in QGIS: a 0.4 mm label mask (selective masking) on every line and on every fill that is no solid fill (hatch, pattern, boundary line); a solid fill is never cut, as the hole would be a white halo, and a label never cuts its own layer: a street name keeps its road band, a water name its river. The text of the map's furniture (legend, scale bar, credit line) never has a halo. Placing street names inside the band is not built: by hand in `meine-<name>.qgz`.
- **At most two insets per sheet.** More compete with the map.
- **An inset shows its area at the map's scale where it fits, else at the next round scale, with symbols at nominal size** (reference scale −1). Symbols scaled with the inset look wrong.
- **Atlas pages use few colours.** A series reads as one work only when its pages agree.
- **Small scales** (overview and atlas pages from a large-scale style): pattern density follows the scale, every area has a clear edge, lines of the same ink and width need a second feature. imhof's `references/findings.md`, *Small scales*, has the reasons.

## Data

- **Check the floors right after the step that can break them** (`--after fetch`, then `--after prepare`). Otherwise the hole shows only on the printed sheet.
- **Count only features with a geometry that is not empty.** A failed union or an empty clip passes a plain count.
- **Floors live beside the source description (`data-sources.yaml`), not in code.** The data contract is one file.
- **`fetch` writes the layer file, `prepare` changes it in place.** A second file per step is a second truth.
- **First a sample with few features, then the full fetch.** A wrong filter costs seconds instead of an hour.
- **Filter on prepared fields, not on layer names or source paths.** A name or path changes; the field is the contract.
- **Licences with limits on use (private use only, non-commercial) are named in the export log and never appear in tutorial, proof or showcase images of a public project.** An image is a copy of the data.
- **Join lines per name before tiling** (`build_tiles.py` does). MapLibre labels each feature and joins nothing, so a street cut into ten pieces is named ten times.
- **Thin the data in `prepare` when a tile gets large.** GDAL's PMTiles driver drops features of a tile over its limits without failing.

## QGIS

- **A throwaway profile; never touch the user's QGIS profile** (`QGIS_CUSTOM_CONFIG_PATH` before `qgis.core`, set by `qgis_run.start()`). Standalone PyQGIS writes into the default profile, and QGIS 4 ignores the profile argument of `QgsApplication`.
- **Offscreen, and `exitQgis` at the end.** A process that read a GeoPackage crashes at exit without it.
- **Render synchronously.** The parallel job deadlocks when a label filter evaluates `overlay_intersects()`; a prepared field avoids the overlay altogether.
- **Render with the project's scope** (`qgis_run.render_map` or a layout). Without it `var('tok_…')` does not resolve and colours fall back to their static value.
- **Pin the datum shift in the project** (the most accurate transformation without a grid). Otherwise QGIS asks, two machines draw differently, and the proof diffs show noise.
- **Stable IDs: every UUID QGIS writes becomes a uuid5 in order of appearance.** Random UUIDs make every build a diff.
- **A field contract at the top of every QML, the else rule last and visible.** A style in a foreign project says what it reads, and unknown values show.
- **Load a style with Symbology, Labeling and Rendering only.** “All categories” also overwrites the layer's own properties.
- **SVG inside the symbol as `base64:`.** It survives moving the project and QField.
- **An SVG's colour options count only when the SVG uses `param()`.** Fixed fills ignore them.
- **Qt's SVG reader: one font family (the first installed of the list), font size cut to whole units (draw ×100 and scale back), and a filled path without `stroke-width` gets a thick pen in a vector PDF (set `stroke-width="0"`).** Each draws something else without an error.
- **`rsvg-convert` reads `font-family` as CSS: quote a family name that starts with a digit.** Unquoted it falls back to a serif.
- **QGIS replaces a missing font without a message.** Check with `qgis_run.py env --tokens`; export text as outlines so the printer needs no font.
- **Never exclude the page from export.** QGIS then reports success for an empty PDF.
- **No export with a missing or empty layer; name the ones that may be empty (`MAY_BE_EMPTY`).** A quiet gap on paper is found by the reader.
- **QGIS does not draw a clip-source item: draw the visible frame as a second item above it.** Otherwise the inset has no frame.
- **A scale bar item is larger than its ink: place it by the ink.** The page is planned around what is drawn.
- **The legend comes from what the map draws, read from the renderer.** A table kept beside it drifts from the sheet.
- **A class drawn only as labels gets a type specimen (`Aa` in its label style) as its legend symbol, never a data value.** A name from the map in the legend reads as a place, not as a kind of thing.
- **Unprinted paper is transparent in an image export: lay the image on the paper colour.** Otherwise previews show a checkerboard or black.
- **A layer missing from the drawing order stops the build.** Leaving it out quietly hides data.
- **A marker's frame is not its ink: compare a size with the measured ink as well** (`check_symbols.py`). A small dot in a large frame passes a frame check.
- **Enums fully qualified** (`Qgis.RenderUnit.Millimeters`). The short forms are transitional aliases.
- **Menu paths in the English UI.** They are the same on every machine.

## The frame

- **Fit the frame from control points and refuse it above a threshold** (4 mm residual, 0.2° rotation by default). A drawing that does not match the CRS shows as residual, not as a quietly bent map.
- **The fit measures, the token's scale frames.** The measured scale never sets the frame.
- **A refused fit leaves no `frame.json`.** A later stage must not pick up a frame this run refused.
- **Change a threshold only with a reason the user agrees to.** The defaults come from control points read off straightened photos (about 1.5 mm).

## Proof, reports and commands

- **No `git worktree` from a script.** The user keeps worktrees in their own hands; `andruck.py` unpacks commits with `git archive`.
- **Real exit codes; no filter that swallows an error.** A check that cannot fail checks nothing.
- **Diffs ignore changes below 5 % per channel.** Antialiasing noise would make every diff full.
- **An optional tool that is missing skips its check with `not checked: <tool> missing`, never silently and never as an abort.** The report says what it did not see.
- **A report reports; it never changes tokens, library or data.** A finding goes to the user, who decides.
- **Commands for the user run in bash and zsh: arrays for optional flags, no `#` inside a pasted function, `curl -f`.** zsh splits and comments differently, and an error page must not be saved as data.
- **Viewer libraries local, pinned, SHA-256 checked, with their licence; no CDN at run time.** The map keeps working offline and the same.
- **Serve the web map with byte ranges** (`serve.py`). `python3 -m http.server` sends the whole file and pmtiles.js gives up.
