"""Tests for `make package`: which files go into the zip for the Claude app. Run: python3 -m unittest discover -s tests

The skill folder is copied to a temp dir and packaged there; the real folder's dist/ is never touched.
For a Ruby reader: subprocess.run is Open3.capture3; shutil.copytree is FileUtils.cp_r.
"""
import os
import shutil
import subprocess
import tempfile
import unittest
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.normpath(os.path.join(HERE, ".."))


@unittest.skipUnless(shutil.which("zip") and shutil.which("make"), "needs zip and make")
class PackageTest(unittest.TestCase):
    def test_package_leaves_out_stray_photos(self):
        with tempfile.TemporaryDirectory() as tmp:
            clone = os.path.join(tmp, "imhof")
            shutil.copytree(SKILL, clone, ignore=shutil.ignore_patterns("dist", "__pycache__", ".git"))
            os.makedirs(os.path.join(clone, "evals", "x"))
            os.makedirs(os.path.join(clone, "assets", "stray"))
            strays = ["evals/x/IMG.JPG", "evals/x/photo.Jpeg", "assets/stray/scan.png", "assets/stray/phone.HEIC"]
            for name in strays + ["evals/x/notes.md"]:
                with open(os.path.join(clone, name), "wb") as f:
                    f.write(b"x")
            result = subprocess.run(["make", "package"], cwd=clone, capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(result.returncode, 0, result.stderr)
            with zipfile.ZipFile(os.path.join(clone, "dist", "imhof.skill")) as z:
                names = z.namelist()
            for name in strays:
                self.assertFalse(any(n.endswith(name) for n in names), f"{name} is in the package")
            self.assertTrue(any(n.endswith("evals/x/notes.md") for n in names))
            # photos that are eval fixtures (evals/*/files/) stay: the evals need them
            self.assertTrue(any(n.endswith("evals/faded-photo-restore/files/overall.jpg") for n in names))
            self.assertTrue(any(n.endswith("scripts/glare.py") for n in names))


if __name__ == "__main__":
    unittest.main()
