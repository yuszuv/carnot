#!/usr/bin/env python3
"""Run stages 1–2 on the synthetic phone photos and compare with the known truth, in three passes.

    python3 tests/synthetic_check.py [--keep DIR]     (make synthetic)

Without --keep the work folder is a temporary one and is removed at the end; with --keep DIR the outputs
stay in DIR for a look.

The photos in evals/synthetic-phone-photos/files/ were rendered from a known map fragment
(150 × 96 mm), photographed in a simulation with a warm cast, a rotated close-up and blur. Each pass
runs rectify → mosaic → enhance → colors and compares the clusters with the truth:

  normal  the photos as they are; the pipeline must find the original colours within ΔE_OK 0.03 (solid 0.04).
  glare   three copies of overall.jpg with a soft reflection (variants.add_glare) at different places, fused
          with mosaic.py --deglare; the same limits, and at most 0.5 % of the mosaic glare-left.
  faded   the bleached photos (evals/faded-photo-restore/files/, from variants.py --write-faded). The
          references solid and water are the clusters nearest to the faded truth, the paper the cluster
          nearest to PAPER_TARGET; with them restore_colors.fit/restore must bring buildings and courtyards
          within ΔE_OK 0.05 of the truth and closer to it than the unrestored cluster; where the unrestored
          error is ≥ 0.02, at most half of it is left.

Exit 1 if a line fails.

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
FADED = os.path.join(SKILL, "evals", "faded-photo-restore", "files")
sys.path.insert(0, SCRIPTS)
sys.path.insert(0, HERE)
from colorspace import hex_to_rgb, srgb_to_oklab, delta_e_ok  # noqa: E402
from restore_colors import fade, fit, restore  # noqa: E402
from variants import FADE, PAPER, add_glare  # noqa: E402

CORNERS = "120,90 1480,140 1450,1040 90,990"   # sheet corners in overall.jpg (from the rendering)
TRUTH = {"buildings": ("#918eaa", 0.03), "courtyards": ("#d0cede", 0.03), "water": ("#aba7af", 0.03),
         "solid": ("#3c3955", 0.04)}


GLARE_SPOTS = [(0.30, 0.35), (0.70, 0.60), (0.45, 0.80)]   # one reflection per copy, as fractions of the photo
GLARE_RADIUS = 0.10                                          # of the long edge
GLARE_LEFT_LIMIT = 0.005
RESTORE_LIMIT = 0.05
HALF_FROM = 0.02                                             # from this unrestored error on, restoring must at least halve it
PAPER_TARGET = "#f4f4f4"                                     # what enhance.py makes of the paper (--paper-target neutral)
REFERENCES = ("solid", "water")                              # plus the paper; buildings and courtyards are checked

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


def nearest_cluster(clusters: list, hex_or_rgb) -> dict:
    """The cluster whose colour is closest (ΔE_OK) to a hex string or an sRGB 0…1 triple."""
    rgb = hex_to_rgb(hex_or_rgb) if isinstance(hex_or_rgb, str) else hex_or_rgb
    target = srgb_to_oklab(rgb)
    return min(clusters, key=lambda c: delta_e_ok(target, srgb_to_oklab(hex_to_rgb(c["hex"]))))


def distance(a: str, b: str) -> float:
    return float(delta_e_ok(srgb_to_oklab(hex_to_rgb(a)), srgb_to_oklab(hex_to_rgb(b))))


def report(ok: bool, text: str) -> int:
    print(f"{'✓' if ok else '✗'} {text}")
    return 0 if ok else 1


def pipeline(work: str, name: str, overall: str, closeups: list, deglare: bool) -> tuple:
    """rectify → mosaic → enhance → colors for one pass. Returns (registration, clusters, mosaic path)."""
    s = lambda script: os.path.join(SCRIPTS, script)           # noqa: E731
    w = lambda *parts: os.path.join(work, name, *parts)        # noqa: E731
    run(s("rectify.py"), overall, "--corners", CORNERS, "--mm", "150x96",
        "--px-per-mm", "8", "--out", w("02-rectified"), "--name", "sheet")
    if deglare:
        run(s("mosaic.py"), "--deglare", "--base", w("02-rectified/sheet.png"), "--images", *closeups,
            "--out", w("03-mosaic"), "--px-per-mm", "12", "--base-px-per-mm", "8")
    else:
        run(s("mosaic.py"), "--base", w("02-rectified/sheet.png"), "--images", *closeups,
            "--out", w("03-mosaic"), "--px-per-mm", "12", "--base-px-per-mm", "8", "--exponent", "8")
    run(s("enhance.py"), w("03-mosaic/mosaic.png"), "--out", w("04-prepared"), "--flatten")
    run(s("colors.py"), w("04-prepared/measure.png"), "--out", w("05-colors"), "--k", "8")
    with open(w("03-mosaic/registration.json"), encoding="utf-8") as f:
        registration = json.load(f)
    with open(w("05-colors/colors.json"), encoding="utf-8") as f:
        clusters = json.load(f)["clusters"]
    return registration, clusters, w("03-mosaic/mosaic.png")


def check_registration(registration: dict) -> int:
    failures = 0
    for name, image in registration["images"].items():
        failures += report(image["status"] == "ok" and image["error_px"] <= 2,
                           f"registration {name}: {image['status']}, error {image.get('error_px')} px")
    return failures


def check_truth(clusters: list) -> int:
    failures = 0
    for name, (truth, limit) in TRUTH.items():
        best = nearest_cluster(clusters, truth)
        d = distance(truth, best["hex"])
        failures += report(d <= limit, f"{name:10s} truth {truth}  found {best['hex']}  ΔE_OK {d:.4f} (limit {limit})")
    return failures


def check_border(mosaic: str) -> int:
    return report(border_is_filled(mosaic), f"mosaic border: no black pixel in the outer {BORDER} px")


def normal_pass(work: str) -> int:
    print("== normal ==")
    registration, clusters, mosaic = pipeline(
        work, "normal", os.path.join(FILES, "overall.jpg"),
        [os.path.join(FILES, "close-northwest.jpg"), os.path.join(FILES, "close-southeast.jpg")], deglare=False)
    return check_registration(registration) + check_truth(clusters) + check_border(mosaic)


def glare_pass(work: str) -> int:
    print("== glare ==")
    copies = []
    for i, centre in enumerate(GLARE_SPOTS):
        copies.append(os.path.join(work, f"glare-{i + 1}.jpg"))
        add_glare(os.path.join(FILES, "overall.jpg"), copies[-1], [centre], GLARE_RADIUS)
    registration, clusters, mosaic = pipeline(work, "glare", copies[0], copies[1:], deglare=True)
    failures = check_registration(registration) + check_truth(clusters) + check_border(mosaic)
    share = registration["glare_left_share"]
    return failures + report(share <= GLARE_LEFT_LIMIT, f"glare left in the fused mosaic: {share:.4f} (limit {GLARE_LEFT_LIMIT})")


def faded_pass(work: str) -> int:
    print("== faded ==")
    registration, clusters, mosaic = pipeline(
        work, "faded", os.path.join(FADED, "overall.jpg"),
        [os.path.join(FADED, "close-northwest.jpg"), os.path.join(FADED, "close-southeast.jpg")], deglare=False)
    failures = check_registration(registration) + check_border(mosaic)
    # What the user would give restore_colors: the paper and two solids as seen in the photo, with their known
    # targets. enhance.py has pulled the paper to #f4f4f4, so "seen" is the faded truth divided by the paper tone
    # PAPER and multiplied by the paper as found; the target frame is the same white (#f4f4f4), not #ffffff.
    paper_found = nearest_cluster(clusters, hex_to_rgb(PAPER_TARGET))["hex"]

    def seen(truth: str) -> str:
        expected = fade(hex_to_rgb(truth), FADE, PAPER) / hex_to_rgb(PAPER) * hex_to_rgb(paper_found)
        return nearest_cluster(clusters, expected)["hex"]

    model = fit([seen(TRUTH[n][0]) for n in REFERENCES], [TRUTH[n][0] for n in REFERENCES], paper_found, PAPER_TARGET)
    print("  fade factors found: " + ", ".join(f"{ink} {model['factors'][ink]:.2f}" for ink in "cmyk")
          + "  (true: " + ", ".join(f"{ink} {FADE[ink]:.2f}" for ink in "cmyk") + f"); paper {paper_found}")
    for name in ("buildings", "courtyards"):
        truth = TRUTH[name][0]
        found = seen(truth)
        restored, _clipped = restore(found, model)
        before, after = distance(truth, found), distance(truth, restored)
        # a tone that faded visibly (≥ 0.02) must be at least halved: buildings (0.048 → 0.016) pass the plain
        # limit even unrestored, only the half rule tells a working restore from a lucky one
        halved = before < HALF_FROM or after <= before / 2
        failures += report(after <= RESTORE_LIMIT and after < before and halved,
                           f"{name:10s} truth {truth}  faded {found} (ΔE_OK {before:.4f})  "
                           f"restored {restored} (ΔE_OK {after:.4f}, limit {RESTORE_LIMIT}"
                           + (f", at most half of {before:.4f}" if before >= HALF_FROM else "") + ")")
    return failures


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--keep", metavar="DIR",
                        help="work folder to keep (default: a temporary one, removed at the end)")
    args = parser.parse_args()
    if args.keep:
        os.makedirs(args.keep, exist_ok=True)
        failures = normal_pass(args.keep) + glare_pass(args.keep) + faded_pass(args.keep)
        print(f"work folder: {args.keep}")
    else:
        with tempfile.TemporaryDirectory(prefix="imhof-synthetic-") as work:
            failures = normal_pass(work) + glare_pass(work) + faded_pass(work)
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # a Windows pipe defaults to cp1252, which has no "✓"
    main()
