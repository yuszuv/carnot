"""build_specimens.py fills the README tables between gen markers and appends the rights footer to --single-page.

Run: python3 -m unittest tests.test_specimens_readme -v   (from the skill folder)
"""
import copy
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "..", "scripts", "build_specimens.py")
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import build_specimens  # noqa: E402
from build_tokens import Tokens  # noqa: E402

EXT = "de.sternprodukt"
RIGHTS = "Public domain; scan by the Kieselbach archive & Co. - cite as \"Kieselbach 1887\""


def colour(hex_value, status="measured"):
    return {"$type": "color", "$value": {"colorSpace": "oklch", "components": [0.5, 0.05, 250], "hex": hex_value},
            "$extensions": {EXT: {"status": status, "evidence": "sampled | heading"}}}


def role(target):
    return {"$type": "color", "$value": "{palette.%s}" % target, "$description": "water bodies",
            "$extensions": {EXT: {"status": "assumed"}}}


def symbol(description, form, group, order, layers=None, **more):
    body = {"form": form, "layers": layers or [{"kind": "line", "width": 0.4, "color": "{role.map.water}"}]}
    if group is not None:
        body["group"] = group
    if order is not None:
        body["order"] = order
    body.update(more)
    return {"$description": description, "$extensions": {EXT: {"symbol": body}}}


def typo(weight, group=None, size="8pt", px=11):
    extension = {"printSize": size, "status": "derived", "sample": "Ab"}
    if group is not None:
        extension["group"] = group
    return {"$type": "typography",
            "$value": {"fontFamily": ["Source Sans 3", "sans-serif"], "fontWeight": weight,
                       "fontSize": {"value": px, "unit": "px"}, "lineHeight": 1.2},
            "$extensions": {EXT: extension}}


DATA = {
    "$extensions": {EXT: {
        "name": "Test",
        "source": {"title": "Atlas of Kieselbach", "publisher": "Brunnhagen Press", "year": "1887", "rights": RIGHTS},
        "assumptions": ["Sheet size A4 landscape - not measured", "Paper is unprinted"],
        "tailoring": {"decisions": [
            {"from": "source.palette.ink", "decision": "keep", "to": "palette.blue", "by": "user", "reason": "one ink | one style"},
            {"decision": "add", "to": "symbol.river", "by": "assumption", "reason": "no source river"},
        ]},
    }},
    "source": {"palette": {"ink": colour("#3366aa")}},
    "palette": {"paper": colour("#f4f4f4", "assumed"), "blue": colour("#3366aa")},
    "role": {"map": {"water": role("blue")}},
    "symbol": {"road": symbol("Road", "line", "Transport", 20), "lake": symbol("Lake", "area", "Water", 11,
                                                                               [{"kind": "fill", "color": "{role.map.water}"}]),
               "river": symbol("River", "line", "Water", 10)},
    "typography": {"place": typo(700, "Places"), "water": typo(400, "Water", "{size.type.s}"), "note": typo(400)},
    "size": {"type": {"s": {"$type": "number", "$value": 6.5, "$extensions": {EXT: {"unit": "pt"}}}}},
}

README = """# Test style

Hand-written character: one ink carries everything.

## Source
<!-- gen:source -->
old source text
<!-- /gen:source -->

## Colour
<!-- gen:palette -->
<!-- /gen:palette -->
<!-- gen:roles -->
<!-- /gen:roles -->

Hand-written principles stay.

## Lines and symbols
<!-- gen:symbols -->
<!-- /gen:symbols -->

## Type
<!-- gen:type -->
<!-- /gen:type -->

## Assumptions
<!-- gen:assumptions -->
<!-- /gen:assumptions -->

## Tailoring
<!-- gen:tailoring -->
<!-- /gen:tailoring -->

Hand-written measurement log note.
"""


def run_script(data, tmp, readme=None, *args, newline="\n"):
    """Run build_specimens.py in `tmp`; returns (completed process, README path, tokens path)."""
    tokens = os.path.join(tmp, "tokens.json")
    with open(tokens, "w", encoding="utf-8") as f:
        json.dump(data, f)
    path = os.path.join(tmp, "README.md")
    if readme is not None:
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(readme.replace("\n", newline))
    command = [sys.executable, SCRIPT, tokens, "--out", os.path.join(tmp, "project"), *args]
    if readme is not None:
        command += ["--readme", path]
    return subprocess.run(command, capture_output=True, encoding="utf-8"), path, tokens


def read_bytes(path):
    with open(path, "rb") as f:
        return f.read()


class ReadmeBlocksTest(unittest.TestCase):
    def test_blocks_filled_and_hand_text_kept(self):
        with tempfile.TemporaryDirectory() as tmp:
            run, path, _ = run_script(DATA, tmp, README)
            self.assertEqual(run.returncode, 0, run.stderr)
            text = read_bytes(path).decode("utf-8")
        for kept in ("Hand-written character: one ink carries everything.", "Hand-written principles stay.",
                     "Hand-written measurement log note.", "## Source", "<!-- gen:palette -->", "<!-- /gen:tailoring -->"):
            self.assertIn(kept, text)
        self.assertNotIn("old source text", text)
        # source: title, publisher, year, rights verbatim
        self.assertIn("Atlas of Kieselbach", text)
        self.assertIn("Brunnhagen Press", text)
        self.assertIn("1887", text)
        self.assertIn(RIGHTS, text)
        # palette: tone, hex, oklch, status, evidence (a pipe in a cell is escaped)
        self.assertIn("| `palette.paper` | #f4f4f4 | oklch(0.5 0.05 250) | assumed |", text)
        self.assertIn("sampled \\| heading", text)
        # roles: role -> tone
        self.assertIn("| `role.map.water` | `palette.blue` |", text)
        # symbols: by legend group, water (smallest order 10) before transport, rows by order, form, construction as text
        self.assertLess(text.index("**Water**"), text.index("**Transport**"))
        self.assertLess(text.index("River"), text.index("Lake"))
        self.assertIn("| River | line | 0.4 mm map.water (bottom → top) |", text)
        self.assertIn("fill map.water (bottom → top)", text)
        self.assertNotIn("<span", text)
        # type: role, family, cut, print size, screen px, group
        self.assertIn("| `place` | Source Sans 3 | Bold | 8pt | 11 px | Places |", text)
        self.assertIn("| `water` | Source Sans 3 | Regular | 6.5pt | 11 px | Water |", text)
        self.assertIn("| `note` | Source Sans 3 | Regular | 8pt | 11 px | Other |", text)
        # assumptions and tailoring
        self.assertIn("- Sheet size A4 landscape - not measured", text)
        self.assertIn("| source.palette.ink | keep | palette.blue | user | one ink \\| one style |", text)
        self.assertIn("| - | add | symbol.river | assumption | no source river |", text)
        self.assertIn("README: filled gen:source", run.stdout)

    def test_rerun_is_idempotent(self):
        for newline in ("\n", "\r\n"):
            with self.subTest(newline=repr(newline)), tempfile.TemporaryDirectory() as tmp:
                run, path, _ = run_script(DATA, tmp, README, newline=newline)
                self.assertEqual(run.returncode, 0, run.stderr)
                first = read_bytes(path)
                run, path, _ = run_script(DATA, tmp, None, "--readme", path)
                self.assertEqual(run.returncode, 0, run.stderr)
                self.assertEqual(read_bytes(path), first)
                if newline == "\r\n":
                    self.assertNotIn(b"\n", first.replace(b"\r\n", b""))     # every line break stayed CRLF
                else:
                    self.assertNotIn(b"\r", first)

    def test_unclosed_marker_leaves_readme_untouched(self):
        broken = README.replace("<!-- /gen:palette -->\n", "")
        with tempfile.TemporaryDirectory() as tmp:
            run, path, _ = run_script(DATA, tmp, broken)
            self.assertEqual(run.returncode, 1, run.stdout)
            self.assertEqual(read_bytes(path), broken.encode("utf-8"))
            self.assertIn("README: <!-- gen:palette --> has no <!-- /gen:palette -->; file left unchanged", run.stdout)

    def test_closing_marker_without_opening_leaves_readme_untouched(self):
        broken = README.replace("<!-- gen:roles -->\n", "")
        with tempfile.TemporaryDirectory() as tmp:
            run, path, _ = run_script(DATA, tmp, broken)
            self.assertEqual(run.returncode, 1, run.stdout)
            self.assertEqual(read_bytes(path), broken.encode("utf-8"))
            self.assertIn("<!-- /gen:roles --> has no <!-- gen:roles -->; file left unchanged", run.stdout)

    def test_open_marker_inside_another_block_is_unclosed(self):
        broken = "<!-- gen:palette -->\nmine\n<!-- gen:roles -->\n<!-- /gen:roles -->\n<!-- /gen:palette -->\n"
        with tempfile.TemporaryDirectory() as tmp:
            run, path, _ = run_script(DATA, tmp, broken)
            self.assertEqual(run.returncode, 1, run.stdout)
            self.assertEqual(read_bytes(path), broken.encode("utf-8"))

    def test_fenced_pair_stays_untouched(self):
        for fence in ("```", "~~~~", "```markdown"):
            with self.subTest(fence=fence), tempfile.TemporaryDirectory() as tmp:
                readme = (f"# Mine\n\n{fence}\n<!-- gen:roles -->\nexample text\n<!-- /gen:roles -->\n{fence.removesuffix("markdown")}\n\n"
                          "<!-- gen:roles -->\n<!-- /gen:roles -->\n")
                run, path, _ = run_script(DATA, tmp, readme)
                self.assertEqual(run.returncode, 0, run.stdout)
                text = read_bytes(path).decode("utf-8")
                self.assertIn(f"{fence}\n<!-- gen:roles -->\nexample text\n<!-- /gen:roles -->\n", text)
                self.assertEqual(text.count("`role.map.water`"), 1)       # only the real block is filled

    def test_inline_mention_stays_untouched(self):
        readme = ("Put `<!-- gen:roles -->` to start and `<!-- /gen:roles -->` to end, my own words between.\n\n"
                  "<!-- gen:palette -->\n<!-- /gen:palette -->\n")
        with tempfile.TemporaryDirectory() as tmp:
            run, path, _ = run_script(DATA, tmp, readme)
            self.assertEqual(run.returncode, 0, run.stdout)
            text = read_bytes(path).decode("utf-8")
        self.assertTrue(text.startswith(readme.split("\n\n")[0] + "\n\n"))
        self.assertIn("`palette.blue`", text)

    def test_fenced_unclosed_marker_does_not_block_a_real_block(self):
        readme = "```\n<!-- gen:palette -->\n```\n\n<!-- gen:roles -->\n<!-- /gen:roles -->\n"
        with tempfile.TemporaryDirectory() as tmp:
            run, path, _ = run_script(DATA, tmp, readme)
            self.assertEqual(run.returncode, 0, run.stdout)
            text = read_bytes(path).decode("utf-8")
        self.assertTrue(text.startswith("```\n<!-- gen:palette -->\n```\n"))
        self.assertIn("`role.map.water`", text)

    def test_unclosed_fence_reported(self):
        readme = "# Mine\n\n```\nsample, the closing fence is missing\n\n<!-- gen:roles -->\n<!-- /gen:roles -->\n"
        with tempfile.TemporaryDirectory() as tmp:
            run, path, _ = run_script(DATA, tmp, readme)
            self.assertEqual(run.returncode, 1, run.stdout)
            self.assertEqual(read_bytes(path), readme.encode("utf-8"))
            self.assertIn("README: the code fence on line 3 is never closed, so the gen markers after it count as quoted text; file left unchanged",
                          run.stdout)
            self.assertNotIn("no gen markers", run.stdout)

    def test_unclosed_fence_without_a_marker_behind_it_is_no_news(self):
        readme = "# Mine\n\n```\nsample, the closing fence is missing\n"
        with tempfile.TemporaryDirectory() as tmp:
            run, path, _ = run_script(DATA, tmp, readme)
            self.assertEqual(run.returncode, 0, run.stdout)
            self.assertIn("README: no gen markers (see outputs.md)", run.stdout)

    def test_marker_followed_by_text_on_its_line_is_not_a_marker(self):
        readme = "<!-- gen:palette --> and then words\n<!-- /gen:palette -->\n"
        with tempfile.TemporaryDirectory() as tmp:
            run, path, _ = run_script(DATA, tmp, readme)
            self.assertEqual(read_bytes(path), readme.encode("utf-8"))
            self.assertIn("README: <!-- /gen:palette --> has no <!-- gen:palette -->", run.stdout)

    def test_markers_in_a_crlf_file_with_a_fenced_sample(self):
        readme = "```\n<!-- gen:roles -->\nx\n<!-- /gen:roles -->\n```\n\n<!-- gen:roles -->\n<!-- /gen:roles -->\n"
        with tempfile.TemporaryDirectory() as tmp:
            run, path, _ = run_script(DATA, tmp, readme, newline="\r\n")
            self.assertEqual(run.returncode, 0, run.stdout)
            data = read_bytes(path)
        self.assertIn(b"```\r\n<!-- gen:roles -->\r\nx\r\n<!-- /gen:roles -->\r\n```", data)
        self.assertNotIn(b"\n", data.replace(b"\r\n", b""))

    def test_unknown_block_warns_and_stays(self):
        readme = "# Mine\n<!-- gen:colours -->\nkeep me\n<!-- /gen:colours -->\n<!-- gen:roles -->\n<!-- /gen:roles -->\n"
        with tempfile.TemporaryDirectory() as tmp:
            run, path, _ = run_script(DATA, tmp, readme)
            self.assertEqual(run.returncode, 0, run.stderr)
            text = read_bytes(path).decode("utf-8")
            self.assertIn("<!-- gen:colours -->\nkeep me\n<!-- /gen:colours -->", text)
            self.assertIn("`role.map.water`", text)
            self.assertIn("README: unknown block gen:colours", run.stdout)

    def test_no_markers_is_a_note_and_file_stays(self):
        readme = "# Mine\nonly hand text\n"
        with tempfile.TemporaryDirectory() as tmp:
            run, path, _ = run_script(DATA, tmp, readme)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertEqual(read_bytes(path), readme.encode("utf-8"))
            self.assertIn("README: no gen markers (see outputs.md)", run.stdout)

    def test_missing_readme_file_is_an_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            run, path, _ = run_script(DATA, tmp, None, "--readme", os.path.join(tmp, "none.md"))
            self.assertEqual(run.returncode, 1, run.stdout)
            self.assertIn("README:", run.stdout)
            self.assertFalse(os.path.exists(os.path.join(tmp, "none.md")))

    def test_file_without_source_or_decisions_writes_notes_instead_of_empty_blocks(self):
        data = {k: v for k, v in DATA.items() if k != "source"}
        data["$extensions"] = {EXT: {"name": "Bare"}}
        readme = "".join(f"<!-- gen:{name} -->\n<!-- /gen:{name} -->\n" for name in build_specimens.GEN_BLOCKS)
        with tempfile.TemporaryDirectory() as tmp:
            run, path, _ = run_script(data, tmp, readme)
            self.assertEqual(run.returncode, 0, run.stderr)
            text = read_bytes(path).decode("utf-8")
        for name in ("source", "assumptions", "tailoring"):
            block = text.split(f"<!-- gen:{name} -->\n")[1].split(f"\n<!-- /gen:{name} -->")[0]
            self.assertTrue(block.strip().startswith("_"), (name, block))
        self.assertIn("a style built from data", text)                 # no source group: the style was built from data

    def test_source_group_without_metadata_is_not_called_built_from_data(self):
        data = copy.deepcopy(DATA)
        del data["$extensions"][EXT]["source"]                          # a measured source group, nothing said about it
        T = Tokens(data)
        block = build_specimens.render_block("source", T, data)
        self.assertNotIn("built from data", block)
        self.assertIn("source not described yet", block)
        self.assertIn('$extensions["de.sternprodukt"].source', block)

    def test_malformed_group_and_type_group_do_not_crash(self):
        data = copy.deepcopy(DATA)
        data["symbol"]["road"]["$extensions"][EXT]["symbol"]["group"] = ["not", "a", "string"]
        data["typography"]["note"]["$extensions"][EXT]["group"] = 7
        with tempfile.TemporaryDirectory() as tmp:
            run, path, _ = run_script(data, tmp, README)
            self.assertEqual(run.returncode, 0, run.stderr)
            text = read_bytes(path).decode("utf-8")
        self.assertIn("**Other**", text)
        self.assertIn("| Road | line |", text)

    def test_render_block_is_markdown_per_name(self):
        T = Tokens(DATA)
        self.assertEqual(build_specimens.GEN_BLOCKS,
                         ("source", "palette", "roles", "symbols", "type", "assumptions", "tailoring"))
        for name in build_specimens.GEN_BLOCKS:
            self.assertTrue(build_specimens.render_block(name, T, DATA).strip(), name)


class RightsFooterTest(unittest.TestCase):
    def test_rights_footer_escapes_html(self):
        footer = build_specimens.rights_footer({"$extensions": {EXT: {"source": {"rights": "CC BY <Kieselbach> & Co."}}}})
        self.assertEqual(footer, '<footer class="rights">CC BY &lt;Kieselbach&gt; &amp; Co.</footer>')

    def test_footer_carries_rights_verbatim(self):
        with tempfile.TemporaryDirectory() as tmp:
            page_path = os.path.join(tmp, "preview.html")
            run, _, _ = run_script(DATA, tmp, None, "--single-page", page_path)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertNotIn("no footer", run.stdout)
            with open(page_path, encoding="utf-8") as f:
                page = f.read()
        footer = build_specimens.rights_footer(DATA)
        self.assertIn(RIGHTS.replace("&", "&amp;").replace('"', "&quot;"), footer)
        self.assertTrue(page.endswith(footer + "</body></html>"), page[-300:])

    def test_no_rights_no_footer(self):
        for rights in (None, "", "  ", 5):
            with self.subTest(rights=rights), tempfile.TemporaryDirectory() as tmp:
                data = copy.deepcopy(DATA)
                if rights is None:
                    del data["$extensions"][EXT]["source"]["rights"]
                else:
                    data["$extensions"][EXT]["source"]["rights"] = rights
                page_path = os.path.join(tmp, "preview.html")
                run, _, _ = run_script(data, tmp, None, "--single-page", page_path)
                self.assertEqual(run.returncode, 0, run.stderr)
                self.assertIn("no source.rights: no footer", run.stdout)
                with open(page_path, encoding="utf-8") as f:
                    self.assertNotIn("<footer", f.read())


if __name__ == "__main__":
    unittest.main()
