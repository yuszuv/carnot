#!/usr/bin/env python3
"""Dimensions from the rectified image: stroke widths, symbol sizes, distances — in mm.

You need a scale (px/mm). rectify.py gives it with --mm, or determine it here from two points of
known distance (scale bar, frame, grid):

    python3 measure.py image.png scale --points "120,940 860,942" --mm 50

    python3 measure.py image.png stroke --px-per-mm 12 --area x,y,w,h --color "#3c3a54" [--tolerance 0.12]
        → stroke width: median of 2 × distance transform on the skeleton of the colour mask.
          For dark lines use --darker-than 0.5 (OKLab L) instead of --color.

    python3 measure.py image.png blobs --px-per-mm 12 --area x,y,w,h --darker-than 0.45 [--min-mm 0.8]
        → point symbols: equivalent diameter, bounding box, roundness and position per blob.
          For a disc with a number inside, read the bounding box, not the area.

    python3 measure.py image.png distance --px-per-mm 12 --points "x1,y1 x2,y2"
        → distance in mm (dash length, gap, cap height, cell width …)

Accuracy rule of thumb: a photo at 8–12 px/mm measures strokes from ~0.15 mm at ±0.05 mm.
Finer lines (hairlines 0.1 mm) are 1 px wide in a photo — record 'hairline, < 0.15 mm' instead of
inventing a decimal. Blur widens strokes: with sharpness < 100 (inventory.py) read widths as an
upper bound. --json FILE appends every result with its arguments (the measurement log).

For a Ruby reader: references/reading-python.md explains the numpy idioms used here (arrays, boolean
masks, `[..., None]`, `@`).
"""
import argparse, json, os, sys
import numpy as np
import cv2
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from colorspace import srgb_to_oklab, hex_to_rgb  # noqa: E402


def mask(rgb: np.ndarray, args) -> np.ndarray:
    """Boolean mask of the symbol pixels: near --color, or darker than --darker-than (OKLab L)."""
    lab = srgb_to_oklab(rgb.reshape(-1, 3) / 255.0).reshape(rgb.shape)
    if args.color:
        return np.linalg.norm(lab - srgb_to_oklab(hex_to_rgb(args.color)), axis=-1) < args.tolerance
    return lab[..., 0] < args.darker_than


def crop(rgb: np.ndarray, area: str):
    if not area:
        return rgb, 0, 0
    x, y, w, h = (int(v) for v in area.split(","))
    return rgb[y:y + h, x:x + w], x, y


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("image")
    parser.add_argument("mode", choices=["scale", "stroke", "blobs", "distance"])
    parser.add_argument("--px-per-mm", type=float)
    parser.add_argument("--points")
    parser.add_argument("--mm", type=float)
    parser.add_argument("--area")
    parser.add_argument("--color")
    parser.add_argument("--tolerance", type=float, default=0.12)
    parser.add_argument("--darker-than", type=float, default=0.5)
    parser.add_argument("--min-mm", type=float, default=0.5)
    parser.add_argument("--json", help="append the result to this JSON log")
    args = parser.parse_args()
    rgb = np.asarray(Image.open(args.image).convert("RGB"))
    res = {"image": os.path.basename(args.image), "mode": args.mode}

    if args.mode in ("scale", "distance"):
        p = []
        for pair in args.points.split():           # "x,y x,y"
            x, y = pair.split(",")
            p.append([float(x), float(y)])
        d = float(np.hypot(p[1][0] - p[0][0], p[1][1] - p[0][1]))
        res["px"] = round(d, 1)
        if args.mode == "scale":
            res["px_per_mm"] = round(d / args.mm, 3)
            print(f"{d:.1f} px ≙ {args.mm} mm → {d / args.mm:.3f} px/mm")
        else:
            res["mm"] = round(d / args.px_per_mm, 3)
            print(f"{d:.1f} px = {d / args.px_per_mm:.2f} mm")
    elif args.mode == "stroke":
        from skimage.morphology import skeletonize
        part, _, _ = crop(rgb, args.area)
        m = cv2.morphologyEx(mask(part, args).astype(np.uint8), cv2.MORPH_OPEN, np.ones((2, 2), np.uint8)) > 0
        dt = cv2.distanceTransform(m.astype(np.uint8), cv2.DIST_L2, 5)
        w = 2 * dt[skeletonize(m)] - 1
        w = w[w > 0]
        if len(w) == 0:
            raise SystemExit("no stroke pixels — check colour/tolerance/area")
        q = np.percentile(w, [25, 50, 75])
        res.update({"width_px_q25_50_75": [round(float(v), 2) for v in q], "skeleton_px": int(len(w))})
        if args.px_per_mm:
            res["width_mm"] = round(float(q[1] / args.px_per_mm), 3)
            res["width_mm_q25_75"] = [round(float(q[0] / args.px_per_mm), 3), round(float(q[2] / args.px_per_mm), 3)]
        print(f"stroke width median {q[1]:.2f} px" + (f" = {q[1]/args.px_per_mm:.3f} mm (IQR {q[0]/args.px_per_mm:.3f}–{q[2]/args.px_per_mm:.3f})" if args.px_per_mm else ""))
    else:
        part, ox, oy = crop(rgb, args.area)
        m = mask(part, args).astype(np.uint8)
        n, lab, st, cen = cv2.connectedComponentsWithStats(m, 8)
        blobs = []
        for i in range(1, n):
            area = st[i, cv2.CC_STAT_AREA]
            d = 2 * np.sqrt(area / np.pi)
            bw, bh = int(st[i, 2]), int(st[i, 3])
            if args.px_per_mm and max(bw, bh) / args.px_per_mm < args.min_mm:
                continue
            cs, _ = cv2.findContours((lab == i).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
            per = cv2.arcLength(cs[0], True)
            blobs.append({"xy": [int(cen[i][0] + ox), int(cen[i][1] + oy)], "d_px": round(float(d), 1),
                          "bbox_px": [bw, bh], "roundness": round(float(4 * np.pi * area / (per * per)) if per else 0, 2),
                          "d_mm": round(float(d / args.px_per_mm), 2) if args.px_per_mm else None,
                          "bbox_mm": [round(bw / args.px_per_mm, 2), round(bh / args.px_per_mm, 2)] if args.px_per_mm else None})
        blobs.sort(key=lambda blob: max(blob["bbox_px"]), reverse=True)   # largest first
        res["blobs"] = blobs
        for f in blobs[:25]:
            print(f"@{f['xy']}  bbox {f['bbox_px']} px" + (f" = {f['bbox_mm'][0]}×{f['bbox_mm'][1]} mm" if f['bbox_mm'] else "")
                  + f"  Ø(area) {f['d_px']:.1f} px  roundness {f['roundness']}")
    if args.json:
        os.makedirs(os.path.dirname(os.path.abspath(args.json)), exist_ok=True)
        log = []
        if os.path.exists(args.json):
            with open(args.json) as f:
                log = json.load(f)
        used = {}
        for key, value in vars(args).items():        # the call's options, for the log
            if value is not None and key not in ("json", "image"):
                used[key] = value
        entry = dict(res)
        entry["args"] = used
        log.append(entry)
        with open(args.json, "w") as f:
            json.dump(log, f, indent=2, ensure_ascii=False)


if __name__ == "__main__":
    main()
