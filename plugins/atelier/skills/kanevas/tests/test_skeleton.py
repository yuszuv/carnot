"""Checks of the kanevas skill text: its frontmatter, its tools table, its references, and the finished rename.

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
TRIGGERS = ("mach diese Karte im Stil von", "bau die Karte aus diesem Stil", "Karte in QGIS aus tokens.json")
MAKE_TARGETS = ("make stage1", "make stage5", "make sheet", "make atlas", "make probe", "make frame", "make floors",
                "make check", "make fetch", "make prepare", "make tutorial", "make handover", "make vendor", "make style",
                "make tiles", "make glyphs", "make serve", "make evidence")
MAX_LINES = 500                 # SKILL.md stays short; details go into references/


def read(path: str) -> str:
    with open(path, encoding="utf-8") as f:
        return f.read()


def commands(folder: str) -> list:
    """The scripts of a folder that run as a command (they have a `__main__` block), as `name.py`."""
    return sorted(name for name in os.listdir(folder)
                  if name.endswith(".py") and 'if __name__ == "__main__"' in read(os.path.join(folder, name)))


def templates() -> list:
    """The template folders of the skill (`templates/<name>/`), sorted."""
    folder = os.path.join(SKILL, "templates")
    return sorted(name for name in os.listdir(folder) if os.path.isdir(os.path.join(folder, name)) and not name.startswith("__"))


def all_commands() -> list:
    """Every script that runs as a command: those of scripts/ and those of each template."""
    names = commands(os.path.join(SKILL, "scripts"))
    for template in templates():
        names += commands(os.path.join(SKILL, "templates", template))
    return sorted(set(names))


def frontmatter(path: str) -> dict:
    """Read the `key: value` lines between the two `---` lines of a SKILL.md (values with their quotes removed).
    One line per field: a description folded over several lines would be cut here, so keep it on one line."""
    with open(path, encoding="utf-8") as f:
        text = f.read()
    block = re.match(r"---\n(.*?)\n---\n", text, re.S).group(1)
    return {k: v.strip().strip('"') for k, v in (line.split(":", 1) for line in block.splitlines() if ":" in line)}


class SkeletonTest(unittest.TestCase):
    def test_frontmatter_names_kanevas(self):
        fm = frontmatter(os.path.join(SKILL, "SKILL.md"))
        self.assertEqual("kanevas", fm["name"])
        self.assertLessEqual(len(fm["description"].encode("utf-8")), 1024)

    def test_description_names_the_triggers_and_the_neighbours(self):
        description = frontmatter(os.path.join(SKILL, "SKILL.md"))["description"]
        for trigger in TRIGGERS:
            self.assertIn(trigger, description)
        self.assertIn("NOT for", description)
        for neighbour in ("imhof", "geodaten-quellen", "bildlook"):
            self.assertIn(neighbour, description.split("NOT for", 1)[1])
        self.assertNotIn("In development", description)

    def test_skill_names_every_command(self):
        """The tools table names every script that runs as a command, and the make targets of the templates."""
        text = read(os.path.join(SKILL, "SKILL.md"))
        for name in all_commands():
            self.assertIn(name, text, f"SKILL.md does not name {name}")
        for target in MAKE_TARGETS:
            self.assertIn(target, text, f"SKILL.md does not name {target}")

    def test_skill_names_every_template(self):
        """SKILL.md names every folder of templates/ as a --template, so a run finds it without listing the folder."""
        text = read(os.path.join(SKILL, "SKILL.md"))
        for template in templates():
            self.assertIn(f"--template {template}", text, f"SKILL.md does not scaffold {template}")

    def test_skill_stays_short(self):
        with open(os.path.join(SKILL, "SKILL.md"), encoding="utf-8") as f:
            self.assertLess(len(f.readlines()), MAX_LINES)

    def test_tools_table_matches_the_scripts(self):
        """references/tools.md has a row for every command of scripts/ and the templates, and no row for a script that
        is not there."""
        text = read(os.path.join(SKILL, "references", "tools.md"))
        rows = set(re.findall(r"^\| `(\w+\.py)", text, re.M))
        self.assertEqual(set(), set(all_commands()) - rows, "commands without a row in tools.md")
        present = set(os.listdir(os.path.join(SKILL, "scripts")))
        for template in templates():
            present |= set(os.listdir(os.path.join(SKILL, "templates", template)))
        self.assertEqual(set(), rows - present, "rows in tools.md for scripts that do not exist")

    def test_references_exist_and_are_named(self):
        """Every references/*.md that SKILL.md names exists, and every file in references/ is named there."""
        text = read(os.path.join(SKILL, "SKILL.md"))
        named = set(re.findall(r"references/([\w-]+\.md)", text))
        folder = os.path.join(SKILL, "references")
        present = set(os.listdir(folder)) if os.path.isdir(folder) else set()
        self.assertTrue(named, "SKILL.md names no reference")
        self.assertEqual(set(), named - present, "named but missing")
        self.assertEqual(set(), present - named, "present but not named in SKILL.md")

    def test_no_kartengestaltung_left(self):
        if not shutil.which("git") or not os.path.exists(os.path.join(REPO, ".git")):
            self.skipTest("not a git checkout")
        # wip/ is untracked, earlier CHANGELOG entries stay as they were, this file names the old name on purpose; the decision record names the old name on purpose
        run = subprocess.run(["git", "grep", "-l", OLD_NAME, "--", ":!wip", ":!**/CHANGELOG.md", ":!**/test_skeleton.py", ":!docs/entscheidungen.md"],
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
