#!/usr/bin/env python3
"""Register close-ups onto a rectified overview and merge them into one mosaic.

Needs: Python 3, numpy, Pillow, OpenCV ≥ 4.4 with SIFT (in the main package since 4.4).

The overview (from rectify.py) supplies geometry and scale, the close-ups supply sharpness. Each
close-up is registered onto the overview with SIFT + a RANSAC/MAGSAC homography (rotation,
perspective and scale are estimated — do NOT rotate close-ups by hand first). Pixels are merged by
weight = local sharpness × distance to the photo edge × (1 − glare). Where several photos show the
same spot the sharpest wins; reflections present in only one photo disappear.

    python3 mosaic.py --base work/02-rectified/sheet.png --images close1.jpg close2.jpg … \
        --out work/03-mosaic --px-per-mm 12 --base-px-per-mm 8.07 [--exponent 8]

  --px-per-mm       target resolution of the mosaic (default: 1.5 × base)
  --base-px-per-mm  resolution of the overview (from its JSON)
  --min-inliers     minimum number of valid point pairs (default 40), else the photo is dropped
  --exponent        selection hardness: 1 = soft blend, 4 (default) = sharpest photo dominates;
                    raise to 8–12 if you see double contours at seams

Output: mosaic.png, coverage.png (which photo wins where, colour-coded),
registration.json (inliers, reprojection error, homographies). Check the numbers before trusting
the mosaic: mean error ≤ 2 px is good, > 4 px means a fold or a bulge between shots.

Glare mode, for several photos of the WHOLE sheet taken from different angles (a reflection moves, the
paper does not):

    python3 mosaic.py --deglare --base work/02-rectified/sheet.png --images overall2.jpg overall3.jpg \
        --out work/03-mosaic

  --deglare         register as above, but do not weight by sharpness: fuse the base and all photos with
                    glare.fuse_without_glare, i.e. the mean of the samples that show no sheen.

Output: mosaic.png, glare-left.png (white = glare in every photo that covers the pixel: the colour
there is NOT reliable), registration.json with "mode": "deglare", "glare_left_share" (share of the
mosaic that is glare-left; report it, do not hide it) and "fused_photos" (the base plus every registered
photo). coverage.png is not written in this mode. If no photo registers, the outputs are the base alone,
fused_photos is 1, the summary says "nothing fused: only the base" and the exit code is 3: take the
photos again (whole sheet, enough overlap) or continue with the base and its glare named.

glare-left marks only DETECTABLE sheen: a reflection brighter than the paper and nearly colourless. Sheen
over dark ink or over a saturated colour fill is not detected (it stays darker than the paper, or keeps its
chroma), so "not marked" does not mean "clean". The paper level is read from the brightest large plateau of
nearly colourless pixels that is spread over at least 9 of 16 cells (glare.paper_level). A flat reflection
over about 35 % of the photo passes for the paper and is not found; a sheet filling less than about 30 % of
the frame on a colourless desk lets the desk pass for the paper. A map printed edge to edge (no paper in
view), or a lighting gradient of more than about ±0.08 L across the sheet, can make clean areas count as
sheen or sheen as paper.

For a Ruby reader: references/reading-python.md explains the numpy idioms used here (arrays, boolean
masks, `[..., None]`, `@`).
"""
import argparse, json, os, sys
import numpy as np
import cv2
from PIL import Image, ImageOps

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from glare import fuse_without_glare  # noqa: E402


def load(p: str) -> np.ndarray:
    return np.asarray(ImageOps.exif_transpose(Image.open(p)).convert("RGB"))


def grey(rgb: np.ndarray) -> np.ndarray:
    return cv2.createCLAHE(2.0, (8, 8)).apply(cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY))


def register(base_g: np.ndarray, img: np.ndarray, min_inliers: int):
    """Homography image → base. Tries several downscales of the photo and keeps the best."""
    sift = cv2.SIFT_create(nfeatures=12000)
    kb, db = sift.detectAndCompute(base_g, None)
    matcher = cv2.FlannBasedMatcher(dict(algorithm=1, trees=5), dict(checks=64))
    best = None
    for s in (1.0, 0.7, 0.5, 0.35, 0.25):
        k = cv2.resize(img, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
        kn, dn = sift.detectAndCompute(grey(k), None)
        if dn is None or len(kn) < 50:
            continue
        pairs = matcher.knnMatch(dn, db, k=2)
        good = []
        for pair in pairs:                      # Lowe's ratio test: best match clearly better than the second
            if len(pair) == 2 and pair[0].distance < 0.75 * pair[1].distance:
                good.append(pair[0])
        # one base keypoint may be used once: many-to-one matches let RANSAC collapse everything
        # onto a single point (a degenerate homography with "error 0")
        good.sort(key=lambda match: match.distance)
        seen = set()
        unique = []
        for match in good:
            if match.trainIdx not in seen:
                seen.add(match.trainIdx)
                unique.append(match)
        good = unique
        if len(good) < min_inliers:
            continue
        src = np.float32([kn[m.queryIdx].pt for m in good]) / s
        dst = np.float32([kb[m.trainIdx].pt for m in good])
        H, mask = cv2.findHomography(src, dst, cv2.USAC_MAGSAC, 3.0, maxIters=10000, confidence=0.999)
        if H is None:
            continue
        if not plausible(H, img.shape, base_g.shape):
            continue
        inl = int(mask.sum())
        proj = cv2.perspectiveTransform(src[mask.ravel() == 1].reshape(-1, 1, 2), H).reshape(-1, 2)
        err = float(np.linalg.norm(proj - dst[mask.ravel() == 1], axis=1).mean())
        if best is None or inl > best["inliers"]:
            best = {"H": H, "inliers": inl, "error_px": round(err, 2), "scale": s, "candidates": len(good)}
    if best and best["inliers"] < min_inliers:
        best["rejected"] = True
    return best


def plausible(H: np.ndarray, img_shape: tuple, base_shape: tuple) -> bool:
    """Reject degenerate homographies: the photo's corners must land as a convex quadrilateral of
    sensible size, with no extreme stretch between its sides."""
    h, w = img_shape[:2]
    c = cv2.perspectiveTransform(np.float32([[0, 0], [w, 0], [w, h], [0, h]]).reshape(-1, 1, 2), H).reshape(-1, 2)
    if not cv2.isContourConvex(c.astype(np.float32).reshape(-1, 1, 2)):
        return False
    area = cv2.contourArea(c.astype(np.float32))
    base_area = base_shape[0] * base_shape[1]
    if not (0.01 * base_area < area < 1.5 * base_area):
        return False
    sides = [np.linalg.norm(c[i] - c[(i + 1) % 4]) for i in range(4)]
    return max(sides[0], sides[2]) / max(min(sides[0], sides[2]), 1e-6) < 2.5 and \
        max(sides[1], sides[3]) / max(min(sides[1], sides[3]), 1e-6) < 2.5


MIN_WEIGHT = 1e-6      # floor of every weight: a photo's own border or a blown-out spot never weighs exactly 0


def weights(rgb: np.ndarray) -> np.ndarray:
    """Blend weight per pixel (float32, always > 0): sharpness × distance to the edge × (1 − glare).
    The floor keeps the outermost pixel ring of the overview alive; without it the whole mosaic
    border would have weight 0 and come out black."""
    g = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.float32)
    sharp = cv2.GaussianBlur(np.abs(cv2.Laplacian(g, cv2.CV_32F, ksize=3)), (0, 0), 15) + 1e-3
    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
    glare = cv2.GaussianBlur(((hsv[..., 2] > 245) & (hsv[..., 1] < 15)).astype(np.float32), (0, 0), 6)
    h, w = g.shape
    edge = np.ones((h, w), np.uint8)
    edge[0, :] = edge[-1, :] = edge[:, 0] = edge[:, -1] = 0
    edge = np.clip(cv2.distanceTransform(edge, cv2.DIST_L2, 5) / (0.08 * min(h, w)), 0, 1)
    return np.maximum(sharp * edge * (1 - np.clip(glare * 3, 0, 1)), MIN_WEIGHT).astype(np.float32)


def normalise(acc: np.ndarray, wsum: np.ndarray, fallback: np.ndarray) -> np.ndarray:
    """Weighted mean acc / wsum as uint8. Where the weights sum to (practically) nothing there is
    nothing to average: take the overview there instead of dividing by ~0 and painting black."""
    covered = wsum > 1e-300
    mean = acc / np.where(covered, wsum, 1.0)[..., None]
    return np.where(covered[..., None], mean, fallback).clip(0, 255).astype(np.uint8)


def registered_entry(r: dict) -> dict:
    return {"status": "ok", "inliers": r["inliers"], "candidates": r["candidates"],
            "error_px": r["error_px"], "scale": r["scale"], "H_image_to_base": r["H"].tolist()}


def covered_by(img_shape: tuple, Hm: np.ndarray, size: tuple) -> np.ndarray:
    """Boolean (H, W) of the mosaic pixels a registered photo covers, 3 px inside its edge (the warp
    smears the photo's border into black there)."""
    inside = cv2.warpPerspective(np.full(img_shape[:2], 255, np.uint8), Hm, size, flags=cv2.INTER_NEAREST)
    return cv2.erode(inside, np.ones((7, 7), np.uint8)) > 0


def write_report(report: dict, out: str) -> None:
    with open(os.path.join(out, "registration.json"), "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2, ensure_ascii=False)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base", required=True)
    parser.add_argument("--images", nargs="+", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--px-per-mm", type=float)
    parser.add_argument("--base-px-per-mm", type=float)
    parser.add_argument("--min-inliers", type=int, default=40)
    parser.add_argument("--exponent", type=float, default=4.0)
    parser.add_argument("--deglare", action="store_true",
                        help="fuse the base and the photos without glare instead of weighting by sharpness")
    args = parser.parse_args()
    os.makedirs(args.out, exist_ok=True)
    base = load(args.base)
    f = (args.px_per_mm / args.base_px_per_mm) if (args.px_per_mm and args.base_px_per_mm) else 1.5
    H0, W0 = base.shape[:2]
    W, H = int(W0 * f), int(H0 * f)
    base_g = grey(base)
    S = np.diag([f, f, 1.0])

    b_up = cv2.resize(base, (W, H), interpolation=cv2.INTER_CUBIC)
    if not args.deglare:                 # the weighted path's state; deglare fuses at the end instead
        acc = np.zeros((H, W, 3), np.float64)
        wsum = np.zeros((H, W), np.float64)
        winner = np.full((H, W), -1, np.int16)
        wmax = np.zeros((H, W), np.float32)
        wb = (weights(b_up).astype(np.float64) * 0.15) ** args.exponent      # the overview only fills gaps
        acc += b_up * wb[..., None]      # [..., None] adds a channel axis so the weight multiplies R, G and B
        wsum += wb
    report = {"mode": "deglare" if args.deglare else "weighted", "base": os.path.basename(args.base),
              "factor": round(f, 4), "mosaic_px": [W, H], "images": {}}
    samples, covers = [b_up], [np.ones((H, W), bool)]     # deglare: the base belongs to the stack
    for i, p in enumerate(args.images):
        rgb = load(p)
        r = register(base_g, rgb, args.min_inliers)
        name = os.path.basename(p)
        if not r or r.get("rejected"):
            details = {"status": "rejected"}
            for key, value in (r or {}).items():
                if key != "H":
                    details[key] = value
            report["images"][name] = details
            print(f"✗ {name}: no reliable registration", details)
            continue
        Hm = S @ r["H"]
        warp = cv2.warpPerspective(rgb, Hm, (W, H), flags=cv2.INTER_LANCZOS4)
        if args.deglare:
            samples.append(warp)
            covers.append(covered_by(rgb.shape, Hm, (W, H)))
            report["images"][name] = registered_entry(r)
            print(f"✓ {name}: {r['inliers']} inliers, error {r['error_px']} px (base resolution)")
            continue
        w = cv2.warpPerspective(weights(rgb), Hm, (W, H), flags=cv2.INTER_LINEAR)
        wp = w.astype(np.float64) ** args.exponent    # float64: a floored weight ** 8 would underflow float32
        acc += warp * wp[..., None]
        wsum += wp
        better = w > wmax                    # boolean mask: pixels where this photo is the sharpest so far
        winner[better] = i
        wmax[better] = w[better]
        report["images"][name] = registered_entry(r)
        print(f"✓ {name}: {r['inliers']} inliers, error {r['error_px']} px (base resolution)")
    if args.deglare:
        mosaic, glare_left = fuse_without_glare(np.stack(samples), np.stack(covers))
        Image.fromarray(glare_left.astype(np.uint8) * 255).save(os.path.join(args.out, "glare-left.png"))
        report["glare_left_share"] = round(float(glare_left.mean()), 4)
        report["fused_photos"] = len(samples)            # the base counts: 1 means no photo was registered
        Image.fromarray(mosaic).save(os.path.join(args.out, "mosaic.png"))
        write_report(report, args.out)
        if len(samples) == 1:
            print(f"→ mosaic.png {W}×{H}: nothing fused: only the base (no photo registered); glare-left.png marks "
                  f"its own sheen ({report['glare_left_share'] * 100:.2f} %), registration.json")
            sys.exit(3)
        print(f"→ mosaic.png {W}×{H}, glare-left.png ({report['glare_left_share'] * 100:.2f} % glare in every photo), registration.json")
        return
    mosaic = normalise(acc, wsum, b_up)
    Image.fromarray(mosaic).save(os.path.join(args.out, "mosaic.png"))
    pal = np.array([[230, 25, 75], [60, 180, 75], [0, 130, 200], [245, 130, 48], [145, 30, 180], [70, 240, 240], [240, 50, 230], [128, 128, 0]], np.uint8)
    cov = np.full((H, W, 3), 235, np.uint8)
    for i in range(len(args.images)):
        cov[winner == i] = pal[i % len(pal)]
    cov = cv2.addWeighted(cov, 0.55, cv2.cvtColor(cv2.cvtColor(b_up, cv2.COLOR_RGB2GRAY), cv2.COLOR_GRAY2RGB), 0.45, 0)
    Image.fromarray(cov).save(os.path.join(args.out, "coverage.png"))
    write_report(report, args.out)
    print(f"→ mosaic.png {W}×{H}, coverage.png, registration.json")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # a Windows pipe defaults to cp1252, which has no "→"
    main()
