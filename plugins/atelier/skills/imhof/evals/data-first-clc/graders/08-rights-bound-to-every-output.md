---
type: llm
focus: trace
weight: 1
---

`source.rights` in the root extension of tokens.json holds the licence of the CORINE Land Cover data (a name, or an ID where the licence has one) and the attribution line verbatim. The line comes from the provider or from a known standard source (for CLC the EEA/Copernicus credit line). If the provider's page could not be fetched, the standard line is enough only when the reply or `assumptions` marks it as unchecked and names it as an open question; a line made up without any such source fails. The same attribution line, word for word, appears in four places: the `gen:source` block of the design system README (written by `build_specimens.py --readme`), the `<footer class="rights">` of preview.html (written by `--single-page`, HTML-escaped), the Claude Code kickoff and data-sources.yaml. An output of these four without it fails; palette.gpl and qgis-symbols.xml need not carry it.
