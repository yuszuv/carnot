"""The scenario evals of kanevas (evals/<case>/): each one is a complete case, and its place-files.sh puts the run folder together.

Run: python3 -m unittest tests.test_evals -v   (from the skill folder)

A case is case.yaml (schema_version, name, context.scaffold_script, expected_outcome), prompt.md and graders/NN-<slug>.md, one
check per file. The test reads them; it does not run an executor or a grader.
For a Ruby reader: yaml.safe_load is YAML.safe_load; glob.glob is Dir.glob.
"""
import glob
import os
import re
import stat
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
EVALS = os.path.join(SKILL, "evals")
sys.path.insert(0, HERE)
import make_fixture  # noqa: E402

try:
    import yaml
except ImportError:                                  # the Python of the machine without PyYAML: the cases cannot be read
    yaml = None
CASES = sorted(os.path.dirname(path) for path in glob.glob(os.path.join(EVALS, "*", "case.yaml")))
GRADER = re.compile(r"\A---\ntype: llm\nfocus: trace\nweight: \d+\n---\n\n\S", re.S)


def read(path: str) -> str:
    with open(path, encoding="utf-8") as f:
        return f.read()


@unittest.skipUnless(yaml, "PyYAML not installed")
class EvalLayoutTest(unittest.TestCase):
    def test_the_three_cases_are_there(self):
        self.assertEqual(["legacy-tokens", "sheet-from-mini", "town-plan-from-mini"], [os.path.basename(case) for case in CASES])

    def test_every_case_parses_and_names_its_script(self):
        for case in CASES:
            with self.subTest(case=os.path.basename(case)):
                data = yaml.safe_load(read(os.path.join(case, "case.yaml")))
                self.assertEqual("1.1", data["schema_version"])
                self.assertEqual(os.path.basename(case), data["name"])
                self.assertTrue(data["expected_outcome"].strip())
                script = os.path.join(case, data["context"]["scaffold_script"])
                self.assertTrue(os.path.isfile(script), script)
                self.assertTrue(os.stat(script).st_mode & stat.S_IXUSR, f"{script} is not executable")

    def test_every_case_has_a_prompt_and_numbered_graders(self):
        for case in CASES:
            with self.subTest(case=os.path.basename(case)):
                prompt = read(os.path.join(case, "prompt.md"))
                self.assertTrue(prompt.startswith("---\ntags: [kanevas]\n"), "front matter with the tag")
                self.assertIn("Input files:", prompt)
                names = sorted(os.listdir(os.path.join(case, "graders")))
                self.assertGreaterEqual(len(names), 4)
                self.assertEqual([f"{n:02d}" for n in range(1, len(names) + 1)], [name[:2] for name in names], "numbered 01, 02, …")
                for name in names:
                    self.assertRegex(name, r"\A\d\d-[a-z0-9-]+\.md\Z")
                    self.assertRegex(read(os.path.join(case, "graders", name)), GRADER, name)


def place(case: str, folder: str) -> list:
    """Run the case's place-files.sh in `folder`; the sorted names found there."""
    result = subprocess.run([os.path.join(EVALS, case, "place-files.sh")], cwd=folder, capture_output=True, text=True)
    if result.returncode:
        raise AssertionError(result.stdout + result.stderr)
    return sorted(os.listdir(folder))


@unittest.skipUnless(yaml, "PyYAML not installed")
class PlaceFilesTest(unittest.TestCase):
    @unittest.skipUnless(make_fixture.OSGEO, "osgeo not installed")
    def test_sheet_from_mini_writes_the_fixture_the_geopackage_and_the_hand_work(self):
        with tempfile.TemporaryDirectory() as tmp:
            found = place("sheet-from-mini", tmp)
            self.assertEqual(["data-sources.yaml", "meine-karte.qgz", "mini.gpkg", "symbols", "tokens.json"], found)
            self.assertEqual(read(os.path.join(SKILL, "tests", "fixtures", "mini", "tokens.json")), read(os.path.join(tmp, "tokens.json")))
            self.assertGreater(os.path.getsize(os.path.join(tmp, "mini.gpkg")), 0)
            marked = subprocess.run(["unzip", "-p", os.path.join(tmp, "meine-karte.qgz"), "meine-karte.qgs"], capture_output=True, text=True)
            self.assertIn("hand work of the user", marked.stdout)

    @unittest.skipUnless(make_fixture.OSGEO, "osgeo not installed")
    def test_town_plan_from_mini_places_the_same_folder_as_sheet_from_mini(self):
        with tempfile.TemporaryDirectory() as plan, tempfile.TemporaryDirectory() as sheet:
            self.assertEqual(place("sheet-from-mini", sheet), place("town-plan-from-mini", plan))

    def test_the_tutorial_and_handover_graders_say_what_0_11_builds(self):
        """The 0.10 grader named the tutorial and the handover as open (0.11); now the tutorial is built and unchecked, the handover is not asked."""
        for case in ("sheet-from-mini", "town-plan-from-mini"):
            names = os.listdir(os.path.join(EVALS, case, "graders"))
            self.assertEqual(1, len([n for n in names if "unchecked" in n]), case)
            self.assertEqual(1, len([n for n in names if "no-handover" in n]), case)
            for name in names:
                text = read(os.path.join(EVALS, case, "graders", name))
                self.assertNotIn("0.11", text, f"{case}/{name}: no 'open, in 0.11' left")
            self.assertNotIn("as open (0.11)", read(os.path.join(EVALS, case, "case.yaml")))

    def test_legacy_tokens_writes_a_file_without_a_format_version(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(["tokens.json"], place("legacy-tokens", tmp))
            self.assertNotIn("formatVersion", read(os.path.join(tmp, "tokens.json")))

    def test_legacy_tokens_are_refused_by_build_assets(self):
        """The premise of the case: build_assets.py refuses the placed file (exit 1, a 0.x file, nothing written). No QGIS needed."""
        with tempfile.TemporaryDirectory() as tmp:
            place("legacy-tokens", tmp)
            result = subprocess.run([sys.executable, os.path.join(SKILL, "scripts", "build_assets.py"), os.path.join(tmp, "tokens.json"),
                                     "--out", os.path.join(tmp, "design", "build")], capture_output=True, text=True)
            self.assertEqual(1, result.returncode, result.stdout + result.stderr)
            self.assertIn("0.x file", result.stdout)
            self.assertIn("Migrating a project", result.stdout)
            self.assertEqual(["tokens.json"], sorted(os.listdir(tmp)), "nothing written")

    def test_the_prompt_input_files_match_what_is_placed(self):
        listed = {"legacy-tokens": ["tokens.json"],
                  "sheet-from-mini": ["tokens.json", "symbols/", "data-sources.yaml", "mini.gpkg", "meine-karte.qgz"],
                  "town-plan-from-mini": ["tokens.json", "symbols/", "data-sources.yaml", "mini.gpkg", "meine-karte.qgz"]}
        for case, names in listed.items():
            line = next(l for l in read(os.path.join(EVALS, case, "prompt.md")).splitlines() if l.startswith("Input files:"))
            self.assertEqual(names, [n.strip() for n in line.removeprefix("Input files:").split(",")], case)


if __name__ == "__main__":
    unittest.main()
