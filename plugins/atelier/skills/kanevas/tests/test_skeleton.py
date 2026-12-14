"""Skeleton checks for the kanevas skill: its frontmatter and the finished rename.

Run: python3 -m unittest tests.test_skeleton -v   (from the skill folder)

For a Ruby reader: unittest is Minitest; `self.assertEqual(a, b)` is `assert_equal b, a`.
"""
import os
import re
import shutil
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
REPO = os.path.abspath(os.path.join(SKILL, "..", "..", "..", ".."))
sys.path.insert(0, os.path.join(SKILL, "scripts"))
OLD_NAME = "kartengestaltung"   # the name the skill had while it was planned


def frontmatter(path: str) -> dict:
    """Read the `key: value` lines between the two `---` lines of a SKILL.md (values with their quotes removed)."""
    with open(path, encoding="utf-8") as f:
        text = f.read()
    block = re.match(r"---\n(.*?)\n---\n", text, re.S).group(1)
    return {k: v.strip().strip('"') for k, v in (line.split(":", 1) for line in block.splitlines() if ":" in line)}


class SkeletonTest(unittest.TestCase):
    def test_frontmatter_names_kanevas(self):
        fm = frontmatter(os.path.join(SKILL, "SKILL.md"))
        self.assertEqual("kanevas", fm["name"])
        self.assertLessEqual(len(fm["description"].encode("utf-8")), 1024)

    def test_no_kartengestaltung_left(self):
        if not shutil.which("git") or not os.path.exists(os.path.join(REPO, ".git")):
            self.skipTest("not a git checkout")
        # wip/ is untracked, earlier CHANGELOG entries stay as they were, this file names the old name on purpose
        run = subprocess.run(["git", "grep", "-l", OLD_NAME, "--", ":!wip", ":!**/CHANGELOG.md", ":!**/test_skeleton.py"],
                             cwd=REPO, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual("", run.stdout, "old skill name still in:\n" + run.stdout)

    def test_shared_modules_import(self):
        """The three modules kanevas shares with imhof import side by side from scripts/."""
        import tokens_io, map_assets, colorspace  # noqa: F401  (the import is the test)
        self.assertTrue(callable(tokens_io.load) and callable(map_assets.maplibre_colors) and callable(colorspace.luma))
        self.assertEqual("tok_role_map_water", tokens_io.variable_name("role.map.water"))
        self.assertEqual("tok_size_stroke_extra_thin", tokens_io.variable_name("size.stroke.extra-thin"))
        self.assertEqual({"{palette.a}": "#000000", "{role.b}": "#ffffff"},
                         map_assets.maplibre_colors({"palette.a": "#000000"}, {"role.b": "#ffffff"}))


if __name__ == "__main__":
    unittest.main()
