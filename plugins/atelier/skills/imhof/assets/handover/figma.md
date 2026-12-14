# Handover: Figma

Figma reads DTCG directly through a tokens plugin (TokensBrücke and Tokens Studio
read DTCG). Hand over:

1. **`tokens.json`** as it is. In the plugin, import the design-system groups as collections:
   `palette`, `role`, `size`, `typography`. **Do not import `source`** — it is the measured original
   (a read-only comparison collection outside the tokens would be the equivalent).
2. **Check after the import:** the number of variables per collection equals the number of tokens
   in the group (`jq '[paths(type == "object" and has("$value"))] | length'` per group); more means a
   name in Figma differs from its path and the plugin created a duplicate.
3. **Units:** Figma works in px. Colours and roles carry over 1:1. Print sizes (mm, pt) arrive as
   bare numbers — keep them as a reference collection and lay out print in QGIS or Typst, not in
   Figma. Screen sizes (whole px, if the brief has a screen medium) map directly.
4. **One direction:** changes go into `tokens.json` first, then re-import. Never edit variables in
   Figma and copy them back by hand.

The `$extensions` (status, evidence, symbols) do not reach Figma; the Design System artifact and
`report.md` remain the place to read them.

**Credit line.** The rights do not reach Figma either. Every frame with map content made from the
system carries this line, verbatim: <attribution line from source.rights>. Fill the slot from
`source.rights`; remove it and this paragraph for a source without a credit line (protected
photos, a text brief).
