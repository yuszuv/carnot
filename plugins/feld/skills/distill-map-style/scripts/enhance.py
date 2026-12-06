#!/usr/bin/env python3
"""White balance and preparation — in two separate versions.

  measure.png   white balance only (+ optional illumination flattening). Colours are measured on
                this. No contrast, saturation or sharpening — each of those shifts colour values,
                and then you measure your own processing.
  view.png      additionally CLAHE on L, light denoising, unsharp mask. For looking, tracing and
                recognising symbols. Never sample colours from it.

    python3 enhance.py mosaic.png --out work/04-prepared \
        [--paper x,y,w,h] [--paper-target neutral|#f5efe0] [--flatten]

Paper reference: without --paper the paper is found automatically (brightest calm area, then
everything colour-close to it) and paper-mask.png is written — LOOK at it. If the mask sits on
courtyards, tint areas or the wall behind the sheet, set --paper by hand. Never pick paper by low
chroma: under tungsten light the paper is the yellow thing while a printing ink can look grey.

--paper-target sets what the paper becomes:
  neutral  (default) neutral offset white #f4f4f4 — colour AND brightness normalised.
           Right for modern prints on white paper. Without a white reference in the photo this is
           an ASSUMPTION and must be recorded as one.
  #rrggbb  pull the paper to this tone. Only with evidence (grey card, calibrated scan, literature).
--flatten  divides out large-scale brightness gradients (light fall-off, shadows) measured on paper.

Also writes balance.json with paper before/after and the per-channel factors — that belongs to the
evidence of every measured colour.

For a Ruby reader: references/reading-python.md explains the numpy idioms used here (arrays, boolean
masks, `[..., None]`, `@`).
"""
import argparse, json, os, sys
import numpy as np
import cv2
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from colorspace import srgb_to_oklab, oklab_to_hex, hex_to_rgb, _lin, _gamma  # noqa: E402


def calm(rgb: np.ndarray, sigma: float = 3, threshold: float = 6.0) -> np.ndarray:
    g = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.float32)
    grad = cv2.GaussianBlur(np.hypot(cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1)), (0, 0), sigma)
    return grad < threshold * 4


def paper_mask(rgb: np.ndarray) -> np.ndarray:
    lab = srgb_to_oklab(rgb.reshape(-1, 3) / 255.0).reshape(rgb.shape)
    L = lab[..., 0]
    unclipped = rgb.max(axis=-1) < 252
    m = calm(rgb) & unclipped & (L > np.quantile(L[unclipped], 0.97))
    if m.sum() < 0.002 * m.size:          # paper only as thin streets: drop the calmness test
        m = unclipped & (L > np.quantile(L[unclipped], 0.97))
    # stage 2: everything colour-close to that core (ΔE_OK < 0.05) — otherwise only the best-lit
    # paper counts as paper and the balance comes out too dark
    core = np.median(lab[m], axis=0)
    m2 = unclipped & (np.linalg.norm(lab - core, axis=-1) < 0.05)
    return m2 if m2.sum() > m.sum() else m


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
        x, y, w, h = (int(v) for v in args.paper.split(","))
        m = np.zeros(rgb.shape[:2], bool); m[y:y + h, x:x + w] = True
        source = f"area {args.paper}"
    else:
        m = paper_mask(rgb)
        source = f"automatic ({m.mean()*100:.1f} % of pixels) — check paper-mask.png"
        prev = (rgb * 0.35).astype(np.uint8); prev[m] = (255, 0, 0)
        Image.fromarray(prev).save(os.path.join(args.out, "paper-mask.png"))

    if args.flatten:
        Y = lin.mean(axis=2)
        k = 256 / max(Y.shape)
        Ys = cv2.resize(Y, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
        ms = cv2.resize(m.astype(np.float32), None, fx=k, fy=k, interpolation=cv2.INTER_AREA) > 0.5
        num = cv2.GaussianBlur(np.where(ms, Ys, 0).astype(np.float32), (0, 0), 12)
        den = cv2.GaussianBlur(ms.astype(np.float32), (0, 0), 12) + 1e-6
        field = cv2.resize(num / den, (Y.shape[1], Y.shape[0]), interpolation=cv2.INTER_CUBIC)
        field = np.clip(field / np.median(field[m]), 0.5, 1.5)
        lin = lin / field[..., None]

    pap_lin = np.median(lin[m], axis=0)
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
