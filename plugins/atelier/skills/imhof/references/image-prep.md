# Image preparation: from phone photo to measurement image

The goal is an image you can **measure**: square, true to scale (px/mm known), neutral paper, no
reflections, as sharp as the best shot. Scripts are in `scripts/`. Each stage writes to a numbered
folder so you can go back (paths below are relative to `work/<project>/`):

    work/<project>/raw  01-inventory  02-rectified  03-mosaic  04-prepared  05-colors  05b-restored  06-measurements  07-build

## 0 · Capture (when you can influence it)

Ask for a **reference photo** before computing, not as advice afterwards: one overall shot with a
white reference and a ruler in the frame, by the rules below. Give the user these before they shoot:

- **Diffuse daylight**, no flash, no ceiling lamp straight above. Behind glass: shoot at an angle and darken the reflection.
- **Laminated, glossy or behind film:** a polarising filter if there is one (on the lens, turned until the sheen goes), light from the side, and **three or more photos of the whole sheet from different angles**, so that a reflection moves while the paper stays (*Deglare* below).
- **A white reference in the frame**: a sheet of printer paper or a grey card next to the map. Only then does “paper assumed white” become a measurement.
- **A size reference**: a ruler at the edge, or write down the sheet size (A4? A3?). Without a size there are no mm.
- **A faded original:** photograph the colour references too — a flag, a legend field, an unfaded corner under a frame or fold (`restore.md`).
- **One overall shot, square on**, the whole sheet with margin; then **close-ups with 30 % overlap**, from a similar distance, as parallel as possible.
- Lay the map flat; avoid folds and pins. Two more photos beat one oblique one.

## 1 · Inventory: `inventory.py`

    python3 inventory.py raw/*.jpg --out 01-inventory

Gives sharpness (variance of the Laplacian), colour cast (OKLab a/b of the brightest pixels),
glare share, sheen share (soft reflections) with advice, and a contact sheet. **Look at the contact sheet** and decide per photo: overall
(geometry), close-up (sharpness) or discard. Blurred photos (< 60) still work as the overall shot,
not as a measurement source.

## 2 · Rectify: `rectify.py`

    python3 rectify.py raw/overall.jpg --grid --out 02-rectified        # read corners
    python3 rectify.py raw/overall.jpg --auto --out 02-rectified        # try
    python3 rectify.py raw/overall.jpg --corners "x,y x,y x,y x,y" --mm 297x210 --out … --name sheet

`--auto` finds the largest quadrilateral and writes `<name>-corners.jpg` — look at it. If it finds
none, or one that cannot be the sheet (the whole image frame, opposite edges more than 1.6× apart,
with `--mm` an aspect ratio more than 15 % off), it writes the grid image `<name>-grid.jpg`, says why
on stderr and **exits with 3**: read the corners off the grid and pass `--corners`. A bright textured
background (woodchip wallpaper, display case) is the usual cause.

`--auto` may also take the **printed map frame** for the sheet: a strong neatline is often the
largest quadrilateral. Then the paper margin is cut off. That matters when the paper colour is
needed — `enhance.py`'s paper detection, a paper tone, the paper row of `references.csv`: give
`--corners` at the paper edge (read off `<name>-grid.jpg`), and with `--mm` the sheet's size, not
the frame's. Use that rectified overall shot (margin included) as the mosaic base, so the margin is in
`mosaic.png` and `measure.png` and `enhance.py --paper x,y,w,h` can point at it; the white point and
the paper row then come from the overall photo's margin. For geometry alone the frame is fine; record
which one `--mm` refers to.
A displayed image is scaled down: convert coordinates back with the display factor. `--mm` sets
px/mm. **Sheet size unknown:** leave `--mm` out — `rectify.py` keeps the aspect of the corners and
writes `px_per_mm: null` — and record “sheet size unknown” in `assumptions`. Do not fall back to A4;
an assumed size is only recorded as such when the user names it.

Do **not** rotate close-ups by hand; registration does it.

## 3 · Mosaic: `mosaic.py`

    python3 mosaic.py --base 02-rectified/sheet.png --images raw/close*.jpg \
        --out 03-mosaic --px-per-mm 12 --base-px-per-mm <from sheet.json> --exponent 8

SIFT + MAGSAC homography per close-up onto the overall shot, merged by local sharpness. Many-to-one
matches are removed and implausible homographies (non-convex, extreme stretch) are rejected —
repetitive map patterns (blocks, grids) otherwise produce a degenerate “error 0” registration.
**Check `registration.json` and `coverage.png`:**

- inliers ≥ 100 and error ≤ 2 px (base resolution): good.
- error > 4 px: the sheet bulged or folded between shots — use that photo for colour and symbols only, not for sizes across the seam.
- double contours at seams: raise `--exponent` (8–12) so the sharper photo wins harder.
- **look at the mosaic preview** — numbers alone do not show a smeared mosaic.

**The mosaic is for geometry, not colour.** Each close-up brings its own exposure and white balance;
the merge hides the seam in the numbers but not in the colour. Take colour samples inside one
photo's area of `coverage.png`, away from seams, and sizes from anywhere.

Target 10–12 px/mm (≈ 250–300 dpi); a phone photo rarely gives more. Without an overall shot (only
overlapping parts): rectify the largest part and use it as base; as a last resort
`cv2.Stitcher_create(cv2.Stitcher_SCANS)` gives a mosaic without scale.

## Deglare: `mosaic.py --deglare`

For a laminated or glossy sheet: when `inventory.json` gives a `glare_advice` (sheen and glare
together ≥ 0.5 % of a photo), ask for more photos of the **whole** sheet from other angles
(polariser, light from the side), then fuse them:

    python3 mosaic.py --deglare --base 02-rectified/sheet.png --images raw/overall2.jpg raw/overall3.jpg \
        --out 03-mosaic/deglare --px-per-mm 12 --base-px-per-mm <from sheet.json>

Every photo is registered onto the rectified base; per pixel the fusion takes the mean of the samples
that show no sheen. A reflection moves between the photos, the paper does not, so a reflection seen
in only some photos disappears. Enhance the fusion into its own folder:

    python3 enhance.py 03-mosaic/deglare/mosaic.png --out 04-prepared/deglare --flatten

**Colours** (`colors.py`, `restore_colors.py --image`) are then measured on
`04-prepared/deglare/measure.png`; **sizes** and sharp detail on `04-prepared/measure.png` from the
close-up mosaic. With the same `--px-per-mm` and `--base-px-per-mm` in both mosaic runs the two
images share one pixel grid, so coordinates carry over.

Check, and report:
- `registration.json` → `fused_photos` (the base plus every registered photo). If no photo registers,
  the summary says “nothing fused: only the base” and `mosaic.py` exits with 3: the outputs are the
  base alone, its sheen is all still there. Take the photos again (whole sheet, enough overlap) or
  go on with the base and name its glare.
- `glare-left.png`: white where every photo that covers the pixel shows sheen — the colour there is
  not reliable. `registration.json` gives that share as `glare_left_share`; say it, do not hide it.
  A spot that stays white needs another angle.
- **Only detectable sheen is marked**: brighter than the paper and nearly colourless. Sheen over dark
  ink or a saturated colour fill is not detected, so “not marked” is not “clean”; black is not
  guaranteed.
- The paper level is the brightest colourless plateau spread over at least 9 of 16 cells of the
  photo. It fails when a flat reflection covers about 35 % of the photo or more (it then passes for
  the paper), when the sheet fills less than about 30 % of the frame on a colourless desk (the desk is
  taken for the paper), when the map is printed edge to edge (no paper in view), and with a lighting
  gradient over about ±0.08 L. Shoot the sheet filling the frame, in even light.
- **Clipped paper is paper.** A scan or a bright photo puts the paper at 248–255, which is clipped.
  Clipped pixels spread over 9 of the 16 cells count as paper and give no `glare_advice`; only a
  compact blown-out region is sheen. On such paper nothing brighter can be seen, so sheen there is
  not detectable either.
  The same limit holds for a reflection that is itself clipped: from about 35 % of the photo on it is
  spread enough to count as paper and is not marked. Take the photo again from another angle.

## 4 · Prepare: `enhance.py`

    python3 enhance.py 03-mosaic/mosaic.png --out 04-prepared --flatten \
        [--paper x,y,w,h] [--paper-target neutral|#f5efe0]

Two versions, **never mix them up**:

- `measure.png`: white balance to paper (+ illumination flattening) only. **All colour measurement here.**
- `view.png`: CLAHE, denoising, sharpening. For looking, tracing, recognising symbols.

Paper detection: brightest calm area (clipped glare left out), then grown to everything of the
paper's colour under the local light; `paper-mask.png` shows the result — **look at it**. If it sits
on courtyards, tint areas or the wall, give `--paper`; if no plausible paper is found, `enhance.py`
stops with exit code 2 and asks for it. Never pick paper by low chroma: under tungsten light the
paper is the yellow thing while an ink looks grey.

Paper target:
- `neutral` (offset white #f4f4f4) for modern prints on white paper. Without a white reference in the frame this is an **assumption** and is recorded as one.
- a hex value only with evidence (grey card in frame, calibrated scan). Historic paper is cream; balancing it to white loses the tone, setting a tone without evidence invents it. If unsure: balance to neutral and adopt the paper tone from a **public-domain scan of the same series** (status `adopted`).

## Failure patterns

| Symptom | Cause | Remedy |
|---|---|---|
| everything yellow/orange | tungsten light | `enhance.py` balances; record the assumption |
| green cast | fluorescent light, reflection in glass | white reference, else balance and flag |
| bright clipped patches, soft sheen (`glare_advice` in `inventory.json`) | reflection, flash, laminate | more photos of the whole sheet from other angles, `mosaic.py --deglare` (*Deglare* above); report `glare_left_share`; sheen over dark ink is not detected |
| pale, washed-out inks, yellowed paper | fading, ageing under film | `enhance.py` balances the paper only; the inks need stage 1b with colour references (`restore.md`) |
| gradual dark side or corner | light fall-off | `--flatten` |
| dark bands across the sheet | fold, hard shadow | `--flatten` does not remove them: re-shoot in diffuse light, or set `--paper` and measure colour away from folds and shadows |
| a pale fill shows in `paper-mask.png` as paper | strongly curved light (lamp close to the sheet, strong vignetting) and a fill < ~5 % darker than the paper | check `paper-mask.png`, set `--paper x,y,w,h` |
| doubled type | misregistration at a seam | raise `--exponent`; leave the bad photo out |
| radial smear across the mosaic | degenerate homography | fixed by the plausibility check; if it recurs, register that photo against a closer crop |
| rosettes, moiré | offset screen in the close-up | measure an area colour as median over ≥ 5 mm (`--sample r ≥ 30`) |
| strokes too thick | blur | sizes from the sharpest close-up, recorded as upper bound |
