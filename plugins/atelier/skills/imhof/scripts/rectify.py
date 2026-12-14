#!/usr/bin/env python3
"""Rectify perspective, rotate, bring to true size.

Needs: Python 3, numpy, Pillow, OpenCV ≥ 4.4.

Three steps, each usable on its own:

1. Grid preview to read corners off (look at the image with its coordinate grid):
       python3 rectify.py photo.jpg --grid --out work/02-rectified
2. Find corners automatically (largest quadrilateral; works for a sheet on a calm background):
       python3 rectify.py photo.jpg --auto --out work/02-rectified
3. Rectify with corners (any order, sorted to top-left, top-right, bottom-right, bottom-left)
   and the true size of the quadrilateral in mm:
       python3 rectify.py photo.jpg --corners "120,80 2400,95 2420,1800 100,1790" \
           --mm 297x210 --out work/02-rectified --name sheet

Without --mm the aspect ratio is estimated from the quadrilateral (mean edge lengths) — px/mm is
then unknown and written as null. --px-per-mm sets the target resolution (default: as high as the
source allows, at most 12 px/mm ≈ 300 dpi). --rotate 90|180|270 rotates first (counter-clockwise).
Coordinates always refer to the full-size image; a displayed image is usually scaled down.

If --auto finds no quadrilateral, or one that cannot be the sheet (the whole image frame; opposite edges differ by more than
1.6x; with --mm, aspect ratio more than 15 % off), it writes <name>-grid.jpg, says why on stderr
and exits with 3: read the corners off the grid and use --corners.

Output: <name>.png (lossless) + <name>.json (corners, homography, px_per_mm, size).

For a Ruby reader: references/reading-python.md explains the numpy idioms used here (arrays, boolean
masks, `[..., None]`, `@`).
"""
import argparse, json, os, sys
import numpy as np
import cv2
from PIL import Image, ImageOps


def load(p: str) -> np.ndarray:
    return np.asarray(ImageOps.exif_transpose(Image.open(p)).convert("RGB"))


def rotate(rgb: np.ndarray, deg: int) -> np.ndarray:
    k = {0: None, 90: cv2.ROTATE_90_COUNTERCLOCKWISE, 180: cv2.ROTATE_180, 270: cv2.ROTATE_90_CLOCKWISE}[deg]
    return rgb if k is None else cv2.rotate(rgb, k)


def order(pts) -> np.ndarray:
    """Sort four corners clockwise (image coordinates, y down), starting at top left.

    Sorted by angle around the centroid, so it holds at any rotation of the sheet (the old
    min/max of x+y and x-y gave a corner twice for a sheet turned by about 45 degrees). The start
    is the corner with the smallest x+y; for a diamond two corners tie there, the higher one wins.
    """
    pts = np.asarray(pts, dtype=np.float32)
    c = pts.mean(0)
    pts = pts[np.argsort(np.arctan2(pts[:, 1] - c[1], pts[:, 0] - c[0]))]   # y down: clockwise on screen
    start = np.lexsort((pts[:, 1], pts.sum(1)))[0]                           # last key first: x+y, then y
    return np.roll(pts, -start, axis=0).astype(np.float32)


def grid(rgb: np.ndarray, target: str, step: int = None) -> None:
    h, w = rgb.shape[:2]
    step = step or int(round(max(h, w) / 20, -1))
    im = rgb.copy()
    for x in range(0, w, step):
        major = x % (step * 5) == 0
        cv2.line(im, (x, 0), (x, h), (255, 0, 0) if major else (255, 120, 0), 2 if major else 1)
        cv2.putText(im, str(x), (x + 3, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (200, 0, 0), 2)
    for y in range(0, h, step):
        major = y % (step * 5) == 0
        cv2.line(im, (0, y), (w, y), (255, 0, 0) if major else (255, 120, 0), 2 if major else 1)
        cv2.putText(im, str(y), (5, y - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (200, 0, 0), 2)
    Image.fromarray(im).save(target, quality=85)
    return step


def auto_corners(rgb: np.ndarray):
    h, w = rgb.shape[:2]
    s = 1200 / max(h, w)
    k = cv2.resize(rgb, (int(w * s), int(h * s)), interpolation=cv2.INTER_AREA)
    g = cv2.GaussianBlur(cv2.cvtColor(k, cv2.COLOR_RGB2GRAY), (5, 5), 0)
    best, best_area = None, 0
    for edges in (cv2.Canny(g, 30, 90), cv2.Canny(g, 60, 160),
                  cv2.adaptiveThreshold(g, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, 51, 7)):
        edges = cv2.dilate(edges, np.ones((5, 5), np.uint8))
        cs, _ = cv2.findContours(edges, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
        for c in cs:
            area = cv2.contourArea(c)
            if area < 0.2 * k.shape[0] * k.shape[1] or area < best_area:
                continue
            ap = cv2.approxPolyDP(c, 0.02 * cv2.arcLength(c, True), True)
            if len(ap) == 4 and cv2.isContourConvex(ap):
                best, best_area = ap.reshape(4, 2) / s, area
    return None if best is None else order(best), best_area / (k.shape[0] * k.shape[1])


def edge_lengths(q: np.ndarray):
    tl, tr, br, bl = q
    w = (np.linalg.norm(tr - tl) + np.linalg.norm(br - bl)) / 2
    h = (np.linalg.norm(bl - tl) + np.linalg.norm(br - tr)) / 2
    return w, h


def plausible_quad(q: np.ndarray, mm: tuple[float, float] | None) -> str | None:
    """None if the quadrilateral could be the sheet, else the reason it could not.

    Implausible: opposite edges differ by more than a factor of 1.6 (a sheet in perspective stays
    well below that), or, given --mm, the aspect ratio (mean width / mean height) is off the
    wanted W/H by more than 15 %. Same orientation as --mm: width = top/bottom edge. When the aspect
    matches H/W instead (the sheet lies the other way round), the reason says to swap --mm or use --rotate 90:
    the manual --corners path does not check the aspect and would stretch the sheet.
    """
    tl, tr, br, bl = q
    for label, a, b in (("top/bottom", np.linalg.norm(tr - tl), np.linalg.norm(br - bl)),
                        ("left/right", np.linalg.norm(bl - tl), np.linalg.norm(br - tr))):
        if min(a, b) <= 0 or max(a, b) / min(a, b) > 1.6:
            return f"opposite edges ({label}) differ by more than a factor of 1.6 ({a:.0f} vs {b:.0f} px)"
    if mm:
        qw, qh = edge_lengths(q)
        got, want = qw / qh, mm[0] / mm[1]
        if abs(got - want) / want > 0.15:
            reason = f"aspect ratio {got:.2f} is more than 15 % off the {want:.2f} of --mm {mm[0]:g}x{mm[1]:g}"
            if abs(got * want - 1) <= 0.15:          # got ≈ 1/want: the sheet lies the other way round
                reason += (f"; it matches the sheet turned by 90°: swap to --mm {mm[1]:g}x{mm[0]:g} (HxW) "
                           "or use --rotate 90")
            return reason
    return None


def is_frame(q: np.ndarray, w: int, h: int, tol: float = 0.015) -> bool:
    """True if every corner of q sits within tol * (long image edge) of an image corner.

    Dilated edges of a busy background merge into one blob whose outline is the image frame; that
    is no sheet, and rectifying it would be an identity transform.
    """
    frame = np.array([[0, 0], [w, 0], [w, h], [0, h]], dtype=np.float32)
    return bool(np.all(np.linalg.norm(q - frame, axis=1) <= tol * max(w, h)))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("image")
    parser.add_argument("--out", required=True)
    parser.add_argument("--name")
    parser.add_argument("--rotate", type=int, default=0, choices=[0, 90, 180, 270])
    parser.add_argument("--grid", action="store_true", help="only write the coordinate-grid preview")
    parser.add_argument("--auto", action="store_true", help="find corners automatically")
    parser.add_argument("--corners", help='"x,y x,y x,y x,y" in pixels of the (rotated) image')
    parser.add_argument("--mm", help="true size of the quadrilateral, WxH in mm, e.g. 297x210")
    parser.add_argument("--px-per-mm", type=float)
    args = parser.parse_args()
    if args.px_per_mm is not None and not args.mm:
        parser.error("--px-per-mm needs --mm (the true size of the quadrilateral)")
    if args.px_per_mm is not None and args.px_per_mm <= 0:
        parser.error("--px-per-mm must be greater than 0")
    if args.mm:
        try:
            mm_size = [float(v) for v in args.mm.lower().split("x")]
        except ValueError:
            mm_size = []
        if len(mm_size) != 2 or min(mm_size) <= 0:
            parser.error("--mm must be WxH in mm, both greater than 0, e.g. 297x210")
    os.makedirs(args.out, exist_ok=True)
    name = args.name or os.path.splitext(os.path.basename(args.image))[0]
    rgb = rotate(load(args.image), args.rotate)
    h, w = rgb.shape[:2]

    if args.grid:
        s = grid(rgb, os.path.join(args.out, f"{name}-grid.jpg"))
        print(f"→ {name}-grid.jpg  ({w}×{h} px, grid {s} px)")
        return

    if args.corners:
        points = []
        for pair in args.corners.split():          # "x,y x,y x,y x,y"
            x, y = pair.split(",")
            points.append([float(x), float(y)])
        q = order(points)
        origin = "manual"
    elif args.auto:
        q, share = auto_corners(rgb)
        if q is None:
            reason = "no quadrilateral found"
        elif is_frame(q, w, h):
            reason = "the quadrilateral is the whole image frame, not a sheet"
        else:
            reason = plausible_quad(q, tuple(mm_size) if args.mm else None)
        if reason:
            target = os.path.join(args.out, f"{name}-grid.jpg")
            grid(rgb, target)
            print(f"Automatic corners failed: {reason}.\nGrid image: {target}\n"
                  "Read the corners off it and set --corners by hand.", file=sys.stderr)
            sys.exit(3)
        origin = f"auto (quadrilateral covers {share*100:.0f} % of the image)"
        prev = rgb.copy()
        cv2.polylines(prev, [q.astype(np.int32)], True, (255, 0, 0), max(3, w // 400))
        Image.fromarray(prev).save(os.path.join(args.out, f"{name}-corners.jpg"), quality=80)
        print("corners:", " ".join(f"{x:.0f},{y:.0f}" for x, y in q), "→ check:", f"{name}-corners.jpg")
    else:
        raise SystemExit("give --grid, --auto or --corners")

    qw, qh = edge_lengths(q)
    if args.mm:
        wmm, hmm = mm_size
        source_ppmm = float(min(qw / wmm, qh / hmm))
        ppmm = float(args.px_per_mm if args.px_per_mm is not None else min(12.0, source_ppmm))   # never upsample the source
        W, H = int(round(wmm * ppmm)), int(round(hmm * ppmm))
    else:
        wmm = hmm = source_ppmm = ppmm = None
        W, H = int(round(qw)), int(round(qh))
    dst = np.array([[0, 0], [W - 1, 0], [W - 1, H - 1], [0, H - 1]], dtype=np.float32)
    M = cv2.getPerspectiveTransform(q, dst)
    out = cv2.warpPerspective(rgb, M, (W, H), flags=cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REPLICATE)
    Image.fromarray(out).save(os.path.join(args.out, f"{name}.png"))
    meta = {"source": os.path.basename(args.image), "rotated": args.rotate, "corners": q.round(1).tolist(), "corners_origin": origin,
            "homography": M.tolist(), "output_px": [W, H], "mm": [wmm, hmm] if wmm else None,
            "px_per_mm": round(ppmm, 3) if ppmm else None,
            "source_px_per_mm": round(source_ppmm, 3) if source_ppmm else None,
            "note": None if wmm else "no --mm: no scale reference; determine px_per_mm later with measure.py scale"}
    with open(os.path.join(args.out, f"{name}.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2, ensure_ascii=False)
    print(f"→ {name}.png  {W}×{H} px" + (f", {ppmm:.2f} px/mm (source allows {source_ppmm:.2f})" if ppmm else ""))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # a Windows pipe defaults to cp1252, which has no "→"
    main()
