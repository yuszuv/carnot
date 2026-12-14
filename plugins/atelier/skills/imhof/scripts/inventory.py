#!/usr/bin/env python3
"""Inventory of source photos/scans: sharpness, glare, colour cast, resolution.

Needs: Python 3, numpy, Pillow, OpenCV ≥ 4.4.

Writes inventory.json and a contact sheet (contact-sheet.jpg) with the figures per image, so you can
decide before any processing which image is good for what.

    python3 inventory.py IMAGE [IMAGE …] --out WORKDIR/01-inventory

Figures (rules of thumb, normalised to a 1600 px long edge):
  sharpness     variance of the Laplacian. < 60 blurred, 60–200 usable, > 200 sharp.
  glare_share   share of near-white, unsaturated, clipped pixels (reflections, flash; or the paper of a scan).
  sheen_share   share of pixels that show sheen (glare.py): brighter than the paper level and nearly
                colourless, or clipped in a compact region. Catches the soft reflections glare_share misses.
                Clipped pixels spread like paper (a scan, a bright photo) are the paper, not sheen.
  glare_advice  from sheen_share + glare_share ≥ 0.5 %: what to do about it; otherwise null. glare_share
                does not count when its pixels are spread like paper (glare.clipped_paper).
  cast_ab       mean OKLab (a, b) of the brightest pixels (≈ paper).
                b > 0.015 = warm/yellow (tungsten), b < -0.015 = blue, |a| > 0.01 = green/magenta.
  paper_hex     their mean — the photographed paper tone, not the true one.

For a Ruby reader: references/reading-python.md explains the numpy idioms used here (arrays, boolean
masks, `[..., None]`, `@`).
"""
import argparse, json, os, sys
import numpy as np
import cv2
from PIL import Image, ImageOps, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from colorspace import srgb_to_oklab, oklab_to_hex  # noqa: E402
from glare import clipped_paper, sheen_mask  # noqa: E402


GLARE_ADVICE_FROM = 0.005
GLARE_ADVICE = "more photos from other angles (glare moves), polariser, light from the side"


def load(path: str) -> np.ndarray:
    return np.asarray(ImageOps.exif_transpose(Image.open(path)).convert("RGB"))


def figures(rgb: np.ndarray) -> dict:
    h, w = rgb.shape[:2]
    s = 1600 / max(h, w)
    small = cv2.resize(rgb, (int(w * s), int(h * s)), interpolation=cv2.INTER_AREA)
    grey = cv2.cvtColor(small, cv2.COLOR_RGB2GRAY)
    sharpness = float(cv2.Laplacian(grey, cv2.CV_64F).var())
    hsv = cv2.cvtColor(small, cv2.COLOR_RGB2HSV)
    glare = (hsv[..., 2] > 250) & (hsv[..., 1] < 12)
    glare_share = float(glare.mean())
    counted = 0.0 if clipped_paper(glare) else glare_share      # clipped paper of a scan is not glare
    sheen_share = float(sheen_mask(small).mean())
    lab = srgb_to_oklab(small.reshape(-1, 3) / 255.0)
    # brightest pixels ≈ paper. Do NOT pick by low chroma: under a strong cast the paper is the
    # colourful thing (yellow) while a printing ink can look neutral grey.
    cand = lab[:, 0] > np.quantile(lab[:, 0], 0.90)
    pap = lab[cand].mean(axis=0)
    return {
        "size_px": [int(w), int(h)],
        "megapixels": round(w * h / 1e6, 1),
        "sharpness": round(sharpness, 1),
        "sharpness_verdict": "blurred" if sharpness < 60 else ("usable" if sharpness < 200 else "sharp"),
        "glare_share": round(glare_share, 4),
        "sheen_share": round(sheen_share, 4),
        "glare_advice": GLARE_ADVICE if sheen_share + counted >= GLARE_ADVICE_FROM else None,
        "cast_ab": [round(float(pap[1]), 4), round(float(pap[2]), 4)],
        "cast_verdict": cast_text(pap[1], pap[2]),
        "paper_hex": oklab_to_hex(pap),
    }


def cast_text(a: float, b: float) -> str:
    t = []
    if b > 0.015: t.append("warm/yellow")
    if b < -0.015: t.append("cool/blue")
    if a > 0.01: t.append("magenta")
    if a < -0.01: t.append("green")
    return ", ".join(t) or "neutral"


def contact_sheet(entries: list, target: str, tile: int = 520) -> None:
    try:
        font = ImageFont.truetype("DejaVuSans.ttf", 15)
    except OSError:
        font = ImageFont.load_default()
    n = len(entries)
    cols = min(4, n)
    rows = (n + cols - 1) // cols
    sheet = Image.new("RGB", (cols * tile, rows * (tile + 70)), "white")
    d = ImageDraw.Draw(sheet)
    for i, (path, k) in enumerate(entries):
        im = Image.fromarray(load(path))
        im.thumbnail((tile - 10, tile - 10))
        x, y = (i % cols) * tile, (i // cols) * (tile + 70)
        sheet.paste(im, (x + 5, y + 5))
        t = (f"{i+1}: {os.path.basename(path)}\n{k['size_px'][0]}×{k['size_px'][1]}  sharpness {k['sharpness']:.0f} ({k['sharpness_verdict']})\n"
             f"cast: {k['cast_verdict']}  glare {k['glare_share']*100:.1f} %  sheen {k['sheen_share']*100:.1f} %")
        d.multiline_text((x + 6, y + tile - 2), t, fill="black", font=font, spacing=2)
    sheet.save(target, quality=88)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("images", nargs="+")
    parser.add_argument("--out", required=True, help="folder for inventory.json and contact-sheet.jpg")
    args = parser.parse_args()
    os.makedirs(args.out, exist_ok=True)
    entries = []
    for p in args.images:
        k = figures(load(p))
        entries.append((p, k))
        print(f"{os.path.basename(p):40s} {k['size_px'][0]:>5}×{k['size_px'][1]:<5} "
              f"sharpness {k['sharpness']:7.1f} {k['sharpness_verdict']:8s} cast {k['cast_verdict']:16s} "
              f"glare {k['glare_share']*100:5.2f} %  sheen {k['sheen_share']*100:5.2f} %  paper {k['paper_hex']}")
        if k["glare_advice"]:
            print(f"{'':40s} ↳ glare: {k['glare_advice']}")
    with open(os.path.join(args.out, "inventory.json"), "w", encoding="utf-8") as f:
        json.dump({os.path.basename(p): k for p, k in entries}, f, indent=2, ensure_ascii=False)
    contact_sheet(entries, os.path.join(args.out, "contact-sheet.jpg"))
    print("→", os.path.join(args.out, "inventory.json"), "and contact-sheet.jpg")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # a Windows pipe defaults to cp1252, which has no "→"
    main()
