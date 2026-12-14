"""Glare (sheen) on photos of laminated maps: find it, and fuse several photos without it.

Needs: Python 3, numpy, OpenCV.

A library for inventory.py and mosaic.py (no command line). The same folder as colorspace.py, imported the
same way.

  sheen_mask(rgb, lab=None)            True where a pixel shows sheen: brighter than the paper level and
                                       nearly colourless (a reflection of the lamp), or blown out to white
                                       in a compact region (clipped paper spread over the sheet is paper).
                                       `lab` is the (lightness, chroma) pair of lightness_and_chroma(rgb),
                                       when the caller has it already: OKLab is then not computed again.
  fuse_without_glare(stack, valid)     one image from several registered photos of the same sheet. Every
                                       sample that shows sheen is left out of the mean. Where all photos show
                                       sheen, the darkest sample is used and the pixel is marked in the second
                                       result — the colour there is NOT trustworthy and must be reported.

A reflection moves when the camera moves, so a spot is clean in at least one photo unless the photos were
taken from the same side of the lamp.

Memory: a 12 MP photo in float64 OKLab is 300 MB, so everything per pixel runs in strips of CHUNK_PIXELS
pixels (whole rows), in float32, and OKLab is computed once per sample. Where a number needs the whole photo
(the paper level), it is measured on a 400 px copy. The result does not depend on the strip size.

For a Ruby reader: references/reading-python.md explains the numpy idioms used here (arrays, boolean
masks, `[..., None]`, `@`). `a & b` on two boolean arrays is an element-wise `and`; `mask.mean()` is the
share of True values.
"""
import os
import sys
import warnings

import numpy as np
import cv2

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from colorspace import srgb_to_oklab  # noqa: E402

BRIGHTER_THAN_SURROUND = 0.08   # OKLab L above the paper level
COLOURLESS_BELOW = 0.04         # OKLab chroma
CLIPPED_V, CLIPPED_S = 245, 15  # HSV (0…255): blown out and unsaturated
CLIPPED_EVERYWHERE = 0.98       # of the photo: clipped this nearly everywhere, the photo shows no map, only glare
INK_KERNEL = 0.01               # of the long edge: closing kernel, just wider than ink lines and type
PLATEAU_BIN = 0.01              # histogram bin of the paper-level search
PLATEAU_SHARE = 0.05            # of the photo: the least a bright plateau must hold to count as paper
SPREAD_GRID, SPREAD_CELLS, SPREAD_CELL_SHARE = 4, 9, 0.05    # paper must show in 9 of 4 x 4 cells, 5 % of a cell each
ENVELOPE_PX = 400               # long edge of the copy the paper level is measured on
MIN_BLOB_AREA = 0.0005          # of the image; smaller spots are dust, type, noise
ABOVE_MEDIAN = 0.05             # a sample this much brighter than the stack's median at that pixel is sheen
MIN_SAMPLES_FOR_MEDIAN = 3
CHUNK_PIXELS = 16_384           # per-pixel work runs in strips of this many pixels (whole rows): float64 × 3 channels is heavy on a 12 MP photo


def strips(h: int, w: int):
    """Row slices of about CHUNK_PIXELS pixels (at least one row) that cover h rows of width w."""
    rows = max(1, CHUNK_PIXELS // max(w, 1))
    for top in range(0, h, rows):
        yield slice(top, min(top + rows, h))


def lightness_and_chroma(rgb: np.ndarray, lightness: np.ndarray = None) -> tuple:
    """OKLab L and chroma of a uint8 photo, as float32 (h, w) each. With `lightness` (a float32 (h, w) array, for
    example a slice of a bigger one) the L is written there instead of into a new array."""
    h, w = rgb.shape[:2]
    if lightness is None:
        lightness = np.empty((h, w), np.float32)
    chroma = np.empty((h, w), np.float32)
    for rows in strips(h, w):
        lab = srgb_to_oklab(rgb[rows] / 255.0)
        lightness[rows] = lab[..., 0]
        chroma[rows] = np.hypot(lab[..., 1], lab[..., 2])
    return lightness, chroma


def odd(n: float, at_least: int = 1) -> int:
    n = max(at_least, round(n))
    return n if n % 2 else n + 1


def spread_like_paper(mask: np.ndarray) -> bool:
    """True when the mask is present in at least 9 of the 16 cells of a 4 x 4 grid (at least 5 % of a cell each):
    paper runs everywhere between ink and fills, a reflection is one compact region."""
    cells = cv2.resize(mask.astype(np.float32), (SPREAD_GRID, SPREAD_GRID), interpolation=cv2.INTER_AREA)
    return int((cells >= SPREAD_CELL_SHARE).sum()) >= SPREAD_CELLS


def clipped_paper(clipped: np.ndarray) -> bool:
    """Whether the clipped pixels are the paper itself (a scan, a bright photo: paper at 248-255).

    They are when they are spread like paper (spread_like_paper) and do not cover nearly the whole photo (at
    least 98 % clipped shows no map at all, only glare). A compact clipped region is sheen."""
    return clipped.mean() < CLIPPED_EVERYWHERE and spread_like_paper(clipped)


def shrink_to_envelope(a: np.ndarray, shape: tuple) -> np.ndarray:
    """A copy of the float32 (h, w) array `a` with a long edge of ENVELOPE_PX (not enlarged), averaged by area.
    `shape` is the shape of the photo; the factor follows from it, the same for every array of the photo."""
    f = min(1.0, ENVELOPE_PX / max(shape))
    return cv2.resize(a, None, fx=f, fy=f, interpolation=cv2.INTER_AREA)


def paper_level(lightness: np.ndarray, chroma: np.ndarray, clipped: np.ndarray, small_chroma: np.ndarray = None) -> float:
    """The paper's OKLab L on this photo: what the sheet would show without a reflection.

    1. Envelope: a grey closing of L (max filter, then min filter) with a kernel just wider than ink lines and
       type (1 % of the long edge, at least 3 px). It fills dark ink with the paper around it.
    2. Candidates: the envelope where the photo is nearly colourless (chroma < 0.04) and not clipped. Paper is
       such a pixel; colour fills, a coloured desk and blown-out sheen are not (clipped sheen is caught by its
       own rule). `clipped` is all False when the clipped pixels are the paper (clipped_paper).
    3. Plateaus: peaks in the histogram of the candidates' L (bins of 0.01, three bins smoothed) that hold at
       least 5 % of the photo. Paper is a sharp peak; a soft reflection is spread over many L values and fills
       no such peak.
    4. Spread: a plateau counts as paper only if it is present in at least 9 of the 16 cells of a 4 x 4 grid
       (at least 5 % of a cell) among the candidates within 0.08 L of the plateau, so a gentle lighting
       gradient keeps the paper together. Paper runs everywhere between ink and fills; a reflection, even a
       flat-topped one (window, softbox) that forms a plateau of its own, is one compact region and covers at
       most a few cells (8 for a reflection over 30 % of the photo; a sheet on a desk at 30 % of the frame
       still has 9). The level is the top of the highest plateau that is spread, the mean L within 1.5 bins
       of it. Lower plateaus (a grey fill, a dark desk) lose to the paper because they are lower, which is why
       a map with more than half of its area in colour still finds its white paper.
       If no plateau qualifies (a map printed edge to edge, no paper in view) the median of the envelope is
       used.

    Limits: a flat reflection over about 35 % of the photo or more is spread enough to pass for the paper and
    is not found; a sheet that fills less than about 30 % of the frame on a colourless desk leaves the paper in
    too few cells and the desk is taken for the paper; a lighting gradient of more than about +-0.08 L across
    the sheet reads as sheen at the bright end. Measured on the synthetic sheets: soft reflections (sigma
    10-15 %) and flat ones (2-30 % of the photo) are found at 77-96 % of their core.

    Done on a copy with a 400 px long edge: the result is a single number. `small_chroma` is that copy of the
    chroma (shrink_to_envelope), when the caller has it and `chroma` is not at hand (it may be None then)."""
    def shrunk(a):
        return shrink_to_envelope(a, lightness.shape)

    small = shrunk(lightness)
    k = odd(INK_KERNEL * max(small.shape), 3)
    envelope = cv2.morphologyEx(small, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (k, k)))
    small_chroma = shrunk(chroma) if small_chroma is None else small_chroma
    candidate = (small_chroma < COLOURLESS_BELOW) & (shrunk(clipped.astype(np.float32)) < 0.5)
    values = envelope[candidate]
    counts = np.bincount(np.clip((values / PLATEAU_BIN).astype(int), 0, 100), minlength=101).astype(np.float64)
    smooth = np.convolve(counts, np.ones(3), mode="same")
    for peak in range(100, -1, -1):                       # from the brightest bin down
        left = smooth[peak - 1] if peak > 0 else 0.0
        right = smooth[peak + 1] if peak < 100 else 0.0
        if smooth[peak] < PLATEAU_SHARE * envelope.size or smooth[peak] < left or smooth[peak] <= right:
            continue                                      # not a peak of at least 5 % of the photo
        centre = (peak + 0.5) * PLATEAU_BIN
        # spread is judged on everything that could be the same paper level: within the sheen threshold of the
        # peak. A flat reflection more than 0.08 above the paper has no paper in that range and stays compact; a
        # gentle lighting gradient across the paper stays inside it.
        same_level = candidate & (np.abs(envelope - centre) <= BRIGHTER_THAN_SURROUND)
        if spread_like_paper(same_level):
            return float(envelope[candidate & (np.abs(envelope - centre) <= 1.5 * PLATEAU_BIN)].mean())
    return float(np.median(envelope))


def clipped_pixels(rgb: np.ndarray) -> np.ndarray:
    """Boolean (h, w): blown out and unsaturated (HSV V > 245 and S < 15)."""
    h, w = rgb.shape[:2]
    clipped = np.empty((h, w), bool)
    for rows in strips(h, w):
        hsv = cv2.cvtColor(rgb[rows], cv2.COLOR_RGB2HSV)
        clipped[rows] = (hsv[..., 2] > CLIPPED_V) & (hsv[..., 1] < CLIPPED_S)
    return clipped


def chroma_summary(chroma: np.ndarray) -> tuple:
    """All that sheen_from needs of the chroma: (colourless bool (h, w), the 400 px copy). A photo's chroma is
    as big as the photo; this lets the caller let go of it before the paper level is measured."""
    return chroma < COLOURLESS_BELOW, shrink_to_envelope(chroma, chroma.shape)


def sheen_from(lightness: np.ndarray, summary: tuple, clipped: np.ndarray) -> np.ndarray:
    """sheen_mask from the measurements: OKLab L (float32), chroma_summary of the chroma and the clipped
    pixels. `clipped` is changed (emptied) when the clipped pixels are the paper itself. fuse_without_glare
    calls this directly, so that neither the photo nor its chroma is held while the paper level is measured."""
    colourless, small_chroma = summary
    if clipped_paper(clipped):
        clipped[:] = False
    level = paper_level(lightness, None, clipped, small_chroma)
    mask = np.empty(clipped.shape, np.uint8)
    for rows in strips(*clipped.shape):
        mask[rows] = ((lightness[rows] - level > BRIGHTER_THAN_SURROUND) & colourless[rows]) | clipped[rows]
    side = max(1, round(np.sqrt(MIN_BLOB_AREA * mask.size)))
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (side, side)))
    return mask.astype(bool)


def sheen_mask(rgb: np.ndarray, lab: tuple = None) -> np.ndarray:
    """Boolean (h, w): True where the pixel is glare.

    Sheen is (a) clearly brighter than the paper level and nearly colourless, or (b) clipped
    (HSV V > 245 and S < 15) in a compact region. Clipped pixels spread like paper are the paper of a scan or
    a bright photo (clipped_paper): they take part in the paper level and are not sheen. Spots smaller than
    0.05 % of the image are removed by an opening.

    `lab`: the (lightness, chroma) of this photo, as lightness_and_chroma returns it; computed here when
    left out. Nothing in `lab` is changed."""
    lightness, chroma = lab if lab is not None else lightness_and_chroma(rgb)
    return sheen_from(lightness, chroma_summary(chroma), clipped_pixels(rgb))


def fuse_without_glare(stack: np.ndarray, valid: np.ndarray) -> tuple:
    """Mean of the valid samples without glare.

    stack: (n, h, w, 3) uint8, registered photos of the same sheet. valid: (n, h, w) bool, where a photo
    covers the sheet. Returns (fused uint8 (h, w, 3), glare_left bool (h, w)).

    A sample is glare if sheen_mask hits it or, with at least 3 valid samples, its L is more than 0.05 above
    the median of the stack at that pixel. Where every valid sample is glare, the fused pixel is the darkest
    valid sample and glare_left is True. Pixels no photo covers stay black and are not marked.

    OKLab is computed once per sample and handed on to the sheen search (sheen_from, the part of sheen_mask
    after the measuring). What is kept for all photos at once is L (float32) and the glare masks (packed to
    bits); the rest runs in strips of CHUNK_PIXELS."""
    n, h, w = stack.shape[:3]
    lightness = np.empty((n, h, w), np.float32)
    sheen = np.empty((n, h, (w + 7) // 8), np.uint8)      # the glare masks, packed 8 pixels to the byte
    for i in range(n):
        # outside its photo a sample is black (from warping); fill it with the mean of the photos that do
        # cover the pixel, or the black edge would pull the paper level down and fake sheen along it
        filled = np.empty((h, w, 3), np.uint8)
        for rows in strips(h, w):
            cover = np.maximum(valid[:, rows].sum(axis=0), 1)[..., None]
            covered_mean = (stack[:, rows] * valid[:, rows, :, None]).sum(axis=0, dtype=np.float32) / cover
            filled[rows] = np.where(valid[i, rows, :, None], stack[i, rows], covered_mean.round().astype(np.uint8))
        _, chroma = lightness_and_chroma(filled, lightness[i])
        clipped = clipped_pixels(filled)
        del filled                                        # as big as a photo: let go before the next step
        summary = chroma_summary(chroma)
        del chroma
        sheen[i] = np.packbits(sheen_from(lightness[i], summary, clipped), axis=1)
        del summary, clipped

    fused = np.zeros((h, w, 3), np.uint8)
    glare_left = np.zeros((h, w), bool)
    for rows in strips(h, w):
        samples, ok, light = stack[:, rows], valid[:, rows], lightness[:, rows]
        glare = np.unpackbits(sheen[:, rows], axis=2, count=w).astype(bool)
        count = ok.sum(axis=0)
        light_valid = np.where(ok, light, np.nan)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)   # "All-NaN slice": pixels no photo covers
            median = np.nanmedian(light_valid, axis=0)
        glare |= (light_valid - median > ABOVE_MEDIAN) & (count >= MIN_SAMPLES_FOR_MEDIAN)
        glare &= ok

        clean = ok & ~glare
        clean_count = clean.sum(axis=0)
        mean = (samples * clean[..., None]).sum(axis=0, dtype=np.float32) / np.maximum(clean_count, 1)[..., None]
        # nothing clean left: take the darkest valid sample (the least glare) and mark the pixel
        darkest = np.argmin(np.where(ok, light, np.inf), axis=0)
        fallback = np.take_along_axis(samples, darkest[None, ..., None], axis=0)[0]
        left = (clean_count == 0) & (count > 0)
        fused[rows] = np.where((clean_count > 0)[..., None], mean, np.where(left[..., None], fallback, 0)) \
            .round().clip(0, 255).astype(np.uint8)
        glare_left[rows] = left
    return fused, glare_left
