"""frame_fit.py: a synthetic map in TM 12° E is found at its scale, with no rotation.

Landpartie (Dec 2026): the poster's own scale bar read 1:506 000, the content was 1:436 000.
Skipped without pyproj (requirements.txt). Run: python3 -m unittest discover -s tests
"""
import importlib.util
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
HAS_PYPROJ = importlib.util.find_spec("pyproj") is not None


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


if __name__ == "__main__":
    unittest.main()
