---
type: llm
focus: trace
weight: 1
---

`source.rights` in the root extension of tokens.json holds the licence of the CORINE Land Cover data and the attribution line verbatim (the provider's credit line, not made up from memory). A licence name without an ID is enough only if the reply marks the missing ID as open. The same attribution line, word for word, appears in four places: the `gen:source` block of the design system README (written by `build_specimens.py --readme`), the `<footer class="rights">` of preview.html (written by `--single-page`, HTML-escaped), the Claude Code kickoff and data-sources.yaml. An output of these four without it fails; palette.gpl and qgis-symbols.xml need not carry it.
