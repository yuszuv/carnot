# Handover: Claude Design

Fill this and pass it on in one of two ways:
- **Claude Code:** `/design <the brief below as one paragraph>` — Claude drafts artboards on one
  canvas and publishes them as a Claude Design artifact.
- **Claude app:** a new Design artifact (artifact type *Design*) with the brief as the request.

Every `<…>` is filled or removed (same slot check as the kickoff). The attribution line from
`source.rights` goes in verbatim; remove that slot and its sentence for a source without a credit
line (protected photos, a text brief).

```text
Design <what: e.g. an A4 landscape town-map leaflet for <place>, a poster, a cover> in the
cartographic design system "<name>" <artifact link, if published>.

Use only these values (from tokens.json, DTCG):
- Paper <hex>, ink <hex> in tints <list>, signal <hex> — colours only through these roles:
  <role → tone, one per line, the ones this design needs>
- Strokes <steps with mm>, symbol sizes <steps with mm>, type sizes <steps with pt>
- Fonts <families, all free licences>
- Symbols as specified: <the legend groups that appear>

Artboards: <e.g. 1 the sheet at 1:1 with map field, list, overview; 2 the legend; 3 the cover>.
Map content is invented geometry in the style — never trace the source map.
Show reading size: one artboard at 100 % on A4.
Every artboard with map content carries this credit line, verbatim: <attribution line from source.rights>
```

Afterwards, values changed on the canvas do not flow back. If a change is wanted, make it in
`tokens.json` and rebuild; the canvas is a view, not a second source.
