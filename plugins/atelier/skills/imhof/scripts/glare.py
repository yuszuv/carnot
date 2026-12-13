"""Glare (sheen) on photos of laminated maps: find it, and fuse several photos without it.

Needs: Python 3, numpy, OpenCV.

A library for inventory.py and mosaic.py (no command line). The same folder as colorspace.py, imported the
same way.

  sheen_mask(rgb)                      True where a pixel shows sheen: brighter than the paper level and
                                       nearly colourless (a reflection of the lamp), or blown out to white.
  fuse_without_glare(stack, valid)     one image from several registered photos of the same sheet. Every
                                       sample that shows sheen is left out of the mean. Where all photos show
                                       sheen, the darkest sample is used and the pixel is marked in the second
                                       result — the colour there is NOT trustworthy and must be reported.

A reflection moves when the camera moves, so a spot is clean in at least one photo unless the photos were
taken from the same side of the lamp.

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
INK_KERNEL = 0.01               # of the long edge: closing kernel, just wider than ink lines and type
ENVELOPE_PX = 400               # long edge of the copy the paper level is measured on
MIN_BLOB_AREA = 0.0005          # of the image; smaller spots are dust, type, noise
ABOVE_MEDIAN = 0.05             # a sample this much brighter than the stack's median at that pixel is sheen
MIN_SAMPLES_FOR_MEDIAN = 3
CHUNK_PIXELS = 1_000_000        # OKLab is computed in pieces of this size: float64 × 3 channels is heavy on a 12 MP photo


def lightness_and_chroma(rgb: np.ndarray) -> tuple:
    """OKLab L and chroma of a uint8 photo, as float32 (h, w) each."""
    h, w = rgb.shape[:2]
    lightness = np.empty((h, w), np.float32)
    chroma = np.empty((h, w), np.float32)
    rows = max(1, CHUNK_PIXELS // w)
    for top in range(0, h, rows):
        lab = srgb_to_oklab(rgb[top:top + rows] / 255.0)
        lightness[top:top + rows] = lab[..., 0]
        chroma[top:top + rows] = np.hypot(lab[..., 1], lab[..., 2])
    return lightness, chroma


def odd(n: float, at_least: int = 1) -> int:
    n = max(at_least, round(n))
    return n if n % 2 else n + 1


def paper_level(lightness: np.ndarray) -> float:
    """The paper's OKLab L on this photo: what the sheet would show without a reflection.

    1. Envelope: a grey closing of L (max filter, then min filter) with a kernel just wider than ink lines and
       type (1 % of the long edge, at least 3 px). It fills dark ink with the paper around it, so light paper
       beside ink does not stand out from the ink's surroundings.
    2. Level: the median of the envelope over the whole photo. A reflection pulls a blur or a median over a
       small window up with it (inside a big reflection the local average is as bright as the reflection and
       only its rim stands out); the median over the whole photo moves only when the reflection covers about
       half of it. Measured on the synthetic sheets: a window of 25 % of the long edge found 0 % of a soft
       reflection with sigma 10 % of the long edge, 50 % found 3-60 %, 70 % up to 83 %, the whole photo 83-88 %.
       The price: a lighting gradient of more than about +-0.08 L across the sheet is read as sheen at its bright end.

    Done on a copy with a 400 px long edge: the result is a single number."""
    f = min(1.0, ENVELOPE_PX / max(lightness.shape))
    small = cv2.resize(lightness, None, fx=f, fy=f, interpolation=cv2.INTER_AREA)
    k = odd(INK_KERNEL * max(small.shape), 3)
    envelope = cv2.morphologyEx(small, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (k, k)))
    return float(np.median(envelope))


def sheen_mask(rgb: np.ndarray) -> np.ndarray:
    """Boolean (h, w): True where the pixel is glare.

    Sheen is (a) clearly brighter than the paper level and nearly colourless, or (b) clipped
    (HSV V > 245 and S < 15). Spots smaller than 0.05 % of the image are removed by an opening."""
    lightness, chroma = lightness_and_chroma(rgb)
    bright = (lightness - paper_level(lightness) > BRIGHTER_THAN_SURROUND) & (chroma < COLOURLESS_BELOW)
    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
    clipped = (hsv[..., 2] > CLIPPED_V) & (hsv[..., 1] < CLIPPED_S)
    mask = (bright | clipped).astype(np.uint8)
    side = max(1, round(np.sqrt(MIN_BLOB_AREA * mask.size)))
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (side, side)))
    return mask.astype(bool)


def fuse_without_glare(stack: np.ndarray, valid: np.ndarray) -> tuple:
    """Mean of the valid samples without glare.

    stack: (n, h, w, 3) uint8, registered photos of the same sheet. valid: (n, h, w) bool, where a photo
    covers the sheet. Returns (fused uint8 (h, w, 3), glare_left bool (h, w)).

    A sample is glare if sheen_mask hits it or, with at least 3 valid samples, its L is more than 0.05 above
    the median of the stack at that pixel. Where every valid sample is glare, the fused pixel is the darkest
    valid sample and glare_left is True. Pixels no photo covers stay black and are not marked."""
    n, h, w = stack.shape[:3]
    count = valid.sum(axis=0)
    # outside its photo a sample is black (from warping); fill it with the mean of the photos that do
    # cover the pixel, or the black edge would pull the paper level down and fake sheen along it
    cover = np.maximum(count, 1)[..., None]
    covered_mean = (stack * valid[..., None]).sum(axis=0) / cover
    lightness = np.empty((n, h, w), np.float32)
    glare = np.empty((n, h, w), bool)
    for i in range(n):
        filled = np.where(valid[i][..., None], stack[i], covered_mean).round().astype(np.uint8)
        lightness[i], _ = lightness_and_chroma(filled)
        glare[i] = sheen_mask(filled)
    lightness_valid = np.where(valid, lightness, np.nan)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)   # "All-NaN slice": pixels no photo covers
        median = np.nanmedian(lightness_valid, axis=0)
    glare |= (lightness_valid - median > ABOVE_MEDIAN) & (count >= MIN_SAMPLES_FOR_MEDIAN)
    glare &= valid

    clean = valid & ~glare
    clean_count = clean.sum(axis=0)
    mean = (stack * clean[..., None]).sum(axis=0) / np.maximum(clean_count, 1)[..., None]
    # nothing clean left: take the darkest valid sample (the least glare) and mark the pixel
    darkest = np.argmin(np.where(valid, lightness, np.inf), axis=0)
    fallback = np.take_along_axis(stack, darkest[None, ..., None], axis=0)[0]
    glare_left = (clean_count == 0) & (count > 0)
    fused = np.where((clean_count > 0)[..., None], mean, np.where(glare_left[..., None], fallback, 0))
    return fused.round().clip(0, 255).astype(np.uint8), glare_left
