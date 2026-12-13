# Restoring faded colours (stage 1b)

Print colours fade: under light and film yellow and magenta go first, cyan and black last, and the
paper yellows. Stage 1b estimates the presumed original state of the print and writes it beside the
measurement. Restored is the **palette**, not the photo. Script: `restore_colors.py` (its `--help`
has the model and every field).

## Three values, kept apart

| value | where | status |
|---|---|---|
| **measured** (today) | `source.palette.*` | `measured`, never touched; add “measured on a faded original” to the evidence |
| **restored** (presumed original state) | `restored.palette.*`, each tone with `from` its measured tone | `derived`; evidence: method, references, residual ΔE_OK. `assumed` when only the white point was corrected |
| **stronger** | `palette.*` in the design system | tailoring decision `adapt`, reason “stronger than the original” |

None overwrites another; the tailoring picks per tone (*The tailoring question* below).

## Ask for references first

The model needs fields whose printed colour is known. Ask the user for them in stage 0, before any
computing, and say what each one is for:

- **flags** (a world or political map): the print coverage of a flag field is known;
- **legend fields** whose colour is named (in the legend, in the publisher's documentation);
- **an unfaded corner**: under a frame, a fold, a sticker, the back of a laminated sheet; it gives the
  original directly (as `target_hex`, measured there);
- **the publisher's corporate design manual** (`colour-standards.md`): defined colours as targets;
- **black text**: nearly always K100.

A factor is only well determined for an ink that the references actually contain. Ask for a set
that covers all four: e.g. a red flag field (M+Y), a blue one (C+M), a yellow one (Y) and black text
(K). An ink no reference contains stays at factor 1 and is not restored (*unconstrained*, below).

**Without any reference**, only the white point is corrected: the yellowed paper is lifted back to
white and every tone moves with it. That removes the yellow veil; it does **not** bring back an ink
that faded — a pale red stays pale. Say this plainly before the user expects “like new”, and record
it as an assumption.

## Method, in this order

1. **References in the image.** Fields with a known target. The target is the **print coverage**
   (`target_cmyk`): a flag red printed as M100 Y100, a yellow as Y100, text as K100. It is not the
   official flag colour: the goal is the original state of the print, and the print only approximated
   the flag with four inks. The official colour is a hint for “stronger” (below). List every
   reference with its location, target and the source of the target in `references.csv`.
2. **Fade model per ink.** Measured values and targets become CMYK coverage (naive conversion, no ICC
   profile); per ink a factor says how much of it is left. Paper yellowing is handled apart, as the
   white point. The model is then applied to the whole palette, and the residual per reference
   (ΔE_OK between restored and target) is reported.
3. **Without references in the image:** colour standards and the publisher's manual
   (`colour-standards.md`) as targets; otherwise white point only, recorded as an assumption.

## references.csv

One row per reference, UTF-8, in `05b-restored/`. Exactly one row is named `paper`. Each other row
needs a target (`target_cmyk` wins over `target_hex`) and either `measured_hex` or `x,y,r` (the
median over a disk of radius r pixels in `--image`).

```csv
name,target_cmyk,target_hex,target_source,measured_hex,x,y,r
paper,,#f4f4f4,enhance.py neutral target,#f4f4f4,,,
flag-red,0 1 1 0,,print coverage of a two-ink red,,812,430,12
flag-blue,1 0.8 0 0,,print coverage of a flag blue,,640,512,10
flag-yellow,0 0 1 0,,print coverage of a flag yellow,,955,300,10
text-black,0 0 0 1,,body text,,1210,88,4
unfaded-corner,,#2f6fb0,measured under the frame,,402,377,8
```

The last row takes its target from an unfaded part (the colour measured under the frame); its
`x,y,r` is the same ink where it faded. Locations are pixels in `04-prepared/measure.png`.

**The paper row, after `enhance.py`.** The palette is measured on `measure.png`, and `enhance.py` has
already balanced the paper (to `#f4f4f4` with `--paper-target neutral`). So `measured_hex` of the
paper row is the paper **as found in `measure.png`**, and `target_hex` is **the same neutral paper**
— unless the original paper tone is known (an unfaded margin, a cream from the publisher), then that
tone. An empty `target_hex` means `#ffffff`: on a balanced image that corrects the white point a
second time and lifts everything. Use the balanced image throughout; never mix raw and balanced
values in one file.

## Run

Once stage 3 has written `source.palette.*`:

```bash
python3 $S/restore_colors.py --references 05b-restored/references.csv --tokens tokens.json \
        --out 05b-restored --image 04-prepared/measure.png --into tokens.json
```

Outputs: `restored.json`, `restore-report.md`, `restored-view.png` (with `--image`), and the group
`restored` in `tokens.json` (`--into`). `restored-view.png` is captioned “restored, not measured”; it
may go beside the reference board for looking, never in place of `measure.png` for measuring.
`build_tokens.py --check` then checks the group (status, `from`, method, hex against OKLCH).

## Reading restore-report.md

- **Fade factors**, one per ink (0…1, 1 = not faded). Two marks need saying in the report to the user:
  - *unconstrained*: no reference contains this ink; its factor is left at 1, so that ink is **not
    restored**. Ask for a reference with that ink, or say which tones it leaves as measured.
  - *bounded*: the raw estimate was outside 0…1 and is clamped (the raw value is listed). Usually a
    wrong target or sheen left on a reference; look at those references.
- **References**, largest residual first. A residual above 0.05 makes the reference an **outlier**,
  and the largest is the most likely wrongly assigned one (the wrong flag, a field under sheen, a
  target from the wrong source). **Check outliers, do not delete them:** look at the spot in
  `measure.png` and at its target. A wrong location or target is corrected in the row and the script
  run again; a reference that is right stays in, and its residual is reported. Removing rows until
  the numbers look good is not allowed.
- **Recommendation**: `recommend_restored` is true when the median residual is ≤ 0.03, the
  maximum ≤ 0.06 ΔE_OK, **and every fitted ink has a spare reference** (it is used by at least two
  references; `references_per_ink`, `spare_references` ≥ 1). An ink seen in one reference only is
  fitted exactly to it: its residual is 0 by construction and proves nothing (one black text sample
  gives K and a residual of 0). `recommend_reason` says why not; pass it on and ask for the missing
  second reference.
- **Tones**: measured and restored side by side; `clipped` when the restored colour left the sRGB
  gamut and was clipped.

## The tailoring question

In the palette round, per tone and bundled (one question for the tones that share an answer):
**measured, restored or stronger?**

- Recommended is **restored** when `recommend_restored` holds. Otherwise put **measured** first and
  name the residual that stands against restored.
- **restored**: the design system aliases it, `"$value": "{restored.palette.red}"`, decision `keep`
  from `source.palette.red` (restored is the original state of the same ink).
- **stronger**: a tone beyond the original, e.g. towards the official flag colour; decision `adapt`,
  reason “stronger than the original”, the official colour as evidence.
- **measured**: the faded tone as it is today; decision `keep`.

With white point only (status `assumed`, no residuals), there is no recommendation: offer restored
as “white point only” and say what it cannot do.
