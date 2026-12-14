#!/usr/bin/env python3
"""Dimensions from the rectified image: stroke widths, symbol sizes, distances — in mm.

Needs: Python 3, numpy, Pillow, OpenCV ≥ 4.4 (stroke, width, streets: + scikit-image).

You need a scale (px/mm). rectify.py gives it with --mm, or determine it here from two points of
known distance (scale bar, frame, grid):

    python3 measure.py image.png scale --points "120,940 860,942" --mm 50

    python3 measure.py image.png stroke --px-per-mm 12 --area x,y,w,h --color "#3c3a54" [--tolerance 0.12]
    python3 measure.py image.png stroke --px-per-mm 12 --area x,y,w,h --darker-than 0.5 --ink "#3c3a54"
        → stroke width: median of the ink cross-sections along the centre line of the colour mask
          (anti-aliased edge pixels count with their ink share; each side against its own paper or
          area fill or tint band, stopping before a neighbouring line). For dark lines use
          --darker-than 0.5 (OKLab L) instead of --color. The ink reference is --ink, else --color,
          else the colour on the centre line — which blur lightens on thin strokes: when that colour
          is weaker than 90 % of the area's darkest ink (95th percentile of the mask, if the mask holds a
          stroke clearly thicker than the measured one), or else when the cross-section is rounded
          instead of flat-topped, the JSON says "width_is_upper_bound": true. Pass the palette colour
          as --ink whenever it is known.

    python3 measure.py image.png blobs --px-per-mm 12 --area x,y,w,h --darker-than 0.45 [--min-mm 0.8]
        → point symbols: equivalent diameter, bounding box, roundness and position per blob.
          For a disc with a number inside, read the bounding box, not the area.

    python3 measure.py image.png distance --px-per-mm 12 --points "x1,y1 x2,y2"
        → distance in mm (dash length, gap, cap height, cell width …)

    python3 measure.py image.png width --px-per-mm 12 --across x1,y1,x2,y2 [--ink "#3c3a54"]
        → one profile across exactly one stroke, for lines that give no clean mask (a line at an
          area edge): the integral of the ink share (width_mm) and the full width at half maximum
          (fwhm_mm). Start and end lie on the background, a few px beyond the stroke on both sides;
          each side is unmixed against its own first plateau after the edge. Pass --ink when known;
          without it the result carries "width_is_upper_bound": true when the profile is rounded
          instead of flat-topped (a blurred thin line).

    python3 measure.py image.png streets --area x,y,w,h --color "#f5d742" [--tolerance 0.12] [--px-per-mm 12]
        → streets drawn as an area (fill between casings): one entry per connected street with the
          median, 10th and 90th percentile of 2 × the distance to the edge along its centre line.
          Junctions and street ends (and everything within their radius) are left out.

    python3 measure.py image.png ruler --area x,y,w,h [--tick-mm 1.0]
        → scale from a ruler photographed with the sheet: the strip (x,y,w,h) holds the ticks; the
          strongest period of the profile along its long side is the tick spacing, so px/mm =
          period ÷ --tick-mm. Fails with "no clear tick period" when no period stands out.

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
FLAT_TOP = 0.95           # samples this close to the peak contrast lie on a stroke's flat top
FLAT_SHARE_MIN = 0.5      # a stroke whose core is flatter than this is sharp: tuned on synthetic lines, sharp 2-6 px 0.56-0.84, blurred 3 px (sigma 1-1.6) 0.2-0.4
REFERENCE_RATIO = 1.5     # a stroke this much thicker than the measured one is an independent ink reference
UPPER_BOUND_SHARE = 0.9   # a centre line weaker than this share of the area's darkest ink is lightened by blur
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


def upper_bound(centre_contrast: float, ref_contrast: float) -> bool:
    """True where the centre line is weaker than UPPER_BOUND_SHARE of the area's darkest ink.

    Blur lightens the centre line of a thin stroke; measured against that lightened colour the stroke
    reads too wide. centre_contrast: the median distance of the centre line's colour from the
    background; ref_contrast: the 95th percentile of that distance over the mask (thicker strokes of the
    same ink reach full contrast, a thin blurred one does not).
    """
    return bool(centre_contrast < UPPER_BOUND_SHARE * ref_contrast)


def flat_top_share(contrast: np.ndarray, centre: int) -> float:
    """Share of a stroke's core that lies on its flat top: 0-1, high for a sharp line, low for a blurred one.

    contrast: the distance from the background along a profile across one stroke (0.25 px steps);
    centre: the sample where the stroke is expected (its peak is searched within +-1 px of it). The core
    is the run of samples around the peak that stay above half the peak; the flat top is the part of it
    within FLAT_TOP of the peak. A sharp line of w px keeps about (w - 1) px flat of its w px core, a
    blurred one is rounded (about a third of the core), a 1 px line has no flat top at all.
    """
    contrast = np.asarray(contrast, dtype=np.float64)
    lo, hi = max(centre - 4, 0), min(centre + 5, len(contrast))
    peak_at = lo + int(contrast[lo:hi].argmax())
    peak = contrast[peak_at]
    if peak <= 0:
        return 0.0
    begin = end = peak_at
    while begin > 0 and contrast[begin - 1] >= peak / 2:
        begin -= 1
    while end + 1 < len(contrast) and contrast[end + 1] >= peak / 2:
        end += 1
    return float((contrast[begin:end + 1] >= FLAT_TOP * peak).mean())


def stroke_flat_share(rgb: np.ndarray, m: np.ndarray) -> float:
    """Median flat_top_share of profiles across the stroke, along the normals of up to 300 centre-line pixels."""
    from skimage.morphology import skeletonize
    img = rgb.reshape(*m.shape, -1).astype(np.float64)
    paper = paper_around(img, m)
    ys, xs = np.nonzero(skeletonize(m))
    keep = np.linspace(0, len(ys) - 1, min(len(ys), 300)).astype(int)
    ys, xs = ys[keep], xs[keep]
    half = cv2.distanceTransform(m.astype(np.uint8), cv2.DIST_L2, 5)[ys, xs]
    nx, ny = centre_normals(m, ys, xs, half)
    reach = float(np.median(half)) + FRINGE_PX + 1.5
    t = np.arange(-reach, reach + WIDTH_STEP, WIDTH_STEP)
    colours = sample(img, xs[:, None] + t[None, :] * nx[:, None], ys[:, None] + t[None, :] * ny[:, None])
    contrast = np.linalg.norm(colours - paper, axis=-1)
    centre = int(np.argmin(np.abs(t)))
    return float(np.median([flat_top_share(row, centre) for row in contrast]))


def mask_contrasts(rgb: np.ndarray, m: np.ndarray):
    """(centre_contrast, ref_contrast, independent) of the mask m, for upper_bound.

    Distances from the paper in RGB. independent: the mask holds a stroke clearly thicker than the
    measured one (the 95th percentile of the distance to the edge is REFERENCE_RATIO times the median
    on the centre line), so ref_contrast does not come from the measured line's own centre."""
    from skimage.morphology import skeletonize
    img = rgb.reshape(*m.shape, -1).astype(np.float64)
    distance = np.linalg.norm(img - paper_around(img, m), axis=-1)
    skel = skeletonize(m)
    edge_distance = cv2.distanceTransform(m.astype(np.uint8), cv2.DIST_L2, 5)
    independent = np.percentile(edge_distance[m], 95) >= REFERENCE_RATIO * np.median(edge_distance[skel])
    return float(np.median(distance[skel])), float(np.percentile(distance[m], 95)), bool(independent)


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


PLATEAU_SAMPLES = 4      # a plateau is at least this many samples long (1 px at the profile step)
PLATEAU_SPREAD = 0.05    # and varies by less than this share of the line's own height
NEIGHBOUR_RISE = 0.15    # a profile that rises again by this share of the line's height has met a neighbouring line
WIDTH_STEP = 0.25        # px between the samples of a width profile
BAND_SAMPLES = 2         # stroke profiles: a tint band 2 px wide has one pure pixel, so a plateau may be two samples (0.5 px) long


def first_plateaus(values: np.ndarray, lengths=None, window: int = PLATEAU_SAMPLES, spread: float = PLATEAU_SPREAD):
    """(begin, end) per row: the first plateau after the edge, in profiles that run outward from a line.

    values (n, K): each row starts on the line (the high value, like an ink share of 1) and runs outward;
    only its first lengths[i] samples count (default: all K). The edge is where the values first fall to
    half of values[:, 0]. The plateau is the first run of at least `window` samples after the edge that
    stays within `spread` of values[:, 0] of its start — a side's own background: paper, a fill, the
    shoulder before a neighbouring line. It lasts while the values stay within `spread` of that start;
    `end` is exclusive. A neighbouring line that rises again by NEIGHBOUR_RISE before any plateau ends
    the search: the lowest sample of the valley is then the background (one sample). A row that falls
    to half but never settles and never rises again is a valley too, at its lowest sample. A row that
    never falls to half has no edge: its last `window` samples count.
    For a Ruby reader: every step is a whole-array operation over all rows at once; `& | ~` combine
    boolean arrays like `&&` `||` `!` do for single values.
    """
    values = np.asarray(values, dtype=np.float64)
    n, k = values.shape
    if k < window:                                                     # too short for any window: pad with the last value
        values = np.concatenate([values, np.repeat(values[:, -1:], window - k, axis=1)], axis=1)
        k = window
    lengths = np.full(n, k) if lengths is None else np.minimum(np.asarray(lengths), k)
    steps = np.arange(k)[None, :]
    inside = steps < lengths[:, None]
    top = values[:, :1]
    tol = spread * np.abs(top)
    below = inside & (values <= top / 2)
    has_edge = below.any(axis=1)
    edge = below.argmax(axis=1)
    after = steps >= edge[:, None]
    low = np.minimum.accumulate(np.where(after, values, np.inf), axis=1)    # running minimum from the edge on
    rising = after & inside & (values - low > NEIGHBOUR_RISE * np.abs(top))
    stop = np.where(rising.any(axis=1), rising.argmax(axis=1), lengths)    # where a neighbouring line begins
    windows = np.lib.stride_tricks.sliding_window_view(values, window, axis=1)       # (n, k - window + 1, window)
    first = np.arange(windows.shape[1])[None, :]
    flat = (windows.max(-1) - windows.min(-1) <= tol) & (first >= edge[:, None]) & (first + window <= stop[:, None])
    settles = flat.any(axis=1)
    begin = flat.argmax(axis=1)
    level = windows[np.arange(n), begin].mean(-1)
    off = (np.abs(values - level[:, None]) > tol) & (steps >= begin[:, None]) & (steps < stop[:, None])
    end = np.where(off.any(axis=1), off.argmax(axis=1), stop)
    valley = np.where(after & (steps < stop[:, None]), values, np.inf).argmin(axis=1)
    begin = np.where(settles, begin, valley)
    end = np.where(settles, end, valley + 1)
    return (np.where(has_edge, begin, np.maximum(lengths - window, 0)),
            np.where(has_edge, end, lengths))


def first_plateau(values: np.ndarray, window: int = PLATEAU_SAMPLES, spread: float = PLATEAU_SPREAD):
    """(begin, end) of the first plateau after the edge in one profile; see first_plateaus."""
    begin, end = first_plateaus(np.asarray(values, dtype=np.float64)[None, :], None, window, spread)
    return int(begin[0]), int(end[0])


def half_profile(colours: np.ndarray, ink: np.ndarray, paper: np.ndarray, valid: np.ndarray) -> np.ndarray:
    """Ink share along one half of the cross-sections, from the centre line outwards.

    colours (n, K, C) are the samples, valid (n, K) the steps within reach (a prefix of each row).
    Progress outwards is the signed position on the ink→paper axis (0 = ink, 1 = paper): it rises
    through the stroke edge even where the core is darker than the ink reference (sharpening, a light
    palette centroid). The background of this side is the mean colour of the first plateau after the
    edge — paper, or the area fill or tint band the line borders, see first_plateaus; a neighbouring
    line ends the search. Each step before the plateau's end is unmixed between that background and
    the ink, capped at 1.
    """
    axis = paper - ink
    pos = np.einsum("nkc,c->nk", colours - ink, axis) / max(float(axis @ axis), 1e-9)
    begin, end = first_plateaus(np.where(valid, 1.0 - pos, 0.0), valid.sum(axis=1), BAND_SAMPLES)
    steps = np.arange(pos.shape[1])[None, :]
    plateau = (steps >= begin[:, None]) & (steps < end[:, None])
    bg = (colours * plateau[..., None]).sum(1) / plateau.sum(1)[:, None]
    span = ink - bg
    norm = (span * span).sum(-1)
    share = np.einsum("nkc,nc->nk", colours - bg[:, None], span) / np.maximum(norm, 1e-9)[:, None]
    share = np.where(steps < end[:, None], np.minimum(share, 1.0), 0.0)
    return np.where(norm[:, None] > 1e-9, share, np.nan)


def centre_normals(m: np.ndarray, ys: np.ndarray, xs: np.ndarray, half: np.ndarray):
    """Unit normal (nx, ny) of the stroke at the centre-line pixels (ys, xs); half: their distance to the edge.

    The normal is the main axis of the structure tensor of the mask (gradients of both edges, smoothed)."""
    a = m.astype(np.float32)
    gx, gy = cv2.Sobel(a, cv2.CV_32F, 1, 0), cv2.Sobel(a, cv2.CV_32F, 0, 1)
    sigma = max(1.5, float(np.median(half)))
    jxx, jxy, jyy = (cv2.GaussianBlur(g, (0, 0), sigma) for g in (gx * gx, gx * gy, gy * gy))
    phi = 0.5 * np.arctan2(2 * jxy[ys, xs], jxx[ys, xs] - jyy[ys, xs])
    return np.cos(phi), np.sin(phi)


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
    nx, ny = centre_normals(m, ys, xs, half)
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


def across_width_px(rgb: np.ndarray, p0, p1, ink=None) -> dict:
    """Width of the one stroke the line p0 → p1 (x, y in px) crosses: integral and full width at half maximum.

    The profile is sampled every WIDTH_STEP px. Each side of the stroke is unmixed between its own
    background — the first plateau after the edge, see first_plateau — and the ink (0–255 RGB; default:
    the median colour of the most extreme samples). The integral adds up the ink share (capped at 1)
    up to the end of each plateau, so a neighbouring line is not counted; the FWHM is measured on
    the same share at half of its maximum. Raises ValueError where no stroke stands out.
    """
    img = rgb.astype(np.float64)
    length = float(np.hypot(p1[0] - p0[0], p1[1] - p0[1]))
    k = int(length / WIDTH_STEP) + 1
    if k < 4 * PLATEAU_SAMPLES:
        raise ValueError("the line across is too short")
    t = np.linspace(0, length, k)
    colours = sample(img, p0[0] + (p1[0] - p0[0]) * t / length, p0[1] + (p1[1] - p0[1]) * t / length)
    ends = (colours[:PLATEAU_SAMPLES].mean(0), colours[-PLATEAU_SAMPLES:].mean(0))   # rough backgrounds

    def position(c, bg, line):                      # 0 at bg, 1 at the line colour, along their axis
        axis = line - bg
        return (c - bg) @ axis / max(float(axis @ axis), 1e-9)
    if ink is None:
        reach = np.minimum(np.linalg.norm(colours - ends[0], axis=1), np.linalg.norm(colours - ends[1], axis=1))
        smooth = np.convolve(reach, np.ones(PLATEAU_SAMPLES) / PLATEAU_SAMPLES, mode="same")
        if smooth.max() < 1e-6:
            raise ValueError("no stroke along the line")
        ink = np.median(colours[smooth >= 0.95 * smooth.max()], axis=0)
    ink = np.asarray(ink, dtype=np.float64)
    rough = [position(colours, bg, ink) for bg in ends]
    score = np.convolve(np.minimum(*rough), np.ones(PLATEAU_SAMPLES) / PLATEAU_SAMPLES, mode="same")
    peak = int(score.argmax())
    if score[peak] < 0.2:
        raise ValueError("no stroke along the line")
    share = np.zeros(k)
    peaks = []
    for rough_side, sl in ((rough[1], slice(peak, k)), (rough[0], slice(peak, None, -1))):
        out = np.arange(k)[sl]                                          # sample indices, running outward from the peak
        begin, end = first_plateau(rough_side[out] / max(rough_side[peak], 1e-9))
        bg = colours[out[begin:end]].mean(0)
        span = ink - bg
        norm = float(span @ span)
        if norm < 1e-9:
            raise ValueError("no stroke along the line")
        own = np.minimum((colours[out[:end]] - bg) @ span / norm, 1.0)
        share[out[1:end]] = own[1:]
        peaks.append(own[0])
    share[peak] = np.mean(peaks)
    integral = WIDTH_STEP * share.sum()
    half = share.max() / 2
    crossing = []
    for sign in (1, -1):                                                # first sample below half maximum, interpolated
        i = peak
        while 0 <= i + sign < k and share[i + sign] >= half:
            i += sign
        j = i + sign
        if not 0 <= j < k:
            crossing.append(float(i))                                   # never falls below half: counts to the profile's end
        else:
            crossing.append(i + sign * (share[i] - half) / max(share[i] - share[j], 1e-9))
    contrast = np.minimum(np.linalg.norm(colours - ends[0], axis=1), np.linalg.norm(colours - ends[1], axis=1))
    return {"integral_px": float(integral), "fwhm_px": float((crossing[0] - crossing[1]) * WIDTH_STEP),
            "ink": [float(v) for v in ink], "length_px": length, "flat_share": flat_top_share(contrast, peak)}


def neighbours(skel: np.ndarray):
    """For each pixel of the bool image: (number of set neighbours, number of separate neighbour groups) in the 8-ring."""
    pad = np.pad(skel, 1).astype(np.int8)
    h, w = skel.shape
    ring = [pad[1 + dy:1 + dy + h, 1 + dx:1 + dx + w] for dy, dx in
            ((-1, 0), (-1, 1), (0, 1), (1, 1), (1, 0), (1, -1), (0, -1), (-1, -1))]
    count = sum(ring)
    groups = sum((ring[i] == 1) & (ring[(i - 1) % 8] == 0) for i in range(8))   # 0 → 1 steps around the ring
    return count, groups


def street_widths_px(m: np.ndarray) -> list:
    """Street widths in px, one dict per connected street of the bool mask m: median_px, p10_px, p90_px, n, xy.

    The width at a point of the centre line (skeletonize) is 2 × its distance to the nearest non-street
    pixel. Junctions (three or more branches meet) and ends of the centre line distort that: they and
    every centre-line pixel within their own radius of them are left out. n counts the pixels used; a
    street too short for any (n 0) has None for the widths. Largest streets first.
    """
    from skimage.morphology import skeletonize
    m = drop_specks(m)
    u8 = m.astype(np.uint8)
    count_labels, lab, stats, centroids = cv2.connectedComponentsWithStats(u8, 8)
    if count_labels < 2:
        return []
    skel = skeletonize(m)
    dt = cv2.distanceTransform(u8, cv2.DIST_L2, 5)
    count, groups = neighbours(skel)
    special = skel & ((groups >= 3) | (count <= 1))
    excluded = np.zeros(m.shape, np.uint8)
    for y, x in zip(*np.nonzero(special)):
        cv2.circle(excluded, (int(x), int(y)), int(np.ceil(dt[y, x])), 1, -1)
    ys, xs = np.nonzero(skel & ~excluded.astype(bool))
    widths, owner = 2 * dt[ys, xs], lab[ys, xs]
    streets = []
    for i in range(1, count_labels):
        w = widths[owner == i]
        entry = {"area": int(stats[i, cv2.CC_STAT_AREA]), "xy": [int(centroids[i][0]), int(centroids[i][1])], "n": int(len(w)),
                 "median_px": None, "p10_px": None, "p90_px": None}
        if len(w):
            entry.update(zip(("p10_px", "median_px", "p90_px"), (float(v) for v in np.percentile(w, [10, 50, 90]))))
        streets.append(entry)
    streets.sort(key=lambda e: -e["area"])
    for e in streets:
        del e["area"]
    return streets


TICK_PERIODS_PX = (3, 200)    # the tick spacing searched, in px
RULER_MIN_RATIO = 2.0         # main() fails below this: the peak must stand out from the strongest unrelated line


def ruler_px_per_mm(gray: np.ndarray, tick_mm: float = 1.0) -> dict:
    """Scale from a strip of ruler ticks: px_per_mm and peak_ratio (see below).

    The profile runs along the long side of the strip (mean across the short one); a straight trend
    is subtracted, a Hann window tapers the ends, and the FFT (zero-padded 8 × for finer bins) gives
    the strongest period of TICK_PERIODS_PX, refined by a parabola through the peak and its two
    neighbours. peak_ratio is that peak over the strongest other line of the spectrum, leaving out
    the peak's own harmonics (a comb of thin ticks has strong ones): ~1 for noise, large for ticks.
    Raises ValueError for a flat strip.
    """
    gray = np.asarray(gray, dtype=np.float64)
    profile = gray.mean(axis=0 if gray.shape[1] >= gray.shape[0] else 1)
    n = len(profile)
    x = np.arange(n)
    profile = profile - np.polyval(np.polyfit(x, profile, 1), x)
    profile = profile * np.hanning(n)
    size = 1 << (8 * n - 1).bit_length()
    spectrum = np.abs(np.fft.rfft(profile, size))
    freq = np.arange(len(spectrum)) / size                              # cycles per px
    band = (freq >= 1 / TICK_PERIODS_PX[1]) & (freq <= 1 / TICK_PERIODS_PX[0])
    if n < 2 * TICK_PERIODS_PX[0] or not band.any() or spectrum[band].max() < 1e-6:
        raise ValueError("no clear tick period")
    i = int(np.nonzero(band)[0][spectrum[band].argmax()])
    a, b, c = spectrum[i - 1], spectrum[i], spectrum[i + 1]
    shift = 0.5 * (a - c) / (a - 2 * b + c) if (a - 2 * b + c) < 0 else 0.0
    f0 = (i + shift) / size
    lobe = 3 * size / n                                                 # bins covered by the window's main lobe
    other = band.copy()
    for harmonic in range(1, int(0.5 / f0) + 1):                        # harmonics up to the Nyquist frequency
        other &= np.abs(np.arange(len(spectrum)) - harmonic * f0 * size) > lobe
    rest = spectrum[other].max() if other.any() else 0.0
    return {"px_per_mm": float(1 / f0 / tick_mm), "period_px": float(1 / f0),
            "peak_ratio": float(b / rest) if rest > 0 else float("inf")}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("image")
    parser.add_argument("mode", choices=["scale", "stroke", "blobs", "distance", "width", "streets", "ruler"])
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
    parser.add_argument("--across", help="width: the profile line across one stroke, \"x1,y1,x2,y2\" in px, ending on the background at both sides")
    parser.add_argument("--tick-mm", type=float, default=1.0, help="ruler: distance between two ticks in mm (default 1.0)")
    parser.add_argument("--json", help="append the result to this JSON log")
    args = parser.parse_args()
    if args.mode in ("scale", "distance") and not args.points:
        parser.error(f"{args.mode} needs --points \"x1,y1 x2,y2\"")
    if args.mode == "scale" and not args.mm:
        parser.error("scale needs --mm (the known distance between the points)")
    if args.mode == "distance" and not args.px_per_mm:
        parser.error("distance needs --px-per-mm (from rectify.py or measure.py scale)")
    if args.mode == "width":
        if not args.across:
            parser.error("width needs --across x1,y1,x2,y2 (a line in px across exactly one stroke)")
        if not args.px_per_mm:
            parser.error("width needs --px-per-mm (from rectify.py or measure.py scale)")
        try:
            across = [float(v) for v in args.across.split(",")]
            if len(across) != 4:
                raise ValueError("four numbers")
        except ValueError as e:
            parser.error(f"--across needs x1,y1,x2,y2 in px: {e}")
    if args.mode == "ruler":
        if not args.area:
            parser.error("ruler needs --area x,y,w,h (the strip with the ticks)")
        if args.tick_mm <= 0:
            parser.error("--tick-mm must be positive")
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
        upper = False
        if not args.ink and not args.color:
            centre, ref, independent = mask_contrasts(part, m)
            upper = upper_bound(centre, ref) if independent else stroke_flat_share(part, m) < FLAT_SHARE_MIN
        res.update({"width_px_q25_50_75": [round(float(v), 2) for v in q], "skeleton_px": int(len(w)),
                    "ink": rgb_to_hex(ink / 255), "ink_from": "--ink" if args.ink else "--color" if args.color else "centre line",
                    "width_is_upper_bound": bool(upper)})
        if args.px_per_mm:
            res["width_mm"] = round(float(q[1] / args.px_per_mm), 3)
            res["width_mm_q25_75"] = [round(float(q[0] / args.px_per_mm), 3), round(float(q[2] / args.px_per_mm), 3)]
        print(f"stroke width median {q[1]:.2f} px" + (f" = {q[1]/args.px_per_mm:.3f} mm (IQR {q[0]/args.px_per_mm:.3f}–{q[2]/args.px_per_mm:.3f})" if args.px_per_mm else ""))
        if upper:
            print(f"warning: ink taken from the centre line ({res['ink']}), which blur has lightened on this thin stroke: "
                  "it is narrower than measured - pass --ink with the palette colour", file=sys.stderr)
    elif args.mode == "width":
        height, width = rgb.shape[:2]
        if not (0 <= across[0] < width and 0 <= across[2] < width and 0 <= across[1] < height and 0 <= across[3] < height):
            parser.error(f"--across lies outside the image ({width}x{height} px)")
        known = hex_to_rgb(args.ink) * 255 if args.ink else None
        try:
            found = across_width_px(rgb, across[:2], across[2:], known)
        except ValueError as e:
            raise SystemExit(f"{e} - check --across (end it on the background at both sides) and --ink")
        upper = known is None and found["flat_share"] < FLAT_SHARE_MIN     # one profile has no ink reference: judge its shape
        res.update({"integral_px": round(found["integral_px"], 2), "fwhm_px": round(found["fwhm_px"], 2),
                    "ink": rgb_to_hex(np.asarray(found["ink"]) / 255), "ink_from": "--ink" if args.ink else "profile",
                    "width_is_upper_bound": bool(upper),
                    "width_mm": round(found["integral_px"] / args.px_per_mm, 3),
                    "fwhm_mm": round(found["fwhm_px"] / args.px_per_mm, 3)})
        print(f"width (integral) {res['integral_px']:.2f} px = {res['width_mm']:.3f} mm; "
              f"FWHM {res['fwhm_px']:.2f} px = {res['fwhm_mm']:.3f} mm")
        if upper:
            print(f"warning: ink taken from the profile ({res['ink']}); if the photo is blurred, this thin stroke "
                  "is narrower than measured - pass --ink with the palette colour", file=sys.stderr)
    elif args.mode == "streets":
        part, ox, oy = crop(rgb, args.area)
        streets = street_widths_px(mask(part, args))
        if not streets:
            raise SystemExit("no street pixels - check colour/tolerance/area")
        for street in streets:
            street["xy"] = [street["xy"][0] + ox, street["xy"][1] + oy]
            if args.px_per_mm:
                for key in ("median", "p10", "p90"):
                    value = street[f"{key}_px"]
                    street[f"{key}_mm"] = None if value is None else round(value / args.px_per_mm, 3)
            for key in ("median_px", "p10_px", "p90_px"):
                street[key] = None if street[key] is None else round(street[key], 2)
        res["streets"] = streets
        for street in streets[:25]:
            if street["n"] == 0:
                print(f"@{street['xy']}  no centre line left after leaving out junctions and ends")
                continue
            print(f"@{street['xy']}  median {street['median_px']:.2f} px" + (f" = {street['median_mm']:.3f} mm" if args.px_per_mm else "")
                  + f"  p10-p90 {street['p10_px']:.2f}-{street['p90_px']:.2f} px  n {street['n']}")
    elif args.mode == "ruler":
        part, _, _ = crop(rgb, args.area)
        gray = part @ np.array([0.2126, 0.7152, 0.0722])
        try:
            found = ruler_px_per_mm(gray, args.tick_mm)
        except ValueError as e:
            raise SystemExit(str(e))
        if found["peak_ratio"] < RULER_MIN_RATIO:
            raise SystemExit(f"no clear tick period (peak_ratio {found['peak_ratio']:.2f} < {RULER_MIN_RATIO:g}) - "
                             "check --area (the strip with the ticks only) and --tick-mm")
        res.update({"px_per_mm": round(found["px_per_mm"], 3), "period_px": round(found["period_px"], 3),
                    "peak_ratio": round(found["peak_ratio"], 1)})
        print(f"tick period {found['period_px']:.3f} px = {args.tick_mm:g} mm -> {found['px_per_mm']:.3f} px/mm "
              f"(peak ratio {found['peak_ratio']:.1f})")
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
