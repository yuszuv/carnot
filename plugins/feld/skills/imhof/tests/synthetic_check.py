#!/usr/bin/env python3
"""Run stages 1–2 on the synthetic phone photos and compare with the known truth.

    python3 tests/synthetic_check.py [--keep DIR]     (make synthetic)

The photos in evals/synthetic-phone-photos/files/ were rendered from a known map fragment
(150 × 96 mm), photographed in a simulation with a warm cast, a rotated close-up and blur. The
pipeline must find the original colours within ΔE_OK 0.03 (solid 0.04). Exit 1 if not.

For a Ruby reader: subprocess.run is Open3.capture2; the script shells out to the stage scripts
exactly as SKILL.md does.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
SCRIPTS = os.path.join(SKILL, "scripts")
FILES = os.path.join(SKILL, "evals", "synthetic-phone-photos", "files")
sys.path.insert(0, SCRIPTS)
from colorspace import hex_to_rgb, srgb_to_oklab, delta_e_ok  # noqa: E402

CORNERS = "120,90 1480,140 1450,1040 90,990"   # sheet corners in overall.jpg (from the rendering)
TRUTH = {"buildings": ("#918eaa", 0.03), "courtyards": ("#d0cede", 0.03), "water": ("#aba7af", 0.03),
         "solid": ("#3c3955", 0.04)}


BORDER = 3   # px; the mosaic must be filled right up to its edge


def border_is_filled(path: str) -> bool:
    """True if the outer BORDER px ring of the image holds no near-black pixel (all channels < 10)."""
    import numpy as np
    from PIL import Image
    rgb = np.asarray(Image.open(path).convert("RGB"))
    ring = np.ones(rgb.shape[:2], bool)
    ring[BORDER:-BORDER, BORDER:-BORDER] = False
    return not bool((rgb[ring].max(axis=1) < 10).any())


def run(*command: str) -> str:
    result = subprocess.run([sys.executable, *command], capture_output=True, encoding="utf-8")
    if result.returncode != 0:
        sys.exit(f"✗ {os.path.basename(command[0])} failed:\n{result.stderr[-2000:]}")
    return result.stdout


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--keep", help="work folder to keep (default: a temporary one)")
    args = parser.parse_args()
    work = args.keep or tempfile.mkdtemp(prefix="imhof-synthetic-")
    s = lambda name: os.path.join(SCRIPTS, name)  # noqa: E731
    w = lambda name: os.path.join(work, name)     # noqa: E731

    run(s("rectify.py"), os.path.join(FILES, "overall.jpg"), "--corners", CORNERS, "--mm", "150x96",
        "--px-per-mm", "8", "--out", w("02-rectified"), "--name", "sheet")
    mosaic = run(s("mosaic.py"), "--base", w("02-rectified/sheet.png"), "--images",
                 os.path.join(FILES, "close-northwest.jpg"), os.path.join(FILES, "close-southeast.jpg"),
                 "--out", w("03-mosaic"), "--px-per-mm", "12", "--base-px-per-mm", "8", "--exponent", "8")
    run(s("enhance.py"), w("03-mosaic/mosaic.png"), "--out", w("04-prepared"), "--flatten")
    run(s("colors.py"), w("04-prepared/measure.png"), "--out", w("05-colors"), "--k", "8")

    with open(w("03-mosaic/registration.json"), encoding="utf-8") as f:
        registration = json.load(f)
    with open(w("05-colors/colors.json"), encoding="utf-8") as f:
        clusters = json.load(f)["clusters"]
    failures = 0
    for name, image in registration["images"].items():
        ok = image["status"] == "ok" and image["error_px"] <= 2
        failures += not ok
        print(f"{'✓' if ok else '✗'} registration {name}: {image['status']}, error {image.get('error_px')} px")
    for name, (truth, limit) in TRUTH.items():
        target = srgb_to_oklab(hex_to_rgb(truth))
        best = min(clusters, key=lambda c: delta_e_ok(target, srgb_to_oklab(hex_to_rgb(c["hex"]))))
        distance = delta_e_ok(target, srgb_to_oklab(hex_to_rgb(best["hex"])))
        ok = distance <= limit
        failures += not ok
        print(f"{'✓' if ok else '✗'} {name:10s} truth {truth}  found {best['hex']}  ΔE_OK {distance:.4f} (limit {limit})")
    ok = border_is_filled(w("03-mosaic/mosaic.png"))
    failures += not ok
    print(f"{'✓' if ok else '✗'} mosaic border: no black pixel in the outer {BORDER} px")
    print(f"work folder: {work}" if args.keep else "", end="")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # a Windows pipe defaults to cp1252, which has no "✓"
    main()
