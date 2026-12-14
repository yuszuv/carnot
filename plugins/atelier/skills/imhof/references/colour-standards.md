# Are the colours already defined somewhere?

A measured colour may be a defined one: the publisher's house colour, a spot ink, a RAL paint, a
colour of an official symbol catalogue. If so, the design system should name and use the defined
value — with the measurement as the check, not the other way round. Run this in stage 3, before the
tailoring round, so the palette question can offer "adopt the standard".

## Order of checks

1. **The publisher's own definition.** Town, region, company or publisher usually have a corporate
   design manual (*Corporate Design Handbuch*, *Gestaltungsrichtlinien*, *Gestaltungsmanual*, brand
   guide) that lists their colours with Pantone/HKS, CMYK, RGB and RAL values. Search for it
   (`<publisher> Corporate Design Farben`, `… Gestaltungshandbuch PDF`), cite the document and page.
   This is the strongest evidence: status `adopted`, evidence = document, page, value.
2. **The printing context.** An offset leaflet prints CMYK process colours or spot inks (in Germany
   often HKS, otherwise Pantone). A palette that is *one hue in tints* (violet 20/50/80 %) points to a
   single spot ink or a single CMYK build; say so. Spot libraries are proprietary: match only against
   libraries the user owns (`--library hks-k.ase`), and only RGB entries — CMYK and LAB entries need an
   ICC profile to become screen colours and are skipped with a count.
3. **Standard colour systems.** `match_colors.py` checks the bundled RAL Classic approximations
   (paints, signs, façades — relevant for signage maps and building plans, rarely for print) and any
   library passed in (.gpl, .csv, .json, .ase). It rejects matches across hues and between a coloured
   tone and a grey, and marks matches of near-neutral tones (paper, greys) as weak: half of every
   library is grey.
4. **Official catalogues.** For ATKIS-, ALKIS- or PlanzV-bound maps the catalogue's colour values win
   anyway (`references/sources.md`); adopt them.
5. **Historic sources** have no defined colours; the measurement is the value.

```bash
python3 $S/match_colors.py tokens.json --out 07-build --source [--library <their-library>.ase]
```

## What to do with a match

| finding | status in the design system | evidence |
|---|---|---|
| publisher's manual names the colour | `adopted`, value from the manual | document, page, value; measured ΔE as a check |
| close match in a library, publisher silent | ask in the tailoring round: adopt the standard, or keep measured | "near RAL 3028 Pure red, ΔE_OK 0.03 (approximation)" |
| candidate only | keep `measured`; mention the candidate in the evidence | |
| neutral match (paper, grey) | ignore unless the context is paint or signage | |

The measured value always stays in `source`; adopting a standard is an `adapt` decision whose design value has status `adopted` (`references/tailoring.md`).
RAL, Pantone, HKS and NCS are trademarks; bundled RAL values are screen approximations (`data/README.md`).
