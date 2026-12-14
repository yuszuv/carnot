"""Tests for build_tokens.py. Run: python3 -m unittest discover -s tests (from the skill folder).

For a Ruby reader: unittest is Minitest; `self.assertEqual(a, b)` is `assert_equal b, a`.
"""
import copy
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "..", "scripts", "build_tokens.py")
FIXTURE = os.path.join(HERE, "fixtures", "tailored.json")
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
from colorspace import hex_to_oklch  # noqa: E402


def build(data: dict, name: str = "report.md"):
    """Write data to a temp tokens.json, run build_tokens --check, return (exit code, stdout, the file `name`)."""
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "tokens.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f)
        out = os.path.join(tmp, "build")
        run = subprocess.run([sys.executable, SCRIPT, path, "--out", out, "--check"], capture_output=True, encoding="utf-8")
        with open(os.path.join(out, name), encoding="utf-8") as f:
            report = f.read()
        return run.returncode, run.stdout, report


def fixture() -> dict:
    with open(FIXTURE, encoding="utf-8") as f:
        return json.load(f)


class StepsTest(unittest.TestCase):
    def test_alias_widths_and_casing(self):
        code, out, xml = build(fixture(), "qgis-symbols.xml")
        self.assertEqual(code, 0, out)
        self.assertIn('value="0.5"', xml)     # the line: {size.stroke.regular}
        self.assertIn('value="0.8"', xml)     # the casing: 0.5 + 2 × 0.15

    def test_alias_to_nothing_fails(self):
        data = fixture()
        data["symbol"]["track"]["$extensions"]["de.sternprodukt"]["symbol"]["layers"][1]["width"] = "{size.stroke.nothing}"
        code, out, _xml = build(data, "qgis-symbols.xml")
        self.assertEqual(code, 1)
        self.assertIn("not a number or a number alias", out)

    def test_steps_in_css(self):
        code, out, css = build(fixture(), "tokens.css")
        self.assertIn("--size-stroke-hairline: 0.15mm;", css)


class TailoringTest(unittest.TestCase):
    def test_fixture_passes(self):
        code, out, report = build(fixture())
        self.assertEqual(code, 0, out)
        self.assertIn("| source.palette.red | drop |", report)
        self.assertIn("Decided by assumption", report)

    def test_source_is_not_an_output(self):
        code, out, _report = build(fixture())
        self.assertIn("(1 symbols)", out)   # track only; scale-bar is special, source.symbol.street is skipped

    def test_missing_decision_fails(self):
        data = fixture()
        decisions = data["$extensions"]["de.sternprodukt"]["tailoring"]["decisions"]
        data["$extensions"]["de.sternprodukt"]["tailoring"]["decisions"] = decisions[:1] + decisions[2:]
        code, out, _report = build(data)
        self.assertEqual(code, 1)
        self.assertIn("source.palette.red: no tailoring decision", out)

    def test_target_must_exist(self):
        data = copy.deepcopy(fixture())
        data["$extensions"]["de.sternprodukt"]["tailoring"]["decisions"][2]["to"] = "symbol.nothing"
        code, out, _report = build(data)
        self.assertEqual(code, 1)
        self.assertIn("'to' symbol.nothing does not exist", out)

    def test_unknown_decision_fails(self):
        data = fixture()
        data["$extensions"]["de.sternprodukt"]["tailoring"]["decisions"][0]["decision"] = "maybe"
        code, out, _report = build(data)
        self.assertEqual(code, 1)

    def test_contrast_failure(self):
        data = fixture()
        data["palette"]["paper"]["$value"] = {"colorSpace": "oklch", "components": [0.4, 0.04, 289], "hex": "#4b4863"}
        code, out, _report = build(data)
        self.assertEqual(code, 1)
        self.assertIn("contrast", out)


def with_paper(value) -> dict:
    data = fixture()
    data["palette"]["paper"]["$value"] = value
    return data


class AliasToneTest(unittest.TestCase):
    def test_role_alias_to_source_tone(self):
        data = fixture()
        data["role"]["map"]["track"]["$value"] = "{source.palette.violet}"
        code, out, css = build(data, "tokens.css")
        self.assertEqual(code, 0, out)
        self.assertRegex(css, r"--role-map-track: #[0-9a-f]{6};")
        self.assertNotIn("var(--source-", css)
        _code, _out, typ = build(data, "tokens.typ")
        self.assertNotIn('palette.at("?")', typ)
        self.assertIn('"map.track": rgb("#3c3955")', typ)

    def test_role_alias_to_plain_hex_tone(self):
        data = with_paper("#f6f5f2")
        data["role"]["map"]["bg"] = {"$type": "color", "$value": "{palette.paper}"}
        code, out, css = build(data, "tokens.css")
        self.assertEqual(code, 0, out)
        self.assertIn("--role-map-bg: var(--palette-paper);", css)
        self.assertIn("--palette-paper: #f6f5f2;", css)
        _code, _out, typ = build(data, "tokens.typ")
        self.assertIn('palette.at("paper")', typ)

    def test_short_hex_palette_passes(self):
        code, out, gpl = build(with_paper("#FFF"), "palette.gpl")
        self.assertEqual(code, 0, out)
        self.assertIn("255 255 255", gpl)

    def test_full_alpha_hex_passes(self):
        code, out, css = build(with_paper("#F6F5F2FF"), "tokens.css")
        self.assertEqual(code, 0, out)
        self.assertIn("--palette-paper: #f6f5f2;", css)

    def test_alpha_palette_fails(self):
        code, out, report = build(with_paper("#f6f5f280"))
        self.assertNotEqual(code, 0)
        self.assertIn("alpha", out)
        self.assertIn("alpha", report)
        self.assertNotIn("Traceback", out)


def restored_tone(hex_: str = "#4a4670", source: str = "violet") -> dict:
    """A tone as restore_colors.py --into writes it: the layout of source.palette.*, plus from and evidence."""
    lightness, chroma, hue = hex_to_oklch(hex_)
    return {"$type": "color",
            "$value": {"colorSpace": "oklch", "components": [round(float(lightness), 3), round(float(chroma), 3),
                                                             round(float(hue), 1)], "hex": hex_},
            "$extensions": {"de.sternprodukt": {
                "status": "derived", "from": "{source.palette." + source + "}", "clipped": False,
                "evidence": {"method": "ink fade model", "references": ["heading"],
                             "residual_dE_ok": {"median": 0.01, "max": 0.02}, "outliers": []}}}}


def with_restored(**tones) -> dict:
    data = fixture()
    data["restored"] = {"palette": tones or {"violet": restored_tone()}}
    return data


def ours(data: dict) -> dict:
    return data["$extensions"]["de.sternprodukt"]


class RestoredTest(unittest.TestCase):
    def test_valid_group_passes_and_is_reported(self):
        code, out, report = build(with_restored())
        self.assertEqual(code, 0, out)
        self.assertIn("## Restored palette", report)
        self.assertIn("| source.palette.violet | #3c3955 | #4a4670 |", report)

    def test_restored_needs_from(self):
        tone = restored_tone()
        del tone["$extensions"]["de.sternprodukt"]["from"]
        code, out, _report = build(with_restored(violet=tone))
        self.assertEqual(code, 1)
        self.assertRegex(out, r"restored\.palette\.violet.*from")

    def test_restored_from_must_exist(self):
        code, out, _report = build(with_restored(violet=restored_tone(source="nothing")))
        self.assertEqual(code, 1)
        self.assertIn("restored.palette.violet", out)
        self.assertIn("source.palette.nothing", out)

    def test_restored_needs_a_method(self):
        tone = restored_tone()
        del tone["$extensions"]["de.sternprodukt"]["evidence"]["method"]
        code, out, _report = build(with_restored(violet=tone))
        self.assertEqual(code, 1)
        self.assertRegex(out, r"restored\.palette\.violet.*method")

    def test_restored_status_and_hex_are_checked(self):
        tone = restored_tone()
        tone["$extensions"]["de.sternprodukt"]["status"] = "guessed"
        tone["$value"]["hex"] = "#00ff00"
        code, out, _report = build(with_restored(violet=tone))
        self.assertEqual(code, 1)
        self.assertIn("status missing or unknown", out)
        self.assertIn("disagrees with its OKLCH", out)

    def test_restored_is_no_source_element(self):
        code, out, _report = build(with_restored(violet=restored_tone(), red=restored_tone("#c04a3c", "red")))
        self.assertEqual(code, 0, out)
        self.assertNotIn("restored.palette.violet: no tailoring decision", out)

    def test_keep_on_restored_tone_does_not_warn(self):
        data = with_restored()
        data["palette"]["violet"]["$value"] = "{restored.palette.violet}"
        code, out, _report = build(data)
        self.assertEqual(code, 0, out)
        self.assertNotIn("call it adapt", out)

    def test_keep_on_a_stronger_tone_still_warns(self):
        data = with_restored()
        data["palette"]["violet"]["$value"] = {"colorSpace": "oklch", "components": [0.3, 0.06, 289], "hex": "#2c2a46"}
        code, out, _report = build(data)
        self.assertIn("call it adapt", out)

    def test_keep_on_restored_tone_of_another_source_warns(self):
        data = with_restored(violet=restored_tone(source="red"))
        data["palette"]["violet"]["$value"] = "{restored.palette.violet}"
        _code, out, _report = build(data)
        self.assertIn("call it adapt", out)

    def test_restored_not_in_design_outputs(self):
        data = with_restored()
        for name in ("palette.gpl", "tokens.css", "maplibre-colors.json", "tokens.typ", "qgis-symbols.xml"):
            _code, _out, text = build(data, name)
            self.assertNotIn("4a4670", text.lower(), name)
            self.assertNotIn("restored", text.lower(), name)


class RestoredReportTest(unittest.TestCase):
    def test_outliers_recommendation_and_clipped_are_shown(self):
        tone = restored_tone()
        mine = tone["$extensions"]["de.sternprodukt"]
        mine["clipped"] = True
        mine["evidence"].update({"recommend_restored": False,
                                 "outliers": [{"name": "railway", "residual_dE_ok": 0.071},
                                              {"name": "heading", "residual_dE_ok": 0.052}]})
        code, out, report = build(with_restored(violet=tone))
        self.assertEqual(code, 0, out)
        self.assertIn("#4a4670 (clipped)", report)
        self.assertIn("Recommend restored for the design system: no", report)
        self.assertIn("railway (0.071), heading (0.052)", report)

    def test_reason_against_restored_is_shown(self):
        tone = restored_tone()
        tone["$extensions"]["de.sternprodukt"]["evidence"].update({
            "recommend_restored": False, "spare_references": 0, "references_per_ink": {"k": 1},
            "recommend_reason": "fewer than two strong references (coverage ≥ 0.5) for K: a factor with one is fitted exactly to it"})
        code, out, report = build(with_restored(violet=tone))
        self.assertEqual(code, 0, out)
        self.assertIn("Recommend restored for the design system: no", report)
        self.assertIn("every fitted ink in at least two strong references", report)
        self.assertIn("fewer than two strong references (coverage ≥ 0.5) for K", report)

    def test_report_reads_limits_from_evidence(self):
        tone = restored_tone()
        tone["$extensions"]["de.sternprodukt"]["evidence"].update({
            "recommend_restored": True, "outliers": [{"name": "railway", "residual_dE_ok": 0.081}],
            "limits": {"median": 0.04, "max": 0.08, "outlier": 0.07}})
        code, out, report = build(with_restored(violet=tone))
        self.assertEqual(code, 0, out)
        self.assertIn("median ≤ 0.04, max ≤ 0.08", report)
        self.assertIn("ΔE_OK > 0.07", report)
        self.assertNotIn("median ≤ 0.03", report)
        self.assertNotIn("ΔE_OK > 0.05", report)

    def test_report_without_limits_keeps_the_old_text(self):      # a file from 0.8 has no evidence.limits
        tone = restored_tone()
        tone["$extensions"]["de.sternprodukt"]["evidence"].update({"recommend_restored": True})
        code, out, report = build(with_restored(violet=tone))
        self.assertEqual(code, 0, out)
        self.assertIn("median ≤ 0.03, max ≤ 0.06", report)
        self.assertIn("ΔE_OK > 0.05", report)

    def test_paper_only_is_stated_and_assumed(self):
        tone = restored_tone()
        mine = tone["$extensions"]["de.sternprodukt"]
        mine["status"] = "assumed"
        mine["evidence"].update({"residual_dE_ok": {"median": None, "max": None}, "recommend_restored": False,
                                 "references": []})
        code, out, report = build(with_restored(violet=tone))
        self.assertEqual(code, 0, out)
        self.assertIn("no ink references; paper white point only", report)
        self.assertIn("Status: assumed", report)
        self.assertNotIn("None", report)


class RestoreRoundTripTest(unittest.TestCase):
    """restore_colors.py --into writes the group; build_tokens.py --check reads it back."""

    def run_restore(self, references: str) -> tuple:
        with tempfile.TemporaryDirectory() as tmp:
            tokens = os.path.join(tmp, "tokens.json")
            with open(tokens, "w", encoding="utf-8") as f:
                json.dump(fixture(), f)
            csv_path = os.path.join(tmp, "references.csv")
            with open(csv_path, "w", encoding="utf-8", newline="") as f:
                f.write("name,target_cmyk,target_hex,target_source,measured_hex,x,y,r\n" + references)
            restore = os.path.join(HERE, "..", "scripts", "restore_colors.py")
            run = subprocess.run([sys.executable, restore, "--references", csv_path, "--tokens", tokens,
                                  "--out", os.path.join(tmp, "restored"), "--into", tokens],
                                 capture_output=True, encoding="utf-8")
            self.assertEqual(run.returncode, 0, run.stderr)
            with open(tokens, encoding="utf-8") as f:
                return json.load(f)

    def test_fitted_group_passes_check(self):
        data = self.run_restore("paper,,,,#f2e8cf,,,\n"
                                "violet-ref,1 1 0 0.4,,spec,#5c5878,,,\n")
        self.assertIn("violet", data["restored"]["palette"])
        code, out, report = build(data)
        self.assertEqual(code, 0, out)
        self.assertIn("## Restored palette", report)
        self.assertRegex(report, r"Recommend restored for the design system: (yes|no)")
        self.assertIn("Fit residual", report)

    def test_paper_only_group_passes_check(self):
        data = self.run_restore("paper,,,,#f2e8cf,,,\n")
        self.assertEqual(data["restored"]["palette"]["violet"]["$extensions"]["de.sternprodukt"]["status"], "assumed")
        code, out, report = build(data)
        self.assertEqual(code, 0, out)
        self.assertIn("no ink references; paper white point only", report)
        self.assertNotIn("None", report)


class MapGeometryTest(unittest.TestCase):
    def with_map(self, **map_) -> dict:
        data = fixture()
        ours(data)["map"] = map_
        return data

    def test_surveyed_passes(self):
        code, out, _report = build(self.with_map(geometry="surveyed"))
        self.assertEqual(code, 0, out)

    def test_schematic_with_distortion_passes(self):
        code, out, _report = build(self.with_map(geometry="schematic", distortion="distances not to scale"))
        self.assertEqual(code, 0, out)

    def test_schematic_needs_distortion(self):
        for distortion in (None, "", "  "):
            with self.subTest(distortion=distortion):
                map_ = {"geometry": "schematic"}
                if distortion is not None:
                    map_["distortion"] = distortion
                code, out, _report = build(self.with_map(**map_))
                self.assertEqual(code, 1)
                self.assertIn("distortion", out)

    def test_unknown_geometry_fails(self):
        code, out, _report = build(self.with_map(geometry="sketchy"))
        self.assertEqual(code, 1)
        self.assertIn("geometry", out)

    def test_map_without_geometry_is_a_warning(self):
        # files from before 0.8 recorded map.scale (SKILL.md said so); in 0.8 geometry is not required yet
        code, out, report = build(self.with_map(scale="1:436000", projection="EPSG:25833"))
        self.assertEqual(code, 0, out)
        self.assertIn("! map.geometry", out)
        self.assertIn("map.geometry", report.split("## Problems")[1])

    def test_unknown_key_in_map_stays_quiet_but_a_wrong_type_fails(self):
        code, out, _report = build(self.with_map(geometry="surveyed", scale="1:25000"))
        self.assertEqual(code, 0, out)
        self.assertNotIn("map.", out)
        code, out, _report = build(self.with_map(geometry=None))
        self.assertEqual(code, 1)
        self.assertIn("geometry", out)


class OldFileTest(unittest.TestCase):
    def test_old_file_without_new_groups_still_passes(self):
        data = fixture()
        self.assertNotIn("restored", data)
        self.assertNotIn("map", ours(data))
        code, out, report = build(data)
        self.assertEqual(code, 0, out)
        self.assertNotIn("## Restored palette", report)


if __name__ == "__main__":
    unittest.main()
