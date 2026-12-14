#!/usr/bin/env python3
"""Show tailoring variants side by side in the same crop, with the differences from the first marked red.

Needs: Python 3, numpy, Pillow.

For the tailoring rounds: the user sees the picture before the question. The inputs are renderings of the
same sheet at the same size (for example the same map drawn with different tokens).

    python3 compare_variants.py "A plain=var/plain.png" "B halo=var/halo.png" "C band=var/band.png" \\
        --box 0.30,0.25,0.30,0.22 --mark --out compare.png

  "Label=path"   one tile per variant, in the order given; the label is printed above the tile. The first
                 variant is the reference.
  --box x,y,w,h  the crop, the same for every variant. Fractions of the image (all four values 0..1) or
                 pixels (anything else). Required.
  --mark         colour every pixel red (255, 0, 0) in the tiles after the first where the largest channel
                 difference from the first variant's crop is at least --threshold. The first tile is never
                 marked. (Pixels, not circles: circles around differences get too big along long lines.)
  --threshold N  smallest channel difference (0..255) that counts as different (default 24)
  --zoom F       scale the crop by F (default 1); nearest neighbour, so pixels stay readable
  --cols N       tiles per row (default 0: all in one row up to 4 tiles, then rows of about the square root)
  --out FILE     the comparison image, PNG

The labels are 2.5 % of the tile height tall (at least 14 px), set in DejaVu Sans, or in the font named by
$IMHOF_FONT (the same search as reference_board.py).

Exit 2 with one line on stderr when the variants differ in size, the box does not fit, a variant is not
"Label=path" or cannot be read.

For a Ruby reader: references/reading-python.md explains the numpy idioms used here. `np.abs(a - b).max(axis=2)`
is the largest absolute difference over the three colour channels of every pixel, a 2-D array; comparing it
with `>=` gives a boolean mask, and `tile[mask] = RED` paints exactly the pixels where the mask is True.
"""
import argparse
import functools
import math
import os
import shutil
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

RED = (255, 0, 0)
MAX_ONE_ROW = 4        # automatic layout: up to this many tiles stay in one row
PAD = 12               # px between the tiles and around the sheet
FRAME = (200, 200, 200)
INK = (30, 30, 30)
LABEL_SHARE = 0.025    # label font size as a share of the tile height
LABEL_MIN = 14         # px: the smallest label size


def font_candidates():
    """Where to look for a font, most specific first: $IMHOF_FONT, Pillow's own search, fontconfig, Windows Arial.
    The same search as reference_board.py (copied, not imported: each script stands alone)."""
    if os.environ.get("IMHOF_FONT"):
        yield os.environ["IMHOF_FONT"]
    yield "DejaVuSans.ttf"
    if os.name == "nt":
        yield "arial.ttf"  # Pillow looks in %WINDIR%\Fonts; Windows has neither DejaVu nor fc-match
    if shutil.which("fc-match"):
        try:
            found = subprocess.run(["fc-match", "-f", "%{file}", "DejaVuSans"],
                                   capture_output=True, text=True, timeout=10).stdout.strip()
        except (OSError, subprocess.SubprocessError):
            found = ""
        if found:
            yield found


@functools.lru_cache(maxsize=None)
def font(size: int):
    for name in font_candidates():
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def label_size(tile_height: int) -> int:
    """Label font size in px: 2.5 % of the tile height, at least 14."""
    return max(LABEL_MIN, round(LABEL_SHARE * tile_height))


def fail(message: str):
    """One line on stderr, exit 2."""
    print(f"compare_variants.py: {message}", file=sys.stderr)
    sys.exit(2)


def parse_box(text: str, size: tuple) -> tuple:
    """`x,y,w,h` as pixels (x, y, w, h) inside an image of `size` (width, height).

    Four values that are all within 0..1 are fractions of the image; anything else is pixels. Raises
    ValueError for a box that is not four numbers, has no area or does not fit in the image.
    """
    try:
        values = [float(v) for v in text.split(",")]
    except ValueError:
        raise ValueError(f"box must be four numbers x,y,w,h, got {text!r}") from None
    if len(values) != 4:
        raise ValueError(f"box must be four numbers x,y,w,h, got {text!r}")
    width, height = size
    if all(0 <= v <= 1 for v in values):
        values = [values[0] * width, values[1] * height, values[2] * width, values[3] * height]
    x, y, w, h = (int(round(v)) for v in values)
    if x < 0 or y < 0 or w < 1 or h < 1 or x + w > width or y + h > height:
        raise ValueError(f"box {text} does not fit in the {width}x{height} image")
    return x, y, w, h


def diff_mask(a: np.ndarray, b: np.ndarray, threshold: int) -> np.ndarray:
    """True where the largest channel difference between two uint8 images is at least `threshold`."""
    return np.abs(a.astype(np.int16) - b.astype(np.int16)).max(axis=2) >= threshold


def parse_variant(spec: str) -> tuple:
    label, sep, path = spec.partition("=")
    if not sep or not label or not path:
        fail(f'a variant must be "Label=path", got {spec!r}')
    return label, path


def load(path: str) -> Image.Image:
    try:
        return Image.open(path).convert("RGB")
    except OSError as e:
        fail(f"cannot read {path}: {e}")


def columns(count: int, cols: int) -> int:
    if cols > 0:
        return min(cols, count)
    return count if count <= MAX_ONE_ROW else math.ceil(math.sqrt(count))


def build_sheet(tiles: list, cols: int) -> Image.Image:
    """Labelled tiles in a grid on white; every cell as wide as the widest of tile and label."""
    tile_w, tile_h = tiles[0][1].size
    label_font = font(label_size(tile_h))
    draw_size = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    boxes = [draw_size.textbbox((0, 0), label, font=label_font) for label, _ in tiles]
    head = max(b[3] for b in boxes) + 6
    cell_w = max([tile_w] + [b[2] for b in boxes])
    rows = math.ceil(len(tiles) / cols)
    sheet = Image.new("RGB", (cols * (cell_w + PAD) + PAD, rows * (head + tile_h + PAD) + PAD), "white")
    draw = ImageDraw.Draw(sheet)
    for i, (label, tile) in enumerate(tiles):
        x = PAD + (i % cols) * (cell_w + PAD)
        y = PAD + (i // cols) * (head + tile_h + PAD)
        draw.text((x, y), label, fill=INK, font=label_font)
        sheet.paste(tile, (x, y + head))
        draw.rectangle((x - 1, y + head - 1, x + tile_w, y + head + tile_h), outline=FRAME)
    return sheet


def main():
    ap = argparse.ArgumentParser(description="Variants side by side in the same crop, differences from the first "
                                             "in red.", formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog=__doc__)
    ap.add_argument("variants", nargs="+", metavar="Label=path", help="one tile per variant, the first is the reference")
    ap.add_argument("--box", required=True, metavar="x,y,w,h", help="crop: fractions (all 0..1) or pixels")
    ap.add_argument("--out", required=True, help="the comparison image (PNG)")
    ap.add_argument("--mark", action="store_true", help="colour pixels that differ from the first variant red")
    ap.add_argument("--threshold", type=int, default=24, help="smallest channel difference that counts (default 24)")
    ap.add_argument("--zoom", type=float, default=1.0, help="scale of the crop, nearest neighbour (default 1)")
    ap.add_argument("--cols", type=int, default=0, help="tiles per row (default 0: automatic)")
    args = ap.parse_args()
    if args.zoom <= 0:
        fail("--zoom must be above 0")
    if args.cols < 0:
        fail("--cols must be 0 or more")

    variants = [(label, load(path)) for label, path in map(parse_variant, args.variants)]
    size = variants[0][1].size
    if any(image.size != size for _, image in variants):
        fail("variants differ in size")
    try:
        x, y, w, h = parse_box(args.box, size)
    except ValueError as e:
        fail(str(e))
    crops = [(label, np.asarray(image.crop((x, y, x + w, y + h)))) for label, image in variants]

    reference = crops[0][1]
    tiles = [(crops[0][0], reference)]
    for label, crop in crops[1:]:
        if args.mark:
            crop = crop.copy()
            crop[diff_mask(reference, crop, args.threshold)] = RED
        tiles.append((label, crop))

    zoomed = (max(1, round(w * args.zoom)), max(1, round(h * args.zoom)))
    tiles = [(label, Image.fromarray(tile).resize(zoomed, Image.NEAREST)) for label, tile in tiles]
    sheet = build_sheet(tiles, columns(len(tiles), args.cols))
    sheet.save(args.out, format="PNG")
    print(f"→ {args.out} ({sheet.width} x {sheet.height} px, {len(tiles)} tiles)")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # a Windows pipe defaults to cp1252, which has no "→"
    main()
