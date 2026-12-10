#!/usr/bin/env python3
"""Arrange the prepared source images into one reference board, with every measurement located.

Needs: Python 3, Pillow.

    python3 reference_board.py --image 04-prepared/view.png --colors 05-colors/colors.json [more.json …]
        --out 07-build [--extra 02-rectified/sheet.png …] [--title "…"] [--clusters] [--width 2400]

The board answers "where does this value come from?": the prepared map (view.png) with a numbered
marker at every colour sample (circle) and core measurement (rectangle) from colors.json, and a
side panel listing number, measured swatch, name, hex and OKLCH. --clusters also marks the example
pixel of every cluster (C0, C1 …). --extra adds more images (the rectified sheet, single close-ups)
as a strip underneath.

Coordinates in colors.json are pixels of measure.png; view.png has the same geometry, so markers
land where the measurement was taken.

Output: reference-board.jpg (for the artifact's assets) and reference-board.json (marker index).

Font: $IMHOF_FONT if set, else DejaVu Sans (Pillow's search, then fontconfig's), else Pillow's default.

Rights: the board reproduces the source. For a protected source it goes into an artifact only if
the user decided so in the tailoring round, and the artifact stays private.

For a Ruby reader: PIL's ImageDraw is like ChunkyPNG/MiniMagick drawing — rectangle, ellipse, text.
"""
import argparse
import functools
import json
import os
import shutil
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFont

PANEL = 620          # width of the side panel in px
ROW = 46             # height of one panel row
MARK = "#e6007e"     # marker colour: magenta, foreign to almost every map palette


def font_candidates():
    """Where to look for a font, most specific first: $IMHOF_FONT, Pillow's own search, fontconfig, Windows Arial."""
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


def load_markers(paths: list, with_clusters: bool) -> list:
    """All samples (and optionally cluster examples) from one or more colors.json files."""
    markers = []
    for path in paths:
        with open(path, encoding="utf-8") as f:
            colors = json.load(f)
        origin = os.path.relpath(path)
        for sample in colors.get("samples", []):
            marker = {"name": sample["name"], "hex": sample["hex"], "oklch": sample["oklch"], "file": origin}
            if "xy_r" in sample:
                marker["circle"] = sample["xy_r"]
            else:
                marker["rect"] = sample["xywh"]
            markers.append(marker)
        if with_clusters:
            for cluster in colors.get("clusters", []):
                x, y = cluster["example_xy"]
                markers.append({"name": f"C{cluster['id']} ({cluster['share'] * 100:.0f} %)", "hex": cluster["hex"],
                                "oklch": cluster["oklch"], "file": origin, "circle": [x, y, 8]})
    for number, marker in enumerate(markers, start=1):
        marker["number"] = number
    return markers


def draw_markers(image: Image.Image, markers: list, scale: float) -> None:
    draw = ImageDraw.Draw(image)
    label_font = font(18)
    for marker in markers:
        if "circle" in marker:
            x, y, r = marker["circle"]
            x, y, r = x * scale, y * scale, max(r * scale, 7)
            draw.ellipse([x - r, y - r, x + r, y + r], outline=MARK, width=3)
            anchor = (x + r + 3, y - r - 3)
        else:
            x, y, w, h = marker["rect"]
            box = [x * scale, y * scale, (x + w) * scale, (y + h) * scale]
            draw.rectangle(box, outline=MARK, width=3)
            anchor = (box[2] + 3, box[1] - 3)
        text = str(marker["number"])
        left, top, right, bottom = draw.textbbox(anchor, text, font=label_font)
        draw.rectangle([left - 3, top - 2, right + 3, bottom + 2], fill="white", outline=MARK)
        draw.text(anchor, text, fill=MARK, font=label_font)


def draw_panel(height: int, markers: list, title: str) -> Image.Image:
    panel = Image.new("RGB", (PANEL, height), "white")
    draw = ImageDraw.Draw(panel)
    draw.text((20, 16), title, fill="black", font=font(26))
    draw.text((20, 52), "marker · measured colour · name · hex · OKLCH", fill="#666", font=font(15))
    small = font(15)
    for index, marker in enumerate(markers):
        y = 90 + index * ROW
        if y + ROW > height:
            draw.text((20, y), f"… {len(markers) - index} more in reference-board.json", fill="#666", font=small)
            break
        draw.text((20, y + 10), f"{marker['number']:>2}", fill=MARK, font=font(20))
        draw.rectangle([62, y + 4, 132, y + ROW - 6], fill=marker["hex"], outline="#999")
        L, C, h = marker["oklch"]
        draw.text((146, y + 3), marker["name"], fill="black", font=font(17))
        draw.text((146, y + 24), f"{marker['hex']}  oklch({L:.3f} {C:.3f} {h:.0f})  · {os.path.basename(marker['file'])}",
                  fill="#444", font=small)
    return panel


def strip(paths: list, width: int, height: int = 420) -> Image.Image:
    """Extra images side by side, each scaled to the strip height."""
    images = []
    for path in paths:
        image = Image.open(path).convert("RGB")
        image.thumbnail((width, height))
        images.append((path, image))
    total = sum(image.width for _path, image in images) + 20 * (len(images) + 1)
    scale = min(1.0, width / total)
    canvas = Image.new("RGB", (width, int(height * scale) + 50), "white")
    draw = ImageDraw.Draw(canvas)
    x = 20
    for path, image in images:
        image = image.resize((int(image.width * scale), int(image.height * scale)))
        canvas.paste(image, (x, 10))
        draw.text((x, image.height + 16), os.path.basename(path), fill="#444", font=font(15))
        x += image.width + 20
    return canvas


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--image", required=True, help="view.png from enhance.py (same geometry as measure.png)")
    parser.add_argument("--colors", nargs="+", required=True, help="colors.json files with samples")
    parser.add_argument("--out", required=True)
    parser.add_argument("--extra", nargs="*", default=[], help="more images for a strip underneath")
    parser.add_argument("--title", default="Source and measurements")
    parser.add_argument("--clusters", action="store_true", help="also mark the example pixel of every cluster")
    parser.add_argument("--width", type=int, default=2400)
    args = parser.parse_args()

    markers = load_markers(args.colors, args.clusters)
    source = Image.open(args.image).convert("RGB")
    map_width = args.width - PANEL
    scale = map_width / source.width
    shown = source.resize((map_width, int(source.height * scale)), Image.LANCZOS)
    draw_markers(shown, markers, scale)
    panel_height = max(shown.height, 90 + ROW * len(markers) + 20)
    board = Image.new("RGB", (args.width, panel_height), "white")
    board.paste(shown, (0, 0))
    board.paste(draw_panel(panel_height, markers, args.title), (map_width, 0))
    if args.extra:
        below = strip(args.extra, args.width)
        grown = Image.new("RGB", (args.width, board.height + below.height), "white")
        grown.paste(board, (0, 0))
        grown.paste(below, (0, board.height))
        board = grown

    os.makedirs(args.out, exist_ok=True)
    board.save(os.path.join(args.out, "reference-board.jpg"), quality=88)
    index = {"image": os.path.relpath(args.image), "scale": round(scale, 5), "markers": markers}
    with open(os.path.join(args.out, "reference-board.json"), "w", encoding="utf-8") as f:
        json.dump(index, f, indent=2, ensure_ascii=False)
    print(f"→ {args.out}/reference-board.jpg ({board.width}×{board.height}, {len(markers)} markers)")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # a Windows pipe defaults to cp1252, which has no "→"
    main()
