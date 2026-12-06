#!/usr/bin/env python3
"""White balance and preparation — in two separate versions.

  measure.png   white balance only (+ optional illumination flattening). Colours are measured on
                this. No contrast, saturation or sharpening — each of those shifts colour values,
                and then you measure your own processing.
  view.png      additionally CLAHE on L, light denoising, unsharp mask. For looking, tracing and
                recognising symbols. Never sample colours from it.

    python3 enhance.py mosaic.png --out work/04-prepared \
        [--paper x,y,w,h] [--paper-target neutral|#f5efe0] [--flatten]

Paper reference: without --paper the paper is found automatically and paper-mask.png is written —
LOOK at it. The core is the brightest calm area (ink only darkens paper; clipped white counts, in a
clean scan that is the paper), with a mild penalty for colour so that a pale fill lying in brighter
light than the paper loses. From the core the mask grows to everything of the paper's colour that is
as bright as the paper beside it, so unevenly lit paper stays paper and a flat tint stays out.
Chroma never picks the paper on its own: under tungsten light the paper is the yellow thing while a
printing ink can look grey. If the mask sits on courtyards, tint areas or the wall behind the sheet,
set --paper by hand. If the best candidate is too dark or too colourful to be paper (L < 0.6 or
OKLCH chroma > 0.08), enhance.py writes paper-mask.png, stops with exit code 2 and asks for --paper.

--paper-target sets what the paper becomes:
  neutral  (default) neutral offset white #f4f4f4 — colour AND brightness normalised.
           Right for modern prints on white paper. Without a white reference in the photo this is
           an ASSUMPTION and must be recorded as one.
  #rrggbb  pull the paper to this tone. Only with evidence (grey card, calibrated scan, literature).
--flatten  divides out large-scale brightness gradients (light fall-off, shadows) measured on paper.
           Far from any paper (inside a large fill) the light of the nearest paper is carried over.

Also writes balance.json with paper before/after and the per-channel factors — that belongs to the
evidence of every measured colour.

For a Ruby reader: references/reading-python.md explains the numpy idioms used here (arrays, boolean
masks, `[..., None]`, `@`).
"""
import argparse, json, os, sys
from typing import NoReturn
import numpy as np
import cv2
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from colorspace import srgb_to_oklab, oklab_to_oklch, oklab_to_hex, hex_to_rgb, _lin, _gamma  # noqa: E402


CHROMA_PENALTY = 1.0      # core score = L - chroma: brightness first, a clearly coloured area loses
GROW_DELTA_E = 0.035      # growth: ΔE_OK to the paper beside a pixel, relative to that paper's L
MAX_PAPER_CHROMA = 0.08   # a paper more colourful or darker than this is not paper
MIN_PAPER_L = 0.6
NO_PAPER = "no paper found — set --paper x,y,w,h"


def fail(message: str) -> NoReturn:
    print(f"enhance.py: {message}", file=sys.stderr)
    sys.exit(2)


def calm(rgb: np.ndarray, sigma: float = 3, threshold: float = 6.0) -> np.ndarray:
    g = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.float32)
    grad = cv2.GaussianBlur(np.hypot(cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1)), (0, 0), sigma)
    return grad < threshold * 4


def _paper_level(L: np.ndarray, m: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """The paper's brightness near every pixel: mean L of the mask pixels around it (Gaussian,
    computed at 256 px). Returns (level, known); known is False where no mask pixel is near."""
    h, w = L.shape
    k = min(1.0, 256 / max(h, w))
    small = lambda a: cv2.resize(a.astype(np.float32), None, fx=k, fy=k, interpolation=cv2.INTER_AREA)  # noqa: E731
    big = lambda a: cv2.resize(a, (w, h), interpolation=cv2.INTER_LINEAR)  # noqa: E731
    num = cv2.GaussianBlur(small(np.where(m, L, 0)), (97, 97), 8)   # kernel out to 6 sigma
    den = cv2.GaussianBlur(small(m), (97, 97), 8)
    return big(num / np.maximum(den, 1e-12)), big((den > 1e-6).astype(np.float32)) > 0.5


def paper_mask(rgb: np.ndarray) -> np.ndarray:
    # selection runs on a lightly smoothed copy: sensor and JPEG noise would otherwise read as
    # chroma and decide which pixels count as the brightest
    smooth = cv2.GaussianBlur(rgb.astype(np.float32), (0, 0), 1.0)
    L, a, b = srgb_to_oklab(smooth.reshape(-1, 3) / 255.0).astype(np.float32).T.reshape(3, *rgb.shape[:2])
    # stage 1, the core: the brightest calm pixels, with a mild penalty for colour (see the header).
    # Clipped pixels (255) are not excluded: in a clean scan they are the paper.
    score = L - CHROMA_PENALTY * np.hypot(a, b)
    quiet = calm(rgb)
    m = score >= np.quantile(score, 0.97)
    if quiet.sum() >= 0.002 * quiet.size:
        m_quiet = quiet & (score >= np.quantile(score[quiet], 0.97))
        # unless the calm areas are all clearly darker (paper only as thin streets between fills)
        if np.median(score[m_quiet]) > np.median(score[m]) - 0.05:
            m = m_quiet
    # stage 2: grow to everything of the paper's colour under the local light. Brightness is
    # compared with the paper next to a pixel, not with the core, and each round the mask spreads a
    # bit further: paper in the dim corner of a side-lit photo still counts, while a flat tint stays
    # out, because at its edge it is darker than the paper beside it.
    for _round in range(30):
        level, known = _paper_level(L, m)
        idx = np.flatnonzero(m)[::max(1, int(m.sum()) // 200000)]
        unit = np.maximum(L.flat[idx], 1e-3)
        ca, cb = np.median(a.flat[idx] / unit), np.median(b.flat[idx] / unit)   # a, b per unit L
        # brighter than the paper beside it is no reason to leave the mask: ink only darkens. This
        # also keeps clipped paper (glare) in the mask while the level sinks to the paper around it.
        d2 = np.minimum(L - level, 0) ** 2 + (a - ca * level) ** 2 + (b - cb * level) ** 2
        grown = known & (d2 < (GROW_DELTA_E * np.maximum(level, 0.05)) ** 2)
        if grown.sum() <= m.sum():
            break
        m = grown
    return m


def light_field(Y: np.ndarray, m: np.ndarray) -> np.ndarray:
    """Large-scale brightness of the paper over the whole image (linear luminance Y, paper mask m),
    scaled so that the median over the paper is 1. Computed at 256 px."""
    h, w = Y.shape
    k = 256 / max(h, w)
    Ys = cv2.resize(Y.astype(np.float32), None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
    cover = cv2.resize(m.astype(np.float32), None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
    ms = cover > 0.5 if (cover > 0.5).any() else cover > 0   # paper only as thin streets
    if not ms.any():
        return np.ones_like(Y)
    num = cv2.GaussianBlur(np.where(ms, Ys, 0), (0, 0), 12)
    den = cv2.GaussianBlur(ms.astype(np.float32), (0, 0), 12)
    near = num / np.maximum(den, 1e-12)
    # beyond the Gaussian's reach (den is 0 there, the kernel ends at 4 sigma) carry over the
    # nearest paper's brightness instead of a field of 0
    _dist, labels = cv2.distanceTransformWithLabels((~ms).astype(np.uint8), cv2.DIST_L2, 5,
                                                    labelType=cv2.DIST_LABEL_PIXEL)
    nearest = np.zeros(labels.max() + 1, np.float32)
    nearest[labels[ms]] = Ys[ms]
    far = cv2.GaussianBlur(nearest[labels], (0, 0), 12)
    field = cv2.resize(np.where(den > 0, near, far), (w, h), interpolation=cv2.INTER_CUBIC)
    median = float(np.median(field[m]))
    return field / median if median > 0 else np.ones_like(Y)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("image")
    parser.add_argument("--out", required=True)
    parser.add_argument("--paper", help="x,y,w,h of a clean paper area")
    parser.add_argument("--paper-target", default="neutral")
    parser.add_argument("--flatten", action="store_true")
    args = parser.parse_args()
    os.makedirs(args.out, exist_ok=True)
    rgb = np.asarray(Image.open(args.image).convert("RGB"))
    lin = _lin(rgb / 255.0)

    if args.paper:
        try:
            x, y, w, h = (int(v) for v in args.paper.split(","))
        except ValueError:
            parser.error("--paper takes x,y,w,h in pixels, e.g. --paper 120,80,40,30")
        if min(x, y) < 0 or min(w, h) <= 0:
            parser.error("--paper x,y,w,h needs x, y >= 0 and w, h > 0")
        m = np.zeros(rgb.shape[:2], bool); m[y:y + h, x:x + w] = True
        if not m.any():
            fail(f"--paper {args.paper} lies outside the image ({rgb.shape[1]} x {rgb.shape[0]} px)")
        source = f"area {args.paper}"
    else:
        m = paper_mask(rgb)
        source = f"automatic ({m.mean()*100:.1f} % of pixels) — check paper-mask.png"
        prev = (rgb * 0.35).astype(np.uint8); prev[m] = (255, 0, 0)
        Image.fromarray(prev).save(os.path.join(args.out, "paper-mask.png"))
        if not m.any():
            fail(NO_PAPER)
        L, C, _h = oklab_to_oklch(srgb_to_oklab(np.median(rgb[m], axis=0) / 255.0))
        if C > MAX_PAPER_CHROMA or L < MIN_PAPER_L:
            fail(f"{NO_PAPER} (the best candidate, see paper-mask.png, has L {L:.2f} and chroma "
                 f"{C:.3f}; paper needs L >= {MIN_PAPER_L} and chroma <= {MAX_PAPER_CHROMA})")

    if args.flatten:
        field = light_field(lin.mean(axis=2), m)
        clipped = float(((field < 0.5) | (field > 1.5)).mean())
        if clipped > 0.001:
            print(f"warning: the light field leaves 0.5–1.5 on {clipped * 100:.1f} % of the image and is "
                  "clipped there — check measure.png", file=sys.stderr)
        lin = lin / np.clip(field, 0.5, 1.5)[..., None]

    pap_lin = np.median(lin[m], axis=0)
    if not np.all(pap_lin > 1e-4):   # a black channel would divide by zero
        fail(f"the paper reference {oklab_to_hex(srgb_to_oklab(_gamma(pap_lin)))} has no light in one "
             "channel — set --paper x,y,w,h on clean paper")
    target_lin = _lin(np.array([0.957, 0.957, 0.957])) if args.paper_target == "neutral" else _lin(hex_to_rgb(args.paper_target))
    f = target_lin / pap_lin
    meas = (_gamma(lin * f) * 255).round().astype(np.uint8)
    Image.fromarray(meas).save(os.path.join(args.out, "measure.png"))

    lab = cv2.cvtColor(meas, cv2.COLOR_RGB2LAB)
    lab[..., 0] = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(16, 16)).apply(lab[..., 0])
    view = cv2.fastNlMeansDenoisingColored(cv2.cvtColor(lab, cv2.COLOR_LAB2RGB), None, 4, 4, 7, 21)
    view = cv2.addWeighted(view, 1.6, cv2.GaussianBlur(view, (0, 0), 1.2), -0.6, 0)
    Image.fromarray(view).save(os.path.join(args.out, "view.png"))

    info = {"source": os.path.basename(args.image), "paper_source": source,
            "paper_before_hex": oklab_to_hex(srgb_to_oklab(_gamma(pap_lin))),
            "paper_after_hex": oklab_to_hex(srgb_to_oklab(_gamma(pap_lin * f))),
            "paper_target": args.paper_target, "channel_factors_linear": [round(float(v), 4) for v in f],
            "flatten": args.flatten,
            "evidence_note": ("colours from measure.png are 'measured, white-balanced to paper=" + args.paper_target +
                              "'. With 'neutral' and no white reference this is an assumption about the paper.")}
    with open(os.path.join(args.out, "balance.json"), "w") as fh:
        json.dump(info, fh, indent=2, ensure_ascii=False)
    print(f"paper {info['paper_before_hex']} → {info['paper_after_hex']}  factors {info['channel_factors_linear']}")
    print("→ measure.png, view.png, balance.json" + ("" if args.paper else ", paper-mask.png"))


if __name__ == "__main__":
    main()
