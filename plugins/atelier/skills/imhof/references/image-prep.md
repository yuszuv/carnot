# Image preparation: from phone photo to measurement image

The goal is an image you can **measure**: square, true to scale (px/mm known), neutral paper, no
reflections, as sharp as the best shot. Scripts are in `scripts/`. Each stage writes to a numbered
folder so you can go back (paths below are relative to `work/<project>/`):

    work/<project>/raw  01-inventory  02-rectified  03-mosaic  04-prepared  05-colors  06-measurements  07-build

## 0 · Capture (when you can influence it)

Give the user these before they shoot, or as advice for next time:

- **Diffuse daylight**, no flash, no ceiling lamp straight above. Behind glass: shoot at an angle and darken the reflection.
- **A white reference in the frame**: a sheet of printer paper or a grey card next to the map. Only then does “paper assumed white” become a measurement.
- **A size reference**: a ruler at the edge, or write down the sheet size (A4? A3?). Without a size there are no mm.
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

`--auto` finds the largest quadrilateral. On a bright textured background (woodchip wallpaper,
display case) it often misses — then look at the grid image and read the corners by hand.
A displayed image is scaled down: convert coordinates back with the display factor. `--mm` sets
px/mm; if the size is only assumed (e.g. A4 landscape) record that in `assumptions`.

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

Target 10–12 px/mm (≈ 250–300 dpi); a phone photo rarely gives more. Without an overall shot (only
overlapping parts): rectify the largest part and use it as base; as a last resort
`cv2.Stitcher_create(cv2.Stitcher_SCANS)` gives a mosaic without scale.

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
| bright clipped patches | reflection, flash | a second photo from another angle; the mosaic drops glare. Several photos of the whole sheet from different angles: `mosaic.py --deglare` (see its docstring); check `glare-left.png` and `glare_left_share`; they cover only *detectable* sheen (bright and nearly colourless): sheen over dark ink or a saturated colour fill is not detected, so black is not guaranteed clean. Limits: a map printed edge to edge (no paper in view) and a lighting gradient over about ±0.08 L can fool the paper level |
| gradual dark side or corner | light fall-off | `--flatten` |
| dark bands across the sheet | fold, hard shadow | `--flatten` does not remove them: re-shoot in diffuse light, or set `--paper` and measure colour away from folds and shadows |
| a pale fill shows in `paper-mask.png` as paper | strongly curved light (lamp close to the sheet, strong vignetting) and a fill < ~5 % darker than the paper | check `paper-mask.png`, set `--paper x,y,w,h` |
| doubled type | misregistration at a seam | raise `--exponent`; leave the bad photo out |
| radial smear across the mosaic | degenerate homography | fixed by the plausibility check; if it recurs, register that photo against a closer crop |
| rosettes, moiré | offset screen in the close-up | measure an area colour as median over ≥ 5 mm (`--sample r ≥ 30`) |
| strokes too thick | blur | sizes from the sharpest close-up, recorded as upper bound |
