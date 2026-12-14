"""frame_fit.py: a synthetic map in TM 12° E is found at its scale, with no rotation.

Landpartie (Dec 2026): the poster's own scale bar read 1:506 000, the content was 1:436 000.
Skipped without pyproj (requirements.txt). Run: python3 -m unittest discover -s tests
"""
import contextlib
import importlib.util
import io
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
HAS_PYPROJ = importlib.util.find_spec("pyproj") is not None


WORLD_POINTS = [(-170, 65), (-120, 35), (-75, -10), (-5, 40), (30, -25), (80, 15), (120, 45), (150, -35)]


def sheet_points(proj, lonlat, scale, rotation_deg=0.0):
    """Sheet coordinates (mm) of lon/lat points: pyproj forward, then a known similarity transform (scale, rotation, shift)."""
    import math
    from pyproj import Transformer
    T = Transformer.from_crs(4326, f"{proj} +datum=WGS84 +units=m +no_defs", always_xy=True)
    xy = [T.transform(*p) for p in lonlat]
    k, c, s = 1000 / scale, math.cos(math.radians(rotation_deg)), math.sin(math.radians(rotation_deg))
    return [(k * (c * (x - xy[0][0]) + s * (y - xy[0][1])) + 120.0, k * (s * (x - xy[0][0]) - c * (y - xy[0][1])) + 90.0)
            for x, y in xy]


def point_args(lonlat, uv):
    args = []
    for i, ((lon, lat), (u, v)) in enumerate(zip(lonlat, uv)):
        args += ["--point", f"P{i}={u:.4f},{v:.4f},{lon},{lat}"]
    return args


def run_main(*args):
    import frame_fit
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        frame_fit.main(list(args))
    return out.getvalue()


class NoInverse:
    """Stands in for pyproj.Transformer where a projected CRS cannot be turned back into lon/lat (Winkel Tripel in older PROJ)."""

    def __init__(self, how):
        self.how = how

    def from_crs(self, src, dst, **kw):
        from pyproj import Transformer
        if dst != 4326:
            return Transformer.from_crs(src, dst, **kw)
        how = self.how

        class Inverse:
            def transform(self, x, y):
                if how == "raises":
                    raise RuntimeError("no inverse")
                return (float("inf"), float("inf")) if how == "inf" else (float("nan"), float("nan"))
        return Inverse()


@unittest.skipUnless(HAS_PYPROJ, "pyproj not installed")
class FrameFitTest(unittest.TestCase):
    def test_finds_scale_and_zero_rotation(self):
        import frame_fit
        from pyproj import Transformer
        tm = "+proj=tmerc +lat_0=0 +lon_0=12 +k=1 +x_0=500000 +y_0=0 +ellps=GRS80 +units=m +no_defs"
        T = Transformer.from_crs(4326, tm, always_xy=True)
        lonlat = [(12.81, 52.93), (14.55, 52.34), (14.33, 51.75), (13.37, 52.52)]
        xy = [T.transform(*p) for p in lonlat]
        k, x0, y0 = 1000 / 436000, 100.0, 50.0
        uv = [(k * (x - xy[0][0]) + x0, -k * (y - xy[0][1]) + y0) for x, y in xy]
        scale, rot, res = frame_fit.fit(xy, uv)
        self.assertAlmostEqual(scale, 436000, delta=5)
        self.assertAlmostEqual(rot, 0, delta=1e-6)
        self.assertLess(max(abs(d) for r in res for d in r), 1e-3)

    def test_candidates_without_world_keep_the_tm_scan(self):
        import frame_fit
        cands = frame_fit.candidates(False, "10:12:1")
        self.assertEqual([k for k in cands if k.startswith("TM")], ["TM 10° E", "TM 11° E", "TM 12° E"])
        self.assertIn("EPSG:25832 (UTM 32N)", cands)
        self.assertFalse(any("lon_0=" in k for k in cands))

    def test_candidates_with_world_are_projection_times_meridian(self):
        import frame_fit
        cands = frame_fit.candidates(True, "-10:10:10")
        self.assertEqual(len(cands), len(frame_fit.WORLD) * 3)
        self.assertEqual(cands["Robinson lon_0=10"], "+proj=robin +lon_0=10 +datum=WGS84 +units=m +no_defs")
        self.assertEqual(cands["Plate Carrée lon_0=-10"], "+proj=eqc +lon_0=-10 +datum=WGS84 +units=m +no_defs")

    def test_world_robinson_found(self):
        uv = sheet_points("+proj=robin +lon_0=0", WORLD_POINTS, 30_000_000)
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "fit.json")
            run_main("--world", *point_args(WORLD_POINTS, uv), "--json", path)
            with open(path, encoding="utf-8") as f:
                best = json.load(f)["best"]
        self.assertTrue(best["projection"].startswith("Robinson lon_0=0"), best["projection"])
        self.assertAlmostEqual(best["scale"], 30_000_000, delta=30_000_000 * 0.005)
        self.assertLess(abs(best["rotation_deg"]), 0.1)

    def test_pacific_centred_map(self):
        lonlat = [(-170, 60), (-170, -20), (110, 55), (120, -30), (-170, 20), (150, 0)]
        uv = sheet_points("+proj=mill +lon_0=150", lonlat, 40_000_000)
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "fit.json")
            run_main("--world", *point_args(lonlat, uv), "--json", path)
            with open(path, encoding="utf-8") as f:
                best = json.load(f)["best"]
        self.assertTrue(best["projection"].startswith("Miller lon_0=150"), best["projection"])

    def test_world_frame_without_inverse_does_not_crash(self):
        # Winkel Tripel has no inverse in PROJ (newer PROJ approximates one): the frame still comes out
        import frame_fit
        uv = sheet_points("+proj=wintri +lon_0=0", WORLD_POINTS, 30_000_000)
        args = ["--world", "--world-meridians=-10:10:10", *point_args(WORLD_POINTS, uv), "--scale", "30000000"]
        for how in ("raises", "inf", "nan"):
            with self.subTest(inverse=how), tempfile.TemporaryDirectory() as tmp:
                path = os.path.join(tmp, "fit.json")
                with mock.patch.object(frame_fit, "Transformer", NoInverse(how)):
                    text = run_main(*args, "--json", path)
                with open(path, encoding="utf-8") as f:
                    out = json.load(f)
                self.assertTrue(out["best"]["projection"].startswith("Winkel Tripel lon_0=0"), out["best"]["projection"])
                frame = out["frame"]
                self.assertIsNone(frame["centre_lonlat"])
                self.assertEqual(len(frame["centre_projected_m"]), 2)
                self.assertTrue(all(isinstance(v, float) for v in frame["centre_projected_m"]))
                self.assertIn("no inverse", text)
        with self.subTest(inverse="the installed PROJ"), tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "fit.json")
            run_main(*args, "--json", path)
            with open(path, encoding="utf-8") as f:
                frame = json.load(f)["frame"]
            self.assertTrue(frame["centre_lonlat"] is None or len(frame["centre_lonlat"]) == 2)

    def test_frame_with_inverse_keeps_centre_lonlat(self):
        lonlat = [(12.81, 52.93), (14.55, 52.34), (14.33, 51.75), (13.37, 52.52)]
        uv = sheet_points("+proj=tmerc +lat_0=0 +lon_0=12 +k=1 +x_0=500000 +y_0=0 +ellps=GRS80", lonlat, 436_000)
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "fit.json")
            run_main(*point_args(lonlat, uv), "--scale", "436000", "--json", path)
            with open(path, encoding="utf-8") as f:
                frame = json.load(f)["frame"]
        self.assertEqual(len(frame["centre_lonlat"]), 2)
        self.assertNotIn("centre_projected_m", frame)

    def test_points_csv_combines_with_point(self):
        import frame_fit
        lonlat = [(-170, 65), (-75, -10), (-5, 40), (80, 15), (150, -35)]
        uv = sheet_points("+proj=robin +lon_0=0", lonlat, 30_000_000)
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = os.path.join(tmp, "points.csv")
            with open(csv_path, "w", encoding="utf-8") as f:
                f.write("name,u_mm,v_mm,lon,lat\n")
                for i in (1, 2, 3, 4):
                    f.write(f"Kap {i},{uv[i][0]:.4f},{uv[i][1]:.4f},{lonlat[i][0]},{lonlat[i][1]}\n")
            rows = frame_fit.read_points(csv_path)
            self.assertEqual(rows[0], ("Kap 1", round(uv[1][0], 4), round(uv[1][1], 4), -75.0, -10.0))
            json_path = os.path.join(tmp, "fit.json")
            run_main("--world", "--points", csv_path, *point_args(lonlat[:1], uv[:1]), "--json", json_path)
            with open(json_path, encoding="utf-8") as f:
                out = json.load(f)
        self.assertEqual(len(out["points"]), 5)
        self.assertEqual(out["points"][0]["name"], "Kap 1")      # CSV rows first, then --point
        self.assertTrue(out["best"]["projection"].startswith("Robinson lon_0=0"), out["best"]["projection"])

    def test_two_points_in_all_are_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = os.path.join(tmp, "points.csv")
            with open(csv_path, "w", encoding="utf-8") as f:
                f.write("name,u_mm,v_mm,lon,lat\nA,10,10,10,50\nB,50,40,20,45\n")
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as cm:
                run_main("--points", csv_path)
            self.assertEqual(cm.exception.code, 2)

    def test_points_csv_with_a_wrong_header_is_refused(self):
        import frame_fit
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = os.path.join(tmp, "points.csv")
            with open(csv_path, "w", encoding="utf-8") as f:
                f.write("name,x,y,lon,lat\nA,10,10,10,50\n")
            with self.assertRaises(ValueError) as cm:
                frame_fit.read_points(csv_path)
            self.assertIn("name,u_mm,v_mm,lon,lat", str(cm.exception))

    def test_points_csv_with_a_byte_order_mark_is_read(self):
        import frame_fit
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = os.path.join(tmp, "points.csv")
            with open(csv_path, "w", encoding="utf-8-sig", newline="") as f:     # Excel and Notepad write a BOM first
                f.write("name,u_mm,v_mm,lon,lat\r\nQuellsee,10,10,10,50\r\n")
            self.assertEqual(frame_fit.read_points(csv_path), [("Quellsee", 10.0, 10.0, 10.0, 50.0)])


if __name__ == "__main__":
    unittest.main()
