# Reference catalogues: the usual symbols per theme

A source shows what its own map needed. A design system built from it has to cover what the
brief's maps will need, in the source's character. The catalogue match (tailoring round 3) compares
the source with the usual symbols of its theme and turns the differences into questions. The source's
specialities stay; they become a group of their own or join an existing one.

## Legend groups and their order

One order for legend, catalogue and specimens, the order a map is built:

1. Water
2. Relief
3. Vegetation and land use
4. Settlement
5. Transport
6. Boundaries
7. Places
8. Economy
9. Tourism and services
10. Margin
11. Small scales

Economy covers agriculture, minerals and energy, and industry; a sheet with many economic symbols may split it into these sub-themes, kept in place 8. A theme uses the groups it needs, in this order. The names become `symbol.*.group`; the place times 10 starts the `order` of the group's symbols (Water 10, 11 …; Transport 50 …), one number over the whole catalogue.

## Catalogues per theme

**Town map** (Stadtplan, about 1 : 5 000 – 1 : 20 000)

| group | usual symbols |
|---|---|
| Water | lake and river area, watercourse line, canal, ferry route, landing stage |
| Relief | mostly none; in hilly towns contours or spot heights; embankment, steps |
| Vegetation and land use | park, forest, cemetery, allotments, sports ground, historic garden |
| Settlement | building, public or landmark building, block ground, industrial and commercial area |
| Transport | streets in three or four classes, pedestrian zone, path, cycle path, steps, railway, tram, station, bus stop, parking, bridge, tunnel |
| Boundaries | district or municipal boundary, rarely |
| Places | district names (labels only) |
| Tourism and services | numbered sights, information, church, museum, monument, viewpoint, toilet, hospital, police, post, bathing, camping |
| Margin | title, legend, scale bar, north arrow, search grid, street index, attribution |
| Small scales | the location map's lines: motorway, main road, railway, places by size |

**Topographic map** (about 1 : 25 000 – 1 : 100 000)

| group | usual symbols |
|---|---|
| Water | river by width, stream, canal, lake, spring, wetland, coast line |
| Relief | index, intermediate and supplementary contours, spot heights, embankment, cliff, rock; hachures or hillshade optional |
| Vegetation and land use | forest by leaf type, scrub, heath, meadow, orchard, vineyard |
| Settlement | built-up area, building, industrial area, landmark buildings (church, tower, chimney, wind turbine), power line |
| Transport | roads by class, track, path, railway by kind, station, airfield |
| Boundaries | national, state, district, municipal; protected areas |
| Places | names by size class, a label hierarchy |
| Tourism and services | viewpoint, hut, camping, monument, sparingly |
| Margin | frame, coordinate grid, scale bar, legend, magnetic declination, sheet index |

**Political world map** (about 1 : 20 000 000 and smaller)

| group | usual symbols |
|---|---|
| Water | ocean and sea, large rivers, large lakes; optional depth tints |
| Relief | none, or a little shaded relief on a physical variant |
| Boundaries | national boundary, disputed boundary, ceasefire line, first-order subdivisions of large states, territory tints (neighbours never share a tint; a dependency in a lighter tint of its state) |
| Places | capitals (framed), large cities by population class, state names in spaced capitals, sea names in italics |
| Margin | graticule, projection, scale with its latitude, legend, insets for small states |

**Picture map** (Bildkarte: a drawn tourist or panorama map, usually `schematic`)

| group | usual symbols |
|---|---|
| Water | lakes and rivers as drawn areas, boats as small pictures |
| Relief | hills and mountains drawn in elevation, shaded landforms |
| Vegetation and land use | drawn trees, fields as textures |
| Settlement | buildings in elevation or oblique view; landmarks drawn recognisably (look up their form first) |
| Transport | roads, trails, railways with a train, cable cars |
| Places | names, often lettered by hand |
| Tourism and services | attractions as vignettes, numbered keys, activity pictograms |
| Margin | title cartouche, compass rose, legend of vignettes, attribution; often no scale |

Another theme (a cycling map, a geological map): take the closest catalogue, name the groups the
theme adds, and say in round 3 that the catalogue is an approximation.

## The match, step by step

1. **Theme from the brief.** The product and its scale pick the catalogue. Several products (a town
   map with an atlas page) → one catalogue per product; symbols shared by both are matched once.
2. **Sort the source in.** Every source symbol (from the legend, the reference board, `source.symbol`)
   goes into a catalogue group.
3. **Three kinds of difference, each a question:**
   - **missing** — the catalogue has it, the source does not, and the brief's data has the class:
     one `multiSelect` per group, “which of these do we add?”. Added symbols are designed in the
     source's language. A catalogue symbol without data to fill it is not offered.
   - **extra** — the source has it, the catalogue does not: what makes the source special. Keep it as
     a group of its own or file it into an existing group (a leaflet's historic gardens into
     Vegetation and land use).
   - **grouped differently** — the source's legend groups otherwise: follow the catalogue order
     (recommended; legends and specimens read better) or keep the source's order.
4. **Scope decides the depth.** Stage 0's scope “only what the source shows” asks only about classes
   the brief's data brings; “a whole catalogue it shapes” goes through every group of the theme.
5. **Record:** `add` decisions for the added symbols, the catalogue group in `symbol.*.group` and its `order`, and the
   round in `findings.md`. The style per group is asked in round 6.

## Style per legend group

Each legend group gets one symbol style, decided per design system and per group from the source's
character and the convention of the theme, with the reason recorded:

| style | what | typical for |
|---|---|---|
| geometric | rings, dots, squares by size class; function by a frame or an underlined name | places |
| pictogram | small solid pictures in one ink, the same box size | agriculture, energy, services |
| code in a shape | a short code or element symbol in an outlined circle | minerals |
| the source's own language | its numbered discs, boxes, arrows | tourism on a leaflet |
| pattern | a raster of glyphs on an area, density per scale | vegetation and land use |

Groups may differ: pictograms for agriculture and codes for minerals on the same sheet are fine.

Record the answer as `legendGroups.<Group>.style` in the root extension (`geometric`, `pictogram`, `code-in-shape`,
`source-language`, `pattern`; the reason in an optional `note`) and point the round-6 decision at it
(`to: "$extensions.legendGroups.<Group>.style"`; `tokens-format.md`, *Rules under $extensions*).

## Inset maps

At most two inset maps (Nebenkarten) per sheet:

| slot | role | when |
|---|---|---|
| 1 | location or overview map | always on a town map; on an atlas page when the main map shows a part of a larger area |
| 2 | detail map or second topic | optional |

An inset gets a hairline frame, its own scale bar, a title, and the line set of the small-scales group.
It never sits across a fold. The rule goes to `inset.rule` in the root extension.

## The group “Small scales”

Symbols that appear only at small scales (location maps, overviews, atlas pages) form a legend group
of their own instead of hiding in an inset: motorway, main road, railway, places by size class, route
shields, built-up area as one tint. It is a reduced line set, not the large-scale symbols shrunk.
Reading rules for small scales: `references/findings.md`, *Small scales*.
