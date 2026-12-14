#!/usr/bin/env python3
"""Measure the colour climate: clusters of area colours + named samples.

Needs: Python 3, numpy, Pillow, OpenCV ≥ 4.4, scikit-learn.

ALWAYS measure on measure.png (enhance.py), never on view.png.

    python3 colors.py measure.png --out work/05-colors [--k 10] [--area x,y,w,h …]
        [--sample "building=1180,820,6" …] [--core "title=x,y,w,h:chroma|dark" …] [--mask mask.png]

Clusters   k-means in OKLab on CALM pixels only (small local gradient) — area colours, not the edge
           pixels of type and lines (those are mixtures from anti-aliasing, halftone dots and blur).
           Clusters closer than ΔE_OK 0.025 are merged. Output: share, OKLCH, hex, spread, an
           example coordinate per cluster.
Samples    median in OKLab inside a circle (x,y,r) — for one particular symbol. This is the
           measurement that goes into the palette as 'measured: <source>, <object>'.
Cores      core colour of thin symbols and type: median of the most chromatic (default) or the
           darkest 8 % of the pixels inside a rectangle. A rectangle that reaches over the edge of the
           image is cut to it; one entirely outside ends the script with exit 2.

Tint series: if several clusters lie on the mixing line paper → solid of one hue, they are tints of
ONE ink. colors.py reports such families ('tint_series') with an estimated tint share. In the
palette that becomes one colour with steps, not n independent colours. A low-chroma cluster with a
different hue on that line (water, shadow) can be listed wrongly — check by eye.

Output: colors.json, swatches.png (fields by share, labelled with hex/OKLCH).

For a Ruby reader: references/reading-python.md explains the numpy idioms used here (arrays, boolean
masks, `[..., None]`, `@`).
"""
import argparse, json, os, sys
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from colorspace import srgb_to_oklab, oklab_to_oklch, oklab_to_hex  # noqa: E402


def calm(rgb: np.ndarray, sigma: float = 2.0, quantile: float = 0.45) -> np.ndarray:
    g = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.float32)
    grad = np.hypot(cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1))
    grad = cv2.dilate(cv2.GaussianBlur(grad, (0, 0), sigma), np.ones((5, 5), np.uint8))
    return grad < np.quantile(grad, quantile)


def kmeans(X: np.ndarray, k: int, seed: int = 0):
    from sklearn.cluster import KMeans
    km = KMeans(n_clusters=k, n_init=4, random_state=seed, max_iter=40).fit(X)
    return km.cluster_centers_, km.labels_


def merge(centres, labels: np.ndarray, X: np.ndarray, limit: float):
    centres, lab = list(centres), labels.copy()
    while True:
        best = None
        for i in range(len(centres)):
            for j in range(i + 1, len(centres)):
                d = np.linalg.norm(np.asarray(centres[i]) - np.asarray(centres[j]))
                if d < limit and (best is None or d < best[0]):
                    best = (d, i, j)
        if not best:
            return np.array(centres), lab
        _, i, j = best
        lab[lab == j] = i
        lab[lab > j] -= 1
        centres.pop(j)
        centres[i] = X[lab == i].mean(axis=0)


def tint_series(cl: list, paper: np.ndarray) -> list:
    fam = []
    chromatic = [c for c in cl if c["oklch"][1] > 0.015]
    for c in sorted(chromatic, key=lambda c: c["oklab"][0]):
        for f in fam:
            v = np.array(f["solid"]) - paper
            w = np.array(c["oklab"]) - paper
            t = float(np.dot(w, v) / np.dot(v, v))
            if 0.05 < t < 1.05 and float(np.linalg.norm(w - t * v)) < 0.02:
                f["steps"].append({"id": c["id"], "tint": round(t, 2), "hex": c["hex"]})
                break
        else:
            fam.append({"solid_id": c["id"], "solid": c["oklab"], "solid_hex": c["hex"],
                        "steps": [{"id": c["id"], "tint": 1.0, "hex": c["hex"]}]})
    return [f for f in fam if len(f["steps"]) > 1]


def clip_core(spec: str, width: int, height: int) -> tuple:
    """`name=x,y,w,h[:chroma|:dark]` as (name, mode, (x, y, w, h)), the rectangle cut to the image.
    Exit 2 with `core '<name>' lies outside the image` when nothing of it is left."""
    name, rest = spec.split("=")
    mode = "chroma"
    if ":" in rest:
        rest, mode = rest.split(":")
    x, y, w, h = (int(v) for v in rest.split(","))
    left, top, right, bottom = max(x, 0), max(y, 0), min(x + w, width), min(y + h, height)
    if right <= left or bottom <= top:
        print(f"colors.py: core '{name}' lies outside the image", file=sys.stderr)
        sys.exit(2)
    return name, mode, (left, top, right - left, bottom - top)


def lch_list(lab) -> list:
    lch = oklab_to_oklch(lab)
    return [round(float(lch[0]), 3), round(float(lch[1]), 3), round(float(lch[2]), 1)]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("image")
    parser.add_argument("--out", required=True)
    parser.add_argument("--k", type=int, default=10)
    parser.add_argument("--area", action="append", help="x,y,w,h — cluster only here (repeatable)")
    parser.add_argument("--mask", help="PNG, white = evaluate")
    parser.add_argument("--sample", action="append", default=[], help='"name=x,y,r"')
    parser.add_argument("--core", action="append", default=[], help='"name=x,y,w,h[:chroma|:dark]"')
    parser.add_argument("--quantile", type=float, default=0.45, help="share of calmest pixels (default 0.45)")
    parser.add_argument("--max-pixels", type=int, default=250000)
    args = parser.parse_args()
    os.makedirs(args.out, exist_ok=True)
    rgb = np.asarray(Image.open(args.image).convert("RGB"))
    H, W = rgb.shape[:2]
    cores = [clip_core(p, W, H) for p in args.core]          # before the clustering: a bad core stops early
    m = calm(rgb, quantile=args.quantile)
    if args.area:
        b = np.zeros_like(m)
        for s in args.area:
            x, y, w, h = (int(v) for v in s.split(","))
            b[y:y + h, x:x + w] = True
        m &= b
    if args.mask:
        m &= np.asarray(Image.open(args.mask).convert("L").resize((W, H))) > 127
    ys, xs = np.nonzero(m)
    if len(xs) > args.max_pixels:
        sel = np.random.default_rng(0).choice(len(xs), args.max_pixels, replace=False)
        ys, xs = ys[sel], xs[sel]
    X = srgb_to_oklab(rgb[ys, xs] / 255.0)
    centres, labels = merge(*kmeans(X, args.k), X, 0.025)
    cl = []
    for i in range(len(centres)):
        sel = labels == i
        pts = X[sel]
        med = np.median(pts, axis=0)
        near = np.argmin(np.linalg.norm(pts - med, axis=1))
        cl.append({"id": i, "share": round(float(sel.mean()), 4), "oklab": [round(float(v), 4) for v in med],
                   "oklch": lch_list(med), "hex": oklab_to_hex(med), "spread": round(float(np.linalg.norm(pts.std(axis=0))), 4),
                   "example_xy": [int(xs[sel][near]), int(ys[sel][near])]})
    cl.sort(key=lambda c: c["share"], reverse=True)
    # paper cluster: bright and nearly neutral (lightness minus three times chroma is highest)
    paper_cluster = max(cl, key=lambda c: c["oklab"][0] - 3 * c["oklch"][1])
    paper = np.array(paper_cluster["oklab"])
    samples = []
    for p in args.sample:
        name, xyr = p.split("=")
        x, y, r = (int(v) for v in xyr.split(","))
        rows, cols = np.ogrid[:H, :W]                                  # row and column indices
        inside = (cols - x) ** 2 + (rows - y) ** 2 <= r * r            # boolean mask of the circle
        px = srgb_to_oklab(rgb[inside] / 255.0)
        med = np.median(px, axis=0)
        samples.append({"name": name, "kind": "sample", "xy_r": [x, y, r], "hex": oklab_to_hex(med), "oklch": lch_list(med),
                        "spread": round(float(np.linalg.norm(px.std(axis=0))), 4), "n": int(len(px))})
    for name, mode, (x, y, w, h) in cores:
        px = srgb_to_oklab(rgb[y:y + h, x:x + w].reshape(-1, 3) / 255.0)
        key = np.hypot(px[:, 1], px[:, 2]) if mode == "chroma" else -px[:, 0]
        px = px[key >= np.quantile(key, 0.92)]
        med = np.median(px, axis=0)
        samples.append({"name": name, "kind": f"core:{mode}", "xywh": [x, y, w, h], "hex": oklab_to_hex(med), "oklch": lch_list(med),
                        "spread": round(float(np.linalg.norm(px.std(axis=0))), 4), "n": int(len(px))})
    res = {"source": os.path.basename(args.image), "evaluated_pixels": int(len(xs)), "clusters": cl,
           "tint_series": tint_series(cl, paper), "samples": samples, "paper_cluster_hex": oklab_to_hex(paper)}
    with open(os.path.join(args.out, "colors.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, indent=2, ensure_ascii=False)
    try:
        font = ImageFont.truetype("DejaVuSans.ttf", 14)
    except OSError:
        font = ImageFont.load_default()
    fields = []
    for c in cl:
        fields.append((f"C{c['id']} {c['share'] * 100:.1f} %", c))
    for s in samples:
        fields.append((s["name"], s))
    sheet = Image.new("RGB", (900, 44 * len(fields) + 10), "white")
    d = ImageDraw.Draw(sheet)
    for n, (title, c) in enumerate(fields):
        y = 5 + 44 * n
        d.rectangle([5, y, 125, y + 38], fill=c["hex"], outline="#888")
        L, C, h = c["oklch"]
        d.text((135, y + 2), f"{title}   {c['hex']}", fill="black", font=font)
        d.text((135, y + 20), f"oklch({L:.3f} {C:.3f} {h:.1f})  spread {c['spread']}", fill="#444", font=font)
    sheet.save(os.path.join(args.out, "swatches.png"))
    for c in cl:
        print(f"C{c['id']:<2} {c['share']*100:5.1f} %  {c['hex']}  oklch({c['oklch'][0]:.3f} {c['oklch'][1]:.3f} {c['oklch'][2]:5.1f})  @ {c['example_xy']}")
    for f in res["tint_series"]:
        print("tint series:", f["solid_hex"], "→", ", ".join(f"{s['hex']} ({s['tint']:.2f})" for s in f["steps"]))
    for s in samples:
        print(f"{s['kind']:12s} {s['name']:20s} {s['hex']}  oklch({s['oklch'][0]:.3f} {s['oklch'][1]:.3f} {s['oklch'][2]:5.1f})  spread {s['spread']}")
    print("→ colors.json, swatches.png")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # a Windows pipe defaults to cp1252, which has no "→"
    main()
