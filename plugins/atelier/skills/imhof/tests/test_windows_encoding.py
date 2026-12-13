"""The token scripts run where Python's default encoding is not UTF-8, as on Windows before Python 3.15.

Windows (Dec 2026): the scripts printed "→" and "—" to a pipe in cp1252 and stopped with UnicodeEncodeError, and
they read and wrote tokens.json in the locale encoding. The test runs them under an ASCII locale, which is stricter
than cp1252, on tokens with umlauts.
Run: python3 -m unittest discover -s tests
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(HERE, "..", "scripts")
FIXTURE = os.path.join(HERE, "fixtures", "tailored.json")

ASCII_ENV = {k: v for k, v in os.environ.items() if k not in ("PYTHONIOENCODING", "PYTHONUTF8")}
ASCII_ENV.update(LC_ALL="C", LANG="C", PYTHONUTF8="0", PYTHONCOERCECLOCALE="0")


def run(script: str, *args):
    return subprocess.run([sys.executable, os.path.join(SCRIPTS, script), *args],
                          capture_output=True, env=ASCII_ENV)


class AsciiLocaleTest(unittest.TestCase):
    def test_token_scripts_keep_umlauts(self):
        with open(FIXTURE, encoding="utf-8") as f:
            data = json.load(f)
        data["$description"] = "Feldkarte für Grünland — Größe A3"
        data["$extensions"]["de.sternprodukt"]["name"] = "Gut Bösel"
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "tokens.json")
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False)
            for script, *args in (
                ("build_tokens.py", path, "--out", os.path.join(tmp, "build"), "--check"),
                ("steps.py", path, "--out", os.path.join(tmp, "build"), "--source"),
                ("match_colors.py", path, "--out", os.path.join(tmp, "build")),
                ("build_specimens.py", path, "--out", os.path.join(tmp, "project")),
            ):
                with self.subTest(script=script):
                    result = run(script, *args)
                    self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", "replace"))
            with open(os.path.join(tmp, "project", "tokens.json"), encoding="utf-8") as f:
                self.assertIn("Gut Bösel", f.read())


if __name__ == "__main__":
    unittest.main()
