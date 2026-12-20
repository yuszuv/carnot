#!/usr/bin/env python3
"""Fit a map frame from control points and refuse it when the fit is poor.

Needs: Python 3, numpy and PyYAML (QGIS's Python brings both), datasources.py next to this file. No QGIS.

    frame_gate.py --points points.csv --scale 1:25000 --sheet 240x160 --out frame.json
                  [--max-residual-mm 4.0] [--max-rotation-deg 0.2]

points.csv has one control point per line, at least three: `id,x_mm,y_mm,X,Y`. x_mm and y_mm are where the point sits
on the sheet (millimetres, y upwards from the lower left corner, like the map's own Y), X and Y where it is in the
project CRS. The script fits a similarity transformation (scale, rotation, shift; no mirroring) from sheet to world
and measures what is left over. The map is only as good as the drawing the points were read from: a large residual
or a turn of the sheet says the drawing and the CRS do not agree.

--sheet is the map frame in millimetres, the size of the map on paper, not of the page (the templates' README, *The map
frame*: on A4 landscape 240x160 for a sheet with inset and band, 267x180 for a town plan; for an atlas the whole area).

Passing: `frame.json` with `scale` (the denominator of --scale), `extent` (xmin, ymin, xmax, ymax in the project CRS:
the map frame at that scale, not turned, centred on the centroid of the control points) and `fit` (`scale` and
`rotation_deg` as measured, `residuals_mm` per point, in input order). The measured scale never sets the frame; the
scale of the token does. Failing: exit 1, `frame.rejected.json` (reasons, thresholds, fit) next to the output and no
`frame.json`: an old one is deleted, so a later step cannot pick up a frame that this run refused. The defaults, 4 mm
and 0.2 deg, come from an earlier acceptance run, where control points read off straightened photos were good to
about 1.5 mm. A file that cannot be written (no permission, a folder in its place) is an `error: cannot write <file>: …`
line, exit 1, no traceback.

    import frame_gate
    fit = frame_gate.fit(ctrl_mm, world)               # Fit(scale, rotation_deg, residuals_mm)
    frame_gate.gate(fit, 4.0, 0.2)                     # [] or one sentence per reason
    frame_gate.frame_extent(ctrl_mm, world, 25000, (240, 160))
    frame_gate.inset_extent(bbox, (60, 40), 25000)     # (extent, fits, scale_that_fits)

For a Ruby reader: `Fit` is a Struct (a NamedTuple here); `np.array` is a Matrix of Floats and `a @ b` multiplies them;
`x.mean(axis=0)` averages each column; a complex number stands for a point (x + y*i), so one complex division fits
scale and rotation together; `main(argv)` returns the exit code.
"""
import argparse
import contextlib
import csv
import json
import math
import os
import re
import sys
from typing import NamedTuple

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import datasources  # noqa: E402

MAX_RESIDUAL_MM = 4.0
MAX_ROTATION_DEG = 0.2
COLUMNS = ("id", "x_mm", "y_mm", "X", "Y")
SHEET = re.compile(r"(\d+(?:\.\d+)?)x(\d+(?:\.\d+)?)")   # "297x210"


class Fit(NamedTuple):
    scale: float              # world metres per sheet metre: the denominator of 1:25000
    rotation_deg: float       # how far the sheet is turned against the world, counter-clockwise, in (-180, 180]
    residuals_mm: np.ndarray  # per point, in sheet millimetres: the distance between where it is and where the fit puts it


def fit(ctrl_mm: np.ndarray, world: np.ndarray) -> Fit:
    """Least squares similarity transformation from the sheet to the world.

    Both sets are centred first: 10^6 metres next to millimetres would lose digits. As complex numbers
    world = a * sheet (after centring), so a = sum(conj(sheet) * world) / sum(|sheet|^2); |a| is the scale, arg(a) the turn."""
    ctrl_mm, world = np.asarray(ctrl_mm, dtype=float), np.asarray(world, dtype=float)
    if ctrl_mm.shape != world.shape or ctrl_mm.ndim != 2 or ctrl_mm.shape[1] != 2:
        raise ValueError("ctrl_mm and world must both be N x 2")
    if len(ctrl_mm) < 3:
        raise ValueError("a fit needs at least 3 control points (two would always fit exactly)")
    sheet = complex_of(ctrl_mm - ctrl_mm.mean(axis=0))
    earth = complex_of(world - world.mean(axis=0))
    spread = float(np.sum(np.abs(sheet) ** 2))
    if spread == 0.0:
        raise ValueError("the control points are all in the same place on the sheet")
    a = np.sum(np.conj(sheet) * earth) / spread
    metres_per_mm = abs(a)
    if metres_per_mm == 0.0:
        raise ValueError("the control points are all in the same place in the world")
    residuals = np.abs(earth - a * sheet) / metres_per_mm
    return Fit(metres_per_mm * 1000.0, float(np.degrees(np.angle(a))), residuals)


def complex_of(points: np.ndarray) -> np.ndarray:
    return points[:, 0] + 1j * points[:, 1]


def gate(result: Fit, max_residual_mm: float, max_rotation_deg: float) -> list:
    """The reasons to refuse the fit, one sentence each; empty means it passes. A value at the threshold passes.
    The tests are written "not within", so a NaN (a fit or a threshold) is refused: NaN > x is False, NaN <= x too."""
    reasons = []
    worst = float(np.max(result.residuals_mm))
    if not worst <= max_residual_mm:
        reasons.append(f"largest residual {worst:.3f} mm is more than {max_residual_mm} mm")
    if not abs(result.rotation_deg) <= max_rotation_deg:
        reasons.append(f"rotation {result.rotation_deg:.3f} deg is more than {max_rotation_deg} deg")
    return reasons


def frame_extent(ctrl_mm: np.ndarray, world: np.ndarray, scale: float, sheet_mm: tuple) -> tuple:
    """(xmin, ymin, xmax, ymax): the map frame `sheet_mm` at the scale of the token, not turned, centred on the centroid
    of the control points. Fit and frame stay apart: the fit says whether map and CRS agree, the token says the scale.
    ctrl_mm only has to match `world` in length; the centroid is the world's."""
    world = np.asarray(world, dtype=float)
    if len(ctrl_mm) != len(world) or len(world) == 0:
        raise ValueError("ctrl_mm and world must have the same, non-zero number of points")
    cx, cy = world.mean(axis=0)
    return centred_extent(float(cx), float(cy), sheet_mm, scale)


def centred_extent(cx: float, cy: float, box_mm: tuple, scale: float) -> tuple:
    half_w, half_h = box_mm[0] * scale / 2000.0, box_mm[1] * scale / 2000.0
    return (cx - half_w, cy - half_h, cx + half_w, cy + half_h)


def inset_extent(bbox: tuple, box_mm: tuple, scale: float) -> tuple:
    """(extent, fits, needed_scale) for an inset box on the sheet: `bbox` (xmin, ymin, xmax, ymax) in the world, the box
    in sheet millimetres, drawn at `scale` and centred on the bbox. `fits` says whether the bbox is inside it;
    `needed_scale` is the smallest scale denominator at which it would be."""
    xmin, ymin, xmax, ymax = bbox
    extent = centred_extent((xmin + xmax) / 2, (ymin + ymax) / 2, box_mm, scale)
    needed = max((xmax - xmin) / (box_mm[0] / 1000.0), (ymax - ymin) / (box_mm[1] / 1000.0))
    return extent, needed <= scale, needed


def parse_scale(text: str) -> int:
    """The denominator of text like 1:25000 (the format datasources.py checks project.scale for)."""
    if not datasources.SCALE.fullmatch(text.strip()):
        raise ValueError(f"{text!r} is not a scale like 1:25000")
    return int(text.strip().split(":")[1])


def parse_sheet(text: str) -> tuple:
    match = SHEET.fullmatch(text.strip())
    if not match or float(match[1]) == 0 or float(match[2]) == 0:
        raise ValueError(f"{text!r} is not a map frame like 240x160 (millimetres)")
    return float(match[1]), float(match[2])


def finite_pair(row: dict, first: str, second: str, where: str) -> list:
    """Two numbers of a CSV row; float() also reads nan and inf, which no fit can use."""
    try:
        pair = [float(row[first]), float(row[second])]
    except (TypeError, ValueError):
        raise ValueError(f"{where}: {first} and {second} must be finite numbers") from None
    if not all(math.isfinite(value) for value in pair):
        raise ValueError(f"{where}: {first} and {second} must be finite numbers")
    return pair


def read_points(path: str) -> tuple:
    """(ids, ctrl_mm, world) from the CSV; ValueError with a line number for what cannot be read."""
    with open(path, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if not set(COLUMNS) <= set(reader.fieldnames or ()):
            raise ValueError(f"{path} needs the columns {','.join(COLUMNS)}")
        ids, ctrl, world = [], [], []
        for row in reader:
            where = f"{path}, line {reader.line_num}"
            sheet = finite_pair(row, "x_mm", "y_mm", where)
            earth = finite_pair(row, "X", "Y", where)
            ids.append((row["id"] or "").strip() or f"line {reader.line_num}")
            ctrl.append(sheet)
            world.append(earth)
    if len(ids) < 3:
        raise ValueError(f"{path}: at least 3 control points are needed, found {len(ids)}")
    return ids, np.array(ctrl), np.array(world)


def with_flag(flag: str, parse, text: str):
    try:
        return parse(text)
    except ValueError as error:
        raise ValueError(f"{flag}: {error}") from None


def write_json(path: str, data: dict) -> None:
    """allow_nan=False: a NaN would be written as the bare word NaN, which is not JSON; better a stop than a bad frame.json."""
    text = json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text + "\n")


@contextlib.contextmanager
def writing(path: str):
    """`with writing(path):` turns an OSError of the block (no permission, a folder in the way, a full disk) into a
    ValueError `cannot write <path>: <what the system says>`, which main() prints as an error line."""
    try:
        yield
    except OSError as error:
        raise ValueError(f"cannot write {path}: {error.strerror or error}") from None


def remove(path: str) -> None:
    if os.path.exists(path):
        os.remove(path)


def threshold(text: str) -> float:
    """argparse type: a finite number, 0 or more (NaN would let every fit pass, a negative value none)."""
    try:
        value = float(text)
    except ValueError:
        value = math.nan
    if not (math.isfinite(value) and value >= 0):
        raise argparse.ArgumentTypeError(f"{text!r} is not a finite number, 0 or more")
    return value


def main(argv: list = None) -> int:
    parser = argparse.ArgumentParser(description="Fit a map frame from control points; refuse it when the fit is poor.")
    parser.add_argument("--points", required=True, help="points.csv: id,x_mm,y_mm,X,Y (X, Y in the project CRS)")
    parser.add_argument("--scale", required=True, help="the scale of the map, like 1:25000 (project.scale)")
    parser.add_argument("--sheet", required=True, help="the map frame in millimetres (the map on paper, not the page), like 240x160")
    parser.add_argument("--max-residual-mm", type=threshold, default=MAX_RESIDUAL_MM, help=f"default {MAX_RESIDUAL_MM}")
    parser.add_argument("--max-rotation-deg", type=threshold, default=MAX_ROTATION_DEG, help=f"default {MAX_ROTATION_DEG}")
    parser.add_argument("--out", required=True, help="frame.json; a refusal writes frame.rejected.json beside it instead")
    args = parser.parse_args(argv)
    rejected_path = os.path.splitext(args.out)[0] + ".rejected.json"
    try:
        scale = with_flag("--scale", parse_scale, args.scale)
        sheet_mm = with_flag("--sheet", parse_sheet, args.sheet)
        try:
            ids, ctrl_mm, world = read_points(args.points)
        except OSError as error:
            raise ValueError(f"cannot read {args.points}: {error.strerror or error}") from None
        result = fit(ctrl_mm, world)
    except ValueError as error:
        print(f"error: {error}")
        return 1
    reasons = gate(result, args.max_residual_mm, args.max_rotation_deg)
    measured = {"scale": result.scale, "rotation_deg": result.rotation_deg, "residuals_mm": result.residuals_mm.tolist()}
    if reasons:
        reasons = [f"{reason} (worst point: {ids[int(result.residuals_mm.argmax())]})" if reason.startswith("largest") else reason
                   for reason in reasons]
        document = {"reasons": reasons, "max_residual_mm": args.max_residual_mm, "max_rotation_deg": args.max_rotation_deg, "fit": measured}
    else:
        document = {"scale": scale, "extent": list(frame_extent(ctrl_mm, world, scale, sheet_mm)), "fit": measured}
    try:                                               # only the files from here on; a number that is no JSON also stops in write_json
        stale, fresh = (args.out, rejected_path) if reasons else (rejected_path, args.out)
        with writing(stale):
            remove(stale)                              # the other file of the pair: a later step must not pick up a refused or old frame
        with writing(fresh):
            write_json(fresh, document)
    except ValueError as error:
        print(f"error: {error}")
        return 1
    if reasons:
        for reason in reasons:
            print(f"rejected: {reason}")
        print(f"{rejected_path} written, no {args.out}")
        return 1
    print(f"{args.out}: scale 1:{scale}, rotation {result.rotation_deg:.3f} deg, "
          f"largest residual {float(result.residuals_mm.max()):.3f} mm")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
