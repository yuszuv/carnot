"""build_specimens.py keeps every specimen card under the 256 KB preview limit: tiles and special drawings once per card
as <symbol>, big cards split into parts, areas in true size.

Run: python3 -m unittest tests.test_specimens_limit -v   (from the skill folder)
"""
import contextlib
import copy
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "..", "scripts", "build_specimens.py")
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import build_specimens  # noqa: E402
from build_tokens import Tokens  # noqa: E402

FIXTURES = os.path.join(HERE, "fixtures")
EXT = "de.sternprodukt"
LIMIT = 262_144
INKS = ("{role.map.track}", "{role.map.wood}", "{role.map.meadow}")


def fixture() -> dict:
    with open(os.path.join(FIXTURES, "format-1-0.json"), encoding="utf-8") as f:
        return json.load(f)


def symbols_of(data: dict) -> list:
    return [(("symbol", name), group, group["$extensions"][EXT]["symbol"]) for name, group in data["symbol"].items()]


def build(data: dict, setup=None) -> tuple:
    """Run the script on data (with symbols/ beside it); return (process, {card name: preview.html text})."""
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "tokens.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f)
        shutil.copytree(os.path.join(FIXTURES, "symbols"), os.path.join(tmp, "symbols"))
        if setup:
            setup(tmp)
        out = os.path.join(tmp, "ds")
        run = subprocess.run([sys.executable, SCRIPT, path, "--out", out], capture_output=True, encoding="utf-8")
        cards, sizes = {}, {}
        folder = os.path.join(out, "components")
        for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
            target = os.path.join(folder, name, "preview.html")
            if os.path.isfile(target):
                with open(target, encoding="utf-8") as f:
                    cards[name] = f.read()
                sizes[name] = os.path.getsize(target)
        return run, cards, sizes


def area(description: str, tile: str, ink: str, order: int) -> dict:
    layer = {"kind": "pattern", "tile": tile, "color": ink, "size": 1.2, "spacing": 2.5}
    return {"$description": description,
            "$extensions": {EXT: {"symbol": {"form": "area", "group": "Fields", "order": order, "layers": [layer]}}}}


class SymbolOnceTest(unittest.TestCase):
    def test_tile_defined_once_per_card(self):
        data = fixture()
        data["symbol"] = {f"field{i}": area(f"Field {i}", "symbols/dot.svg", INKS[i % 3], i) for i in range(5)}
        run, cards, _sizes = build(data)
        self.assertEqual(run.returncode, 0, run.stderr)
        card = cards["D01_fields"]
        self.assertEqual(card.count('r="1.2"'), 1)                        # the circle of dot.svg
        self.assertEqual(card.count('<symbol id="t-symbols-dot"'), 1)
        self.assertEqual(card.count('<svg width="0" height="0" style="position:absolute">'), 1)
        self.assertEqual(card.count('<use href="#t-symbols-dot"'), 5)     # one per pattern
        for ink in ("track", "wood", "meadow"):
            self.assertIn(f'color="var(--role-map-{ink}, #', card)       # the ink sits on the <use>
        self.assertNotIn("param(", card)

    def test_special_symbol_is_one_symbol_drawn_at_1_and_4(self):
        run, cards, _sizes = build(fixture())
        card = cards["D04_sights"]
        self.assertEqual(card.count("M1 7 V3 L4 1 L7 3 V7 Z"), 1)
        self.assertEqual(card.count('<use href="#t-symbols-chapel"'), 2)
        self.assertIn('width="4mm" height="4mm"', card)
        self.assertIn('width="16mm" height="16mm"', card)

    def test_legend_has_its_own_block(self):
        run, cards, _sizes = build(fixture())
        legend = cards["E0_Legend"]
        self.assertEqual(legend.count('<svg width="0" height="0" style="position:absolute">'), 1)
        self.assertEqual(legend.count("M1 7 V3 L4 1 L7 3 V7 Z"), 1)


class SplitTest(unittest.TestCase):
    def test_split_rows_keeps_rows_whole_and_in_order(self):
        rows = [f"<div>row {i:03d} " + "x" * 90 + "</div>" for i in range(40)]
        parts = build_specimens.split_rows("<head>\n", rows, "</foot>\n", 1000)
        self.assertGreater(len(parts), 1)
        for part in parts:
            self.assertLessEqual(len(part.encode("utf-8")), 1000)
            self.assertTrue(part.startswith("<head>\n") and part.endswith("</foot>\n"))
        seen = re.findall(r"row (\d{3})", "".join(parts))
        self.assertEqual(seen, [f"{i:03d}" for i in range(40)])

    def test_split_rows_small_input_stays_one_part_and_a_huge_row_gets_its_own(self):
        self.assertEqual(len(build_specimens.split_rows("<h>", ["a", "b"], "</f>", 1000)), 1)
        parts = build_specimens.split_rows("<h>", ["a", "b" * 5000, "c"], "</f>", 1000)
        self.assertEqual(len(parts), 3)

    def test_large_card_is_split_below_limit(self):
        data = fixture()
        data["symbol"] = {f"line{i:03d}": {"$description": f"Line symbol {i:03d}", "$extensions": {EXT: {"symbol": {
            "form": "line", "group": "Big", "order": i,
            "layers": [{"kind": "line", "width": 0.4 + i / 1000, "color": "{role.map.track}", "dash": [1, 0.5]}]}}}}
            for i in range(400)}
        run, cards, sizes = build(data)
        self.assertEqual(run.returncode, 0, run.stderr)
        parts = [name for name in cards if name.startswith("D01_big")]
        self.assertGreater(len(parts), 1)
        self.assertEqual(parts[0], "D01_big")
        self.assertEqual(parts[1], "D01_big-2")
        for name in parts:
            self.assertLessEqual(sizes[name], LIMIT, name)
        text = "".join(cards[name] for name in parts)
        for i in range(400):
            self.assertEqual(text.count(f"Line symbol {i:03d}<"), 1, i)
        self.assertIn(f"! components/D01_big: split into {len(parts)} parts (256 KB preview limit)", run.stdout)
        self.assertIn("400 symbols", run.stdout)

    def test_every_part_repeats_the_defs_and_gets_its_own_height(self):
        data = fixture()
        data["symbol"] = {f"field{i:03d}": area(f"Field {i:03d}", "symbols/dot.svg", INKS[i % 3], i) for i in range(600)}
        run, cards, sizes = build(data)
        parts = [name for name in cards if name.startswith("D01_fields")]
        self.assertGreater(len(parts), 1)
        heights = []
        for name in parts:
            self.assertLessEqual(sizes[name], LIMIT, name)
            self.assertEqual(cards[name].count('<symbol id="t-symbols-dot"'), 1, name)
            heights.append(int(re.search(r"height=(\d+)", cards[name]).group(1)))
        self.assertGreater(heights[0], heights[-1])                       # the last part is the short one

    def test_old_split_part_goes_when_the_card_is_small_again(self):
        data = fixture()
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "tokens.json")
            out = os.path.join(tmp, "ds")
            shutil.copytree(os.path.join(FIXTURES, "symbols"), os.path.join(tmp, "symbols"))
            big = copy.deepcopy(data)
            big["symbol"] = {f"field{i:03d}": area(f"Field {i:03d}", "symbols/dot.svg", INKS[i % 3], i) for i in range(600)}
            for payload in (big, data):
                with open(path, "w", encoding="utf-8") as f:
                    json.dump(payload, f)
                subprocess.run([sys.executable, SCRIPT, path, "--out", out], capture_output=True, encoding="utf-8")
            self.assertFalse(os.path.exists(os.path.join(out, "components", "D01_fields-2")))


class TileMarkupTest(unittest.TestCase):
    """The tile files are the user's: only drawing gets onto the page (an allowlist on the parsed file), and ids stay apart between tiles."""

    def draw(self, files: dict):
        """(markup of the <symbol>s, the Tokens errors, defs) after drawing every file as a special symbol."""
        with tempfile.TemporaryDirectory() as tmp:
            for name, text in files.items():
                with open(os.path.join(tmp, name), "w", encoding="utf-8") as f:
                    f.write(text)
            T = Tokens(fixture())
            defs = build_specimens.Defs()
            for name in files:
                build_specimens.special_svg(T, {"svg": name, "size": 4}, 1, tmp, "x", defs)
            return defs.markup(), T.errors, defs

    def assert_nothing_active(self, markup: str):
        for word in ("script", "style", "alert", "boom", "onclick", "onload", "onmouseover", "javascript", "foreignobject", "<a "):
            self.assertNotIn(word, markup.lower())

    def test_style_script_and_event_handlers_are_stripped(self):
        markup, _errors, _defs = self.draw({"a.svg": '<svg viewBox="0 0 8 8" onload="boom()">'
                                                     '<script>alert(1)</script><style>*{fill:red}</style><script src="x.js"/>'
                                                     '<circle r="2" onclick="boom()" onmouseover=\'boom()\' fill="param(fill) #000"/></svg>'})
        self.assertIn('<circle r="2" fill="currentColor"/>', markup)
        self.assert_nothing_active(markup)

    def test_bypass_rebuilt_tag_is_not_well_formed_so_nothing_gets_through(self):
        markup, errors, defs = self.draw({"a.svg": '<svg viewBox="0 0 8 8"><scr<script></script>ipt>alert(1)</script></svg>'})
        self.assertEqual(markup, "")
        self.assertEqual(errors, ["unreadable: a.svg (not a well-formed SVG)"])

    def test_bypass_slash_as_separator(self):
        markup, errors, _defs = self.draw({"a.svg": '<svg viewBox="0 0 8 8"><circle/onclick="boom()"/></svg>'})
        self.assert_nothing_active(markup)
        self.assertEqual(len(errors), 1)

    def test_bypass_no_whitespace_after_a_quoted_value(self):
        markup, errors, _defs = self.draw({"a.svg": '<svg viewBox="0 0 8 8"><circle r="1"onclick="boom()"/></svg>'})
        self.assert_nothing_active(markup)
        self.assertEqual(len(errors), 1)

    def test_bypass_greater_than_inside_a_quoted_value(self):
        markup, errors, _defs = self.draw({"a.svg": '<svg viewBox="0 0 8 8"><circle title=">" onclick="boom()" r="1"/></svg>'})
        self.assertIn('<circle r="1"/>', markup)
        self.assert_nothing_active(markup)
        self.assertNotIn("title", markup)

    def test_bypass_removal_that_would_rebuild_a_handler(self):
        markup, errors, _defs = self.draw({"a.svg": '<svg viewBox="0 0 8 8"><circle o onclick="y"nclick="boom()"/></svg>'})
        self.assert_nothing_active(markup)
        self.assertNotIn("nclick", markup)

    def test_bypass_javascript_href_and_foreign_object(self):
        markup, errors, _defs = self.draw({"a.svg": (
            '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 8 8">'
            '<a xlink:href="javascript:boom()"><circle r="3"/></a>'
            '<use xlink:href="javascript:boom()" width="2" height="2"/><use href="https://example.org/x.svg#y"/>'
            '<foreignObject width="8" height="8"><body xmlns="http://www.w3.org/1999/xhtml" onload="boom()">alert(1)</body></foreignObject>'
            '<rect width="2" height="2" fill="url(https://example.org/x.svg#y)" stroke="url(#ok)"/></svg>')})
        self.assert_nothing_active(markup)
        self.assertNotIn("example.org", markup)
        self.assertNotIn("<circle", markup)                                 # the <a> took its drawing with it
        self.assertEqual(markup.count("<use"), 2)
        self.assertIn('stroke="url(#ok)"', markup)                           # a reference into the file stays

    def test_css_escaped_url_does_not_get_through(self):
        for name, value in (("lower", r"u\72l(https://evil.example/x.svg#a)"), ("upper", r"UR\4c(https://evil.example/x.svg#a)"),
                            ("escaped hash", r"url(\23 a)"), ("other function", "image(https://evil.example/x.png)"),
                            ("image-set", "image-set(https://evil.example/x.png 1x)"), ("url first, call after", "url(#a) image(x)")):
            with self.subTest(name):
                markup, errors, _defs = self.draw({"a.svg": f'<svg viewBox="0 0 8 8"><rect width="2" height="2" stroke="red" fill="{value}"/></svg>'})
                self.assertEqual(errors, [])
                self.assertNotIn("evil", markup)
                self.assertNotIn("image", markup)
                self.assertNotIn("\\", markup)
                self.assertNotIn("fill=", markup)                               # the attribute is gone, the rest stays
                self.assertIn('stroke="red"', markup)

    def test_plain_colour_functions_transforms_and_local_urls_stay(self):
        markup, _errors, _defs = self.draw({"a.svg": (
            '<svg viewBox="0 0 8 8"><rect id="r" width="2" height="2" fill="rgb(10, 20, 30)" stroke="HSLA(10,20%,30%,.5)" transform="translate(1 1) rotate(45)"/>'
            '<circle r="1" fill="URL(#r)" stroke="param(outline) #000000"/><circle r="1" transform="rotate(45) evil(1)"/></svg>')})
        self.assertIn('fill="rgb(10, 20, 30)"', markup)
        self.assertIn('stroke="HSLA(10,20%,30%,.5)"', markup)
        self.assertIn('transform="translate(1 1) rotate(45)"', markup)
        self.assertIn('fill="url(#a-r)"', markup)       # case-insensitive, rewritten to the prefixed id
        self.assertIn('stroke="var(--sym-outline, currentColor)"', markup)
        self.assertNotIn("evil", markup)

    def test_unparseable_file_gives_placeholder_and_error_not_a_crash(self):
        data = fixture()
        data["symbol"]["chapel"]["$extensions"][EXT]["symbol"]["svg"] = "symbols/broken.svg"

        def setup(tmp):
            with open(os.path.join(tmp, "symbols", "broken.svg"), "w", encoding="utf-8") as f:
                f.write('<svg viewBox="0 0 8 8"><path d="M0 0"')

        run, cards, _sizes = build(data, setup)
        self.assertNotIn("Traceback", run.stderr)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("unreadable: symbols/broken.svg", run.stdout)
        self.assertIn("unreadable: symbols/broken.svg", cards["D04_sights"])      # the placeholder says why
        self.assertIn("stroke-dasharray", cards["D04_sights"])

    def test_xml_declaration_namespaces_and_foreign_elements_are_handled(self):
        markup, errors, _defs = self.draw({"a.svg": (
            '<?xml version="1.0" encoding="UTF-8"?>\n<svg xmlns="http://www.w3.org/2000/svg" '
            'xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape" viewBox="0 0 8 8">'
            '<metadata><rdf/></metadata><circle inkscape:label="x" cx="4" cy="4" r="2" fill="param(fill) #000000" stroke="param(outline)"/></svg>')})
        self.assertEqual(errors, [])
        self.assertIn('<symbol id="t-a" viewBox="0 0 8 8"><circle cx="4" cy="4" r="2" fill="currentColor" '
                      'stroke="var(--sym-outline, currentColor)"/></symbol>', markup)

    def test_ids_are_prefixed_with_the_tile_slug_so_tiles_do_not_collide(self):
        tile = ('<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 8 8">'
                '<defs><path id="p" d="M0 0 H4 V4 Z"/></defs><rect width="8" height="8" fill="url(#p)"/>'
                '<use href="#p"/><use xlink:href="#p"/><g id="q"/></svg>')
        markup, _errors, _defs = self.draw({"a.svg": tile, "b.svg": tile})
        for slug in ("a", "b"):
            self.assertIn(f'id="{slug}-p"', markup)
            self.assertIn(f'fill="url(#{slug}-p)"', markup)
            self.assertEqual(markup.count(f'href="#{slug}-p"'), 2)          # href and xlink:href alike
            self.assertIn(f'id="{slug}-q"', markup)
        self.assertNotIn('id="p"', markup)
        self.assertNotIn("url(#p)", markup)
        ids = re.findall(r'\bid="([^"]+)"', markup)
        self.assertEqual(len(ids), len(set(ids)))                          # the two <symbol>s and the inner ids, all different

    def test_reference_to_an_id_the_tile_does_not_define_is_left_alone(self):
        markup, _errors, _defs = self.draw({"a.svg": '<svg viewBox="0 0 8 8"><rect width="8" height="8" fill="url(#elsewhere)"/></svg>'})
        self.assertIn("url(#elsewhere)", markup)


class OverLimitTest(unittest.TestCase):
    def test_card_over_the_limit_that_is_not_split_is_reported(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            build_specimens.check_limit("E0_Legend", "x" * (LIMIT + 2048))
            build_specimens.check_limit("B0_Palette", "x" * 1000)
        self.assertEqual(out.getvalue(), "! components/E0_Legend: 258 KB, over the 256 KB preview limit (the page shows it empty)\n")

    def test_the_mark_line_counts_toward_the_limit(self):
        out = io.StringIO()
        room = LIMIT - len(build_specimens.MARK.encode("utf-8")) - 1
        with contextlib.redirect_stdout(out):
            build_specimens.check_limit("fits", "x" * room)
            build_specimens.check_limit("one-over", "x" * (room + 1))
        self.assertNotIn("fits", out.getvalue())
        self.assertIn("one-over", out.getvalue())


class TrueSizeTest(unittest.TestCase):
    def test_area_fields_in_true_size(self):
        run, cards, _sizes = build(fixture())
        card = cards["D03_land-use"]
        self.assertIn('<svg width="40mm" height="16mm" viewBox="0 0 40 16">', card)
        self.assertRegex(card, r'<pattern id="[^"]+" width="2\.5" height="2\.5" patternUnits="userSpaceOnUse"')   # spacing in mm, no scaling
        self.assertIn('<svg width="12mm" height="5mm" viewBox="0 0 12 5">', cards["E0_Legend"])

    def test_hatch_spacing_stays_in_mm(self):
        T = Tokens(fixture())
        svg = build_specimens.area_svg(T, [{"kind": "hatch", "color": "{role.map.track}", "spacing": 1.5, "angle": 45}], "h")
        self.assertIn('<svg width="40mm" height="16mm" viewBox="0 0 40 16">', svg)
        self.assertIn('<pattern id="ph0" width="1.5" height="1.5" patternUnits="userSpaceOnUse"', svg)


if __name__ == "__main__":
    unittest.main()
