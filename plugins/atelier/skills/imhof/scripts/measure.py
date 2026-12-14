#!/usr/bin/env python3
"""Dimensions from the rectified image: stroke widths, symbol sizes, distances — in mm.

Needs: Python 3, numpy, Pillow, OpenCV ≥ 4.4 (stroke: + scikit-image).

You need a scale (px/mm). rectify.py gives it with --mm, or determine it here from two points of
known distance (scale bar, frame, grid):

    python3 measure.py image.png scale --points "120,940 860,942" --mm 50

    python3 measure.py image.png stroke --px-per-mm 12 --area x,y,w,h --color "#3c3a54" [--tolerance 0.12]
    python3 measure.py image.png stroke --px-per-mm 12 --area x,y,w,h --darker-than 0.5 --ink "#3c3a54"
        → stroke width: median of the ink cross-sections along the centre line of the colour mask
          (anti-aliased edge pixels count with their ink share; each side against its own paper or
          area fill, stopping before a neighbouring line). For dark lines use --darker-than 0.5
          (OKLab L) instead of --color. The ink reference is --ink, else --color, else the colour on
          the centre line — which blur lightens on thin strokes: then the JSON says
          "width_is_upper_bound": true. Pass the palette colour as --ink whenever it is known.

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
from colorspace import srgb_to_oklab, hex_to_rgb, rgb_to_hex  # noqa: E402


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


MIN_SPECK_PX = 4     # smaller mask components are noise, not strokes
FRINGE_PX = 3        # how far anti-aliasing / blur reaches beyond the mask edge
NEIGHBOUR_DROP = 0.15  # a profile that turns back towards the ink by this share of paper–ink has hit a neighbour
PLATEAU = 0.03       # samples within this share of a side's rise (centre → lightest point) form its background
THIN_PX = 6          # below this, a centre line lightened by blur makes the width noticeably too large
CHUNK, CHUNK_STEPS = 2048, 200_000   # profiles and samples per batch (bounds memory for thick areas)


def drop_specks(m: np.ndarray) -> np.ndarray:
    """The mask without components smaller than MIN_SPECK_PX (keeps 1-px hairlines, unlike an opening)."""
    n, lab, st, _ = cv2.connectedComponentsWithStats(m.astype(np.uint8), 8)
    keep = np.zeros(n, bool)
    keep[1:] = st[1:, cv2.CC_STAT_AREA] >= MIN_SPECK_PX
    return keep[lab]


def centre_ink(rgb: np.ndarray, m: np.ndarray) -> np.ndarray:
    """Median colour on the centre line of the mask: the ink, unless blur has lightened thin lines."""
    from skimage.morphology import skeletonize
    return np.median(rgb.reshape(*m.shape, -1)[skeletonize(m)].astype(np.float64), axis=0)


def paper_around(img: np.ndarray, m: np.ndarray) -> np.ndarray:
    """Median colour of a ring just outside the anti-aliased fringe of the mask."""
    outside = cv2.distanceTransform((~m).astype(np.uint8), cv2.DIST_L2, 5)
    ring = (outside > FRINGE_PX) & (outside <= FRINGE_PX + 3)
    if not ring.any():
        ring = ~m
    return np.median(img[ring], axis=0) if ring.any() else np.zeros(img.shape[-1])


def sample(img: np.ndarray, x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Bilinear interpolation of img (H, W, C) at float positions (pixel centres at integers, 0 outside)."""
    pad = np.pad(img, ((1, 1), (1, 1), (0, 0)))
    x, y = np.clip(x + 1, 0, pad.shape[1] - 1.001), np.clip(y + 1, 0, pad.shape[0] - 1.001)
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = (x - x0)[..., None], (y - y0)[..., None]
    return ((pad[y0, x0] * (1 - fx) + pad[y0, x0 + 1] * fx) * (1 - fy)
            + (pad[y0 + 1, x0] * (1 - fx) + pad[y0 + 1, x0 + 1] * fx) * fy)


def half_profile(colours: np.ndarray, ink: np.ndarray, paper: np.ndarray, valid: np.ndarray) -> np.ndarray:
    """Ink share along one half of the cross-sections, from the centre line outwards.

    colours (n, K, C) are the samples, valid (n, K) the steps within reach. Progress outwards is the
    signed position on the ink→paper axis (0 = ink, 1 = paper): it rises through the stroke edge even
    where the core is darker than the ink reference (sharpening, a light palette centroid). Where it
    falls back by NEIGHBOUR_DROP, a neighbouring line begins. The background of this side is the mean
    colour of its plateau before that point — paper, or the area fill the line borders. Each step up
    to the plateau's end is unmixed between that background and the ink, capped at 1.
    """
    axis = paper - ink
    pos = np.einsum("nkc,c->nk", colours - ink, axis) / max(float(axis @ axis), 1e-9)
    pos = np.where(valid, pos, -np.inf)
    turned = (pos < np.maximum.accumulate(pos, axis=1) - NEIGHBOUR_DROP) | ~valid
    stop = np.where(turned.any(axis=1), turned.argmax(axis=1), pos.shape[1])
    steps = np.arange(pos.shape[1])[None, :]
    before = steps < stop[:, None]
    top = np.where(before, pos, -np.inf).max(axis=1)
    plateau = before & (pos >= top[:, None] - PLATEAU * (top - pos[:, 0])[:, None])
    end = pos.shape[1] - 1 - plateau[:, ::-1].argmax(axis=1)            # last plateau step
    bg = (colours * plateau[..., None]).sum(1) / plateau.sum(1)[:, None]
    span = ink - bg
    norm = (span * span).sum(-1)
    share = np.einsum("nkc,nc->nk", colours - bg[:, None], span) / np.maximum(norm, 1e-9)[:, None]
    share = np.where(steps <= end[:, None], np.minimum(share, 1.0), 0.0)
    return np.where(norm[:, None] > 1e-9, share, np.nan)


def stroke_width_px(m: np.ndarray, rgb: np.ndarray = None, ink=None) -> np.ndarray:
    """Stroke widths in px, one per centre-line pixel of the bool mask m.

    Each width is the integral of the ink share across the stroke, along the local normal through
    the centre-line pixel; each side is unmixed against its own background (paper or the bordering
    fill) and ends where a neighbouring line begins. A sharp line of w px integrates to w whether w
    is even or odd; anti-aliased edge pixels add their fraction, so widths are sub-pixel.
    rgb: the image (without it the mask itself is measured); ink: the stroke colour as 0–255 RGB
    (default: the median colour on the centre line).
    """
    from skimage.morphology import skeletonize
    m = drop_specks(m)
    skel = skeletonize(m)
    if not skel.any():
        return np.zeros(0)
    if rgb is None:
        img, ink = m.astype(np.float64)[..., None], np.ones(1)
    else:
        img = rgb.astype(np.float64)
        ink = centre_ink(img, m) if ink is None else np.asarray(ink, dtype=np.float64)
    paper = paper_around(img, m)
    dt = cv2.distanceTransform(m.astype(np.uint8), cv2.DIST_L2, 5)
    ys, xs = np.nonzero(skel)
    half = dt[ys, xs]
    # local normal: main axis of the structure tensor of the mask (gradients of both edges, smoothed)
    a = m.astype(np.float32)
    gx, gy = cv2.Sobel(a, cv2.CV_32F, 1, 0), cv2.Sobel(a, cv2.CV_32F, 0, 1)
    sigma = max(1.5, float(np.median(half)))
    jxx, jxy, jyy = (cv2.GaussianBlur(g, (0, 0), sigma) for g in (gx * gx, gx * gy, gy * gy))
    phi = 0.5 * np.arctan2(2 * jxy[ys, xs], jxx[ys, xs] - jyy[ys, xs])
    nx, ny = np.cos(phi), np.sin(phi)
    # profiles across the stroke, reaching beyond the fringe; batched by length to bound memory
    step = 0.25
    reach = half + FRINGE_PX + 1.5
    widths = np.empty(len(ys))
    order = np.argsort(reach)
    i = 0
    while i < len(order):
        n = CHUNK
        while n > 16 and n * reach[order[min(i + n, len(order)) - 1]] / step > CHUNK_STEPS:
            n //= 2
        idx, i = order[i:i + n], i + n
        t = np.arange(0, reach[idx].max() + step, step)
        valid = t[None, :] <= reach[idx, None]
        sides = []
        for sign in (1, -1):
            px = xs[idx, None] + sign * t[None, :] * nx[idx, None]
            py = ys[idx, None] + sign * t[None, :] * ny[idx, None]
            sides.append(half_profile(sample(img, px, py), ink, paper, valid))
        plus, minus = sides
        # trapezoid over both halves; the centre sample is shared, its two unmixings averaged
        widths[idx] = step * (plus[:, 1:].sum(1) + minus[:, 1:].sum(1) + (plus[:, 0] + minus[:, 0]) / 2)
    return widths[np.isfinite(widths)]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("image")
    parser.add_argument("mode", choices=["scale", "stroke", "blobs", "distance"])
    parser.add_argument("--px-per-mm", type=float)
    parser.add_argument("--points")
    parser.add_argument("--mm", type=float)
    parser.add_argument("--area")
    parser.add_argument("--color")
    parser.add_argument("--ink", help="stroke: the true ink colour (#hex, e.g. from the palette); default --color, "
                                      "else the centre line's colour")
    parser.add_argument("--tolerance", type=float, default=0.12)
    parser.add_argument("--darker-than", type=float, default=0.5)
    parser.add_argument("--min-mm", type=float, default=0.5)
    parser.add_argument("--json", help="append the result to this JSON log")
    args = parser.parse_args()
    if args.mode in ("scale", "distance") and not args.points:
        parser.error(f"{args.mode} needs --points \"x1,y1 x2,y2\"")
    if args.mode == "scale" and not args.mm:
        parser.error("scale needs --mm (the known distance between the points)")
    if args.mode == "distance" and not args.px_per_mm:
        parser.error("distance needs --px-per-mm (from rectify.py or measure.py scale)")
    for option in ("color", "ink"):
        value = getattr(args, option)
        if value is None:
            continue
        try:
            hex_to_rgb(value)
        except ValueError as e:
            parser.error(f"--{option} needs an opaque hex colour (#rgb or #rrggbb): {e}")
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
        part, _, _ = crop(rgb, args.area)
        m = drop_specks(mask(part, args))
        if not m.any():
            raise SystemExit("no stroke pixels — check colour/tolerance/area")
        known = args.ink or args.color
        ink = hex_to_rgb(known) * 255 if known else centre_ink(part, m)
        w = stroke_width_px(m, part, ink)
        w = w[w > 0]
        if len(w) == 0:
            raise SystemExit("no stroke pixels — check colour/tolerance/area")
        q = np.percentile(w, [25, 50, 75])
        upper = not known and q[1] < THIN_PX
        res.update({"width_px_q25_50_75": [round(float(v), 2) for v in q], "skeleton_px": int(len(w)),
                    "ink": rgb_to_hex(ink / 255), "ink_from": "--ink" if args.ink else "--color" if args.color else "centre line",
                    "width_is_upper_bound": bool(upper)})
        if args.px_per_mm:
            res["width_mm"] = round(float(q[1] / args.px_per_mm), 3)
            res["width_mm_q25_75"] = [round(float(q[0] / args.px_per_mm), 3), round(float(q[2] / args.px_per_mm), 3)]
        print(f"stroke width median {q[1]:.2f} px" + (f" = {q[1]/args.px_per_mm:.3f} mm (IQR {q[0]/args.px_per_mm:.3f}–{q[2]/args.px_per_mm:.3f})" if args.px_per_mm else ""))
        if upper:
            print(f"warning: ink taken from the centre line ({res['ink']}); if the photo is blurred, this thin stroke "
                  "is narrower than measured — pass --ink with the palette colour", file=sys.stderr)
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
            with open(args.json, encoding="utf-8") as f:
                log = json.load(f)
        used = {}
        for key, value in vars(args).items():        # the call's options, for the log
            if value is not None and key not in ("json", "image"):
                used[key] = value
        entry = dict(res)
        entry["args"] = used
        log.append(entry)
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(log, f, indent=2, ensure_ascii=False)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # a Windows pipe defaults to cp1252, which has no "→"
    main()
