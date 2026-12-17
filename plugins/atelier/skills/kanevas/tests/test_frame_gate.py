"""frame_gate.py: fit a map frame from control points, refuse it when the fit is poor. Synthetic, no QGIS, no data files.

Run: python3 -m unittest tests.test_frame_gate -v   (from the skill folder)

The control points come from a known transformation (`synthetic`): sheet millimetres on the left, EPSG:25833-like
metres on the right (a large offset, as real coordinates have, so the centring is tested too).

For a Ruby reader: unittest is Minitest; `self.assertEqual(a, b)` is `assert_equal b, a`; `self.assertAlmostEqual(a, b,
delta=d)` is `assert_in_delta b, a, d`; `np.array` is a Matrix of Floats.
"""
import json
import math
import os
import subprocess
import sys
import tempfile
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(os.path.dirname(HERE), "scripts")
sys.path.insert(0, SCRIPTS)
import frame_gate  # noqa: E402

SCRIPT = os.path.join(SCRIPTS, "frame_gate.py")
CTRL_MM = np.array([[20.0, 15.0], [270.0, 20.0], [265.0, 190.0], [25.0, 185.0], [150.0, 100.0]])
OFFSET = np.array([382_500.0, 5_873_100.0])


def synthetic(scale: float = 25000.0, rotation_deg: float = 0.0, noise_mm: np.ndarray = None):
    """(ctrl_mm, world): the control points and where a sheet at `scale`, turned by `rotation_deg`, puts them."""
    angle = math.radians(rotation_deg)
    rotate = np.array([[math.cos(angle), -math.sin(angle)], [math.sin(angle), math.cos(angle)]])
    metres_per_mm = scale / 1000.0
    world = (CTRL_MM @ rotate.T) * metres_per_mm + OFFSET
    if noise_mm is not None:
        world = world + noise_mm * metres_per_mm
    return CTRL_MM.copy(), world


def write_points(path: str, ctrl: np.ndarray, world: np.ndarray, ids: list = None) -> None:
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write("id,x_mm,y_mm,X,Y\n")
        for i, ((x_mm, y_mm), (x, y)) in enumerate(zip(ctrl, world)):
            f.write(f"{(ids or [f'p{i}'] * len(ctrl))[i]},{float(x_mm)!r},{float(y_mm)!r},{float(x)!r},{float(y)!r}\n")


def run(*argv: str):
    return subprocess.run([sys.executable, SCRIPT, *argv], capture_output=True, encoding="utf-8")


class FitTest(unittest.TestCase):
    def test_fit_recovers_scale_and_rotation(self):
        for scale, rotation in ((25000.0, 0.0), (10000.0, 0.137), (50000.0, -2.5), (25000.0, 90.0)):
            fit = frame_gate.fit(*synthetic(scale, rotation))
            self.assertAlmostEqual(fit.scale, scale, delta=scale * 1e-9)
            self.assertAlmostEqual(fit.rotation_deg, rotation, delta=1e-9)
            self.assertLess(fit.residuals_mm.max(), 1e-9)

    def test_fit_measures_a_wrong_point_in_mm_on_the_sheet(self):
        ctrl, world = synthetic()
        world[1] += np.array([25.0, 0.0])        # one point 1 mm (25 m at 1:25000) off, in the direction of the sheet's x
        fit = frame_gate.fit(ctrl, world)
        self.assertEqual(int(fit.residuals_mm.argmax()), 1)
        self.assertGreater(fit.residuals_mm.max(), 0.5)
        self.assertLess(fit.residuals_mm.max(), 1.0)

    def test_fit_refuses_too_few_or_coincident_points(self):
        ctrl, world = synthetic()
        with self.assertRaisesRegex(ValueError, "at least 3"):
            frame_gate.fit(ctrl[:2], world[:2])
        with self.assertRaisesRegex(ValueError, "same place"):
            frame_gate.fit(np.tile(ctrl[:1], (3, 1)), world[:3])

    def test_gate_passes_below_and_fails_above_threshold(self):
        ctrl, world = synthetic()
        noise = np.zeros((len(ctrl), 2))
        noise[4] = (3.0, 0.0)          # the centre point 3 mm off: a residual, and no turn
        fit = frame_gate.fit(ctrl, world + noise * 25.0)
        self.assertGreater(fit.residuals_mm.max(), 1.0)
        self.assertLess(fit.residuals_mm.max(), 3.0)
        self.assertEqual(frame_gate.gate(fit, 4.0, 0.2), [])
        residual = float(fit.residuals_mm.max())
        self.assertEqual(frame_gate.gate(fit, residual, 0.2), [], "exactly at the threshold passes")
        self.assertEqual(len(frame_gate.gate(fit, residual - 0.01, 0.2)), 1)
        rotated = frame_gate.fit(*synthetic(rotation_deg=0.31))
        self.assertEqual(frame_gate.gate(rotated, 4.0, 0.2), ["rotation 0.310 deg is more than 0.2 deg"])
        self.assertEqual(len(frame_gate.gate(rotated, -1.0, 0.2)), 2, "both reasons are named")
        self.assertEqual(frame_gate.gate(frame_gate.fit(*synthetic(rotation_deg=-0.31)), 4.0, 0.2),
                         ["rotation -0.310 deg is more than 0.2 deg"], "a turn to the left counts as much")


class NonFiniteTest(unittest.TestCase):
    def test_gate_fails_closed_on_a_nan_fit(self):
        nan = float("nan")
        bad = frame_gate.Fit(25000.0, nan, np.array([nan, 0.0]))
        self.assertEqual(len(frame_gate.gate(bad, 4.0, 0.2)), 2)
        self.assertEqual(len(frame_gate.gate(frame_gate.Fit(25000.0, 0.0, np.array([0.0, nan])), 4.0, 0.2)), 1)
        self.assertEqual(len(frame_gate.gate(frame_gate.Fit(25000.0, 0.0, np.array([0.0, 1.0])), nan, nan)), 2)


class FrameTest(unittest.TestCase):
    def test_frame_centred_at_target_scale(self):
        # the sheet was drawn at 1:10000 and turned; the frame still takes the scale of the token and no rotation
        ctrl, world = synthetic(10000.0, 1.0)
        xmin, ymin, xmax, ymax = frame_gate.frame_extent(ctrl, world, 25000.0, (297.0, 210.0))
        self.assertAlmostEqual(xmax - xmin, 297 * 25.0, delta=1e-6)
        self.assertAlmostEqual(ymax - ymin, 210 * 25.0, delta=1e-6)
        centre = world.mean(axis=0)
        self.assertAlmostEqual((xmin + xmax) / 2, centre[0], delta=1e-6)
        self.assertAlmostEqual((ymin + ymax) / 2, centre[1], delta=1e-6)

    def test_inset_reports_needed_scale(self):
        bbox = (400_000.0, 5_800_000.0, 410_000.0, 5_804_000.0)    # 10 km by 4 km
        extent, fits, need = frame_gate.inset_extent(bbox, (60.0, 40.0), 25000.0)
        self.assertEqual(extent, (404_250.0, 5_801_500.0, 405_750.0, 5_802_500.0))    # 60 x 40 mm at 1:25000, on the bbox centre
        self.assertFalse(fits)
        self.assertAlmostEqual(need, 10_000.0 / 0.060, delta=1e-6)     # the width decides: 10 km on 60 mm
        extent, fits, need = frame_gate.inset_extent(bbox, (60.0, 40.0), need)
        self.assertTrue(fits)
        self.assertAlmostEqual(extent[2] - extent[0], 10_000.0, delta=1e-6)
        # a high bbox: the height decides
        _, fits, need = frame_gate.inset_extent((0.0, 0.0, 1_000.0, 6_000.0), (60.0, 40.0), 25000.0)
        self.assertFalse(fits)
        self.assertAlmostEqual(need, 6_000.0 / 0.040, delta=1e-6)
        _, fits, _ = frame_gate.inset_extent((0.0, 0.0, 1_000.0, 800.0), (60.0, 40.0), 25000.0)
        self.assertTrue(fits)


class ParseTest(unittest.TestCase):
    def test_scale_and_sheet_text(self):
        self.assertEqual(frame_gate.parse_scale("1:25000"), 25000)
        self.assertEqual(frame_gate.parse_sheet("297x210"), (297.0, 210.0))
        self.assertEqual(frame_gate.parse_sheet("420.5x297"), (420.5, 297.0))
        for bad in ("25000", "1:0", "1:abc", ""):
            with self.assertRaises(ValueError, msg=bad):
                frame_gate.parse_scale(bad)
        for bad in ("297", "297x", "0x210", "a4"):
            with self.assertRaises(ValueError, msg=bad):
                frame_gate.parse_sheet(bad)


class CliTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.points = os.path.join(self.tmp.name, "points.csv")
        self.out = os.path.join(self.tmp.name, "frame.json")
        self.rejected = os.path.join(self.tmp.name, "frame.rejected.json")

    def call(self, *extra: str):
        return run("--points", self.points, "--scale", "1:25000", "--sheet", "297x210", "--out", self.out, *extra)

    def test_a_good_fit_writes_frame_json(self):
        write_points(self.points, *synthetic(10000.0, 0.05))
        result = self.call()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        with open(self.out, encoding="utf-8") as f:
            frame = json.load(f)
        self.assertEqual(frame["scale"], 25000)
        self.assertEqual(sorted(frame), ["extent", "fit", "scale"])
        self.assertAlmostEqual(frame["extent"][2] - frame["extent"][0], 297 * 25.0, delta=1e-6)
        self.assertAlmostEqual(frame["fit"]["scale"], 10000.0, delta=1e-5)
        self.assertAlmostEqual(frame["fit"]["rotation_deg"], 0.05, delta=1e-9)
        self.assertEqual(len(frame["fit"]["residuals_mm"]), 5)
        self.assertFalse(os.path.exists(self.rejected))
        self.assertIn(f"{self.out}: scale 1:25000, rotation 0.050 deg, largest residual 0.000 mm", result.stdout)

    def test_rejected_writes_no_frame_json(self):
        write_points(self.points, *synthetic(25000.0, 0.5), ids=["Kieselbach", "Brunnhagen", "Quellsee", "Mühle", "Furt"])
        with open(self.out, "w", encoding="utf-8") as f:       # a frame from an earlier run must not survive a refusal
            f.write("{}")
        result = self.call()
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertFalse(os.path.exists(self.out))
        with open(self.rejected, encoding="utf-8") as f:
            rejected = json.load(f)
        self.assertEqual(rejected["reasons"], ["rotation 0.500 deg is more than 0.2 deg"])
        self.assertEqual(rejected["max_rotation_deg"], 0.2)
        self.assertEqual(rejected["max_residual_mm"], 4.0)
        self.assertAlmostEqual(rejected["fit"]["rotation_deg"], 0.5, delta=1e-9)
        self.assertIn("rejected: rotation 0.500 deg is more than 0.2 deg", result.stdout)
        self.assertIn(f"{self.rejected} written, no {self.out}", result.stdout)

    def test_a_later_good_run_removes_the_rejection(self):
        write_points(self.points, *synthetic(25000.0, 0.5))
        self.assertEqual(self.call().returncode, 1)
        write_points(self.points, *synthetic(25000.0, 0.0))
        self.assertEqual(self.call().returncode, 0)
        self.assertTrue(os.path.exists(self.out))
        self.assertFalse(os.path.exists(self.rejected))

    def test_the_thresholds_can_be_changed(self):
        write_points(self.points, *synthetic(25000.0, 0.5))
        result = self.call("--max-rotation-deg", "0.6")
        self.assertEqual(result.returncode, 0, result.stdout)
        write_points(self.points, *synthetic(25000.0, 0.1))
        result = self.call("--max-rotation-deg", "0.05")
        self.assertEqual(result.returncode, 1)
        self.assertIn("is more than 0.05 deg", result.stdout)

    def test_the_worst_point_is_named(self):
        ctrl, world = synthetic()
        world[4] += np.array([0.0, 25.0 * 6.0])           # the centre point 6 mm off: 4.8 mm left over, no turn
        write_points(self.points, ctrl, world, ids=["a", "b", "c", "d", "Quellsee Ost"])
        result = self.call()
        self.assertEqual(result.returncode, 1)
        self.assertIn("is more than 4.0 mm (worst point: Quellsee Ost)", result.stdout)

    def test_a_non_finite_control_point_is_an_error_line_and_writes_nothing(self):
        for bad in ("nan", "inf", "-inf"):
            for field, expect in (("x_mm", "x_mm and y_mm"), ("X", "X and Y")):
                ctrl, world = synthetic()
                write_points(self.points, ctrl, world)
                with open(self.points, encoding="utf-8") as f:
                    lines = f.read().splitlines()
                cells = lines[2].split(",")
                cells[{"x_mm": 1, "X": 3}[field]] = bad
                lines[2] = ",".join(cells)
                with open(self.points, "w", encoding="utf-8") as f:
                    f.write("\n".join(lines) + "\n")
                result = self.call()
                self.assertEqual(result.returncode, 1, (bad, field, result.stdout))
                self.assertIn(f"line 3: {expect} must be finite numbers", result.stdout)
                self.assertEqual(os.listdir(self.tmp.name), ["points.csv"])

    def test_thresholds_must_be_finite_and_not_negative(self):
        write_points(self.points, *synthetic())
        for flag in ("--max-residual-mm", "--max-rotation-deg"):
            for bad in ("nan", "inf", "-1"):
                result = self.call(flag, bad)
                self.assertEqual(result.returncode, 2, (flag, bad))
                self.assertIn(f"argument {flag}: ", result.stderr)
                self.assertIn("finite number, 0 or more", result.stderr)
        self.assertEqual(os.listdir(self.tmp.name), ["points.csv"])

    def test_bad_input_is_an_error_line_and_writes_nothing(self):
        write_points(self.points, *synthetic())
        for args, expect in ((("--scale", "25000"), "error: --scale"), (("--sheet", "a4"), "error: --sheet")):
            argv = ["--points", self.points, "--scale", "1:25000", "--sheet", "297x210", "--out", self.out]
            argv[argv.index(args[0]) + 1] = args[1]
            result = run(*argv)
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertIn(expect, result.stdout)
        missing = run("--points", os.path.join(self.tmp.name, "nope.csv"), "--scale", "1:25000", "--sheet", "297x210", "--out", self.out)
        self.assertEqual(missing.returncode, 1)
        self.assertIn("error: cannot read", missing.stdout)
        for text, expect in (("id,x_mm,y_mm\np,1,2\n", "needs the columns id,x_mm,y_mm,X,Y"),
                             ("id,x_mm,y_mm,X,Y\np,1,2,3,x\n", "line 2: X and Y"),
                             ("id,x_mm,y_mm,X,Y\np,1,2,3,4\nq,5,6,7,8\n", "at least 3 control points")):
            with open(self.points, "w", encoding="utf-8") as f:
                f.write(text)
            result = self.call()
            self.assertEqual(result.returncode, 1, text)
            self.assertIn("error: ", result.stdout)
            self.assertIn(expect, result.stdout)
        self.assertEqual(os.listdir(self.tmp.name), ["points.csv"])

    def test_a_write_that_fails_is_an_error_line_not_a_traceback(self):
        for name, points, target in (("frame.json", synthetic(), self.out), ("frame.rejected.json", synthetic(10000.0, 5.0), self.rejected)):
            with self.subTest(name):
                write_points(self.points, *points)
                os.mkdir(target)                                        # a folder where the file should go: open() fails
                result = self.call()
                os.rmdir(target)
                self.assertEqual(result.returncode, 1, result.stdout)
                self.assertTrue(result.stdout.startswith(f"error: cannot write {target}: "), result.stdout)       # the OS words the rest
                self.assertNotIn("Traceback", result.stderr)

    def test_a_folder_that_cannot_be_made_is_an_error_line_too(self):
        write_points(self.points, *synthetic())
        result = run("--points", self.points, "--scale", "1:25000", "--sheet", "297x210", "--out", os.path.join(self.points, "x", "frame.json"))
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertTrue(result.stdout.startswith(f"error: cannot write {os.path.join(self.points, 'x', 'frame.json')}: "), result.stdout)
        self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
