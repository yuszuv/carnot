# Kickoff: <map name>, built with kanevas

1. Copy `<tokens.json path>` to `<map folder>/design/tokens.json` and the `symbols/` folder beside it to
   `<map folder>/design/symbols/`.
2. Start a fresh `claude` session in `<map folder>` and paste the prompt below.

```text
Build <product names> with the kanevas skill from design/tokens.json.

The style comes from imhof and is fixed: token format 1.0 ("formatVersion": "1.0" in $extensions["de.sternprodukt"]),
shown in the Design System artifact <artifact link>. Change no design value; a finding about the style is a proposal
for imhof. kanevas writes data-sources.yaml and .claude/rules/map-style.md (also in the map folder, an existing one stays) itself.

- Products (tailoring.brief.products): <one line per product: name, medium, tool, format, scale, extent>
- Content classes (`content`): <content class keys>. data-sources.yaml maps the data onto them.
- Data named in the brief: <data from tailoring.brief>
- Rights: credit line of the source (source.rights), verbatim: <credit line from source.rights>. The map is for
  <audience from tailoring.brief>.
- Left for the build from imhof's probe: <data findings from probe/findings.md>

Start with kanevas stage 0 (take over).
```
