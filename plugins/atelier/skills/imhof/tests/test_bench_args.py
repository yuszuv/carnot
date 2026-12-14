"""Tests for where bench/bench.sh looks for the photos. Run: python3 -m unittest discover -s tests

Every call stops at the photo folder check (exit 2), before claude is started.
For a Ruby reader: subprocess.run is Open3.capture3.
"""
import os
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.normpath(os.path.join(HERE, ".."))


def bench(*args, env=None):
    full_env = dict(os.environ)
    full_env.pop("IMHOF_PHOTOS", None)
    full_env.pop("IMHOF_PRUEFSTAND", None)
    full_env.update(env or {})
    return subprocess.run(
        ["bash", "bench/bench.sh", *args],
        cwd=SKILL, env=full_env, capture_output=True, text=True,
    )


class BenchPhotoFolderTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = self._tmp.name

    def test_pruefstand_gives_the_photo_folder(self):
        r = bench(env={"IMHOF_PRUEFSTAND": self.tmp})
        self.assertEqual(r.returncode, 2)
        self.assertIn(os.path.join(self.tmp, "neuruppin", "photos"), r.stderr)

    def test_pruefstand_follows_the_benchmark_name(self):
        r = bench("-n", "bensheim", env={"IMHOF_PRUEFSTAND": self.tmp})
        self.assertEqual(r.returncode, 2)
        self.assertIn(os.path.join(self.tmp, "bensheim", "photos"), r.stderr)

    def test_photos_variable_wins_over_pruefstand(self):
        r = bench(env={"IMHOF_PHOTOS": "/nonexistent-env", "IMHOF_PRUEFSTAND": self.tmp})
        self.assertEqual(r.returncode, 2)
        self.assertIn("/nonexistent-env", r.stderr)
        self.assertNotIn(self.tmp, r.stderr)

    def test_p_wins_over_both_variables(self):
        r = bench("-p", "/nonexistent-p",
                  env={"IMHOF_PHOTOS": "/nonexistent-env", "IMHOF_PRUEFSTAND": self.tmp})
        self.assertEqual(r.returncode, 2)
        self.assertIn("/nonexistent-p", r.stderr)
        self.assertNotIn("/nonexistent-env", r.stderr)

    def test_without_any_source_the_message_says_how_to_give_it(self):
        r = bench()
        self.assertEqual(r.returncode, 2)
        self.assertIn("IMHOF_PRUEFSTAND", r.stderr)

    def test_help_prints_the_whole_header_and_no_code(self):
        r = bench("-h")
        self.assertEqual(r.returncode, 0)
        self.assertIn("IMHOF_PRUEFSTAND", r.stdout)
        self.assertIn("Afterwards one line", r.stdout)
        self.assertNotIn("set -euo", r.stdout)


if __name__ == "__main__":
    unittest.main()
