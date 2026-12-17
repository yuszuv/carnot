"""make_models.py: the processing model the skill ships, assets/models/prepare_layer.model3 (E6).

Run: python3 -m unittest tests.test_models -v   (from the skill folder)

The model file is generated and checked in: a rebuild must give the same bytes, so a change to make_models.py that is not
followed by `make_models.py --out assets/models` fails here. Skips without QGIS. What the model does to data is tested
through run_steps.py in test_run_steps.py.

For a Ruby reader: unittest is Minitest; `self.assertEqual(a, b)` is `assert_equal b, a`; `subprocess.run` is
`Open3.capture3`; `with tempfile.TemporaryDirectory() as tmp:` is `Dir.mktmpdir { |tmp| … }`.
"""
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from qgis_test import QGIS_TIMEOUT, SCRIPTS, needs_qgis  # noqa: E402
import qgis_run  # noqa: E402

MODEL = os.path.join(os.path.dirname(HERE), "assets", "models", "prepare_layer.model3")


class ModelFileTest(unittest.TestCase):
    @needs_qgis
    def test_model_file_is_rebuilt_identically(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = subprocess.run([*qgis_run.find_qgis_python(), os.path.join(SCRIPTS, "make_models.py"), "--out", tmp],
                                    capture_output=True, encoding="utf-8", timeout=QGIS_TIMEOUT)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(os.listdir(tmp), ["prepare_layer.model3"])
            self.assertIn(f"wrote {os.path.join(tmp, 'prepare_layer.model3')}", result.stdout)
            with open(os.path.join(tmp, "prepare_layer.model3"), "rb") as f:
                built = f.read()
        with open(MODEL, "rb") as f:
            self.assertEqual(built, f.read(), "run make_models.py --out assets/models and check the file in")

    def test_the_checked_in_model_names_its_parameters_and_steps(self):
        with open(MODEL, encoding="utf-8") as f:
            text = f.read()
        for name in ("INPUT", "CRS", "EXTENT", "FILTER", "SIMPLIFY"):
            self.assertIn(f'<Option name="{name}" type="Map">', text, name)
        for alg in ("reprojectlayer", "extractbyextent", "extractbyexpression", "simplifygeometries"):
            self.assertEqual(text.count(f'<Option name="alg_id" type="QString" value="native:{alg}"/>'), 1, alg)
        self.assertIn('<Option name="name" type="QString" value="OUTPUT"/>', text)      # the output run_steps fills


if __name__ == "__main__":
    unittest.main()
