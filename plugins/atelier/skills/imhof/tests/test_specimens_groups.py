"""build_specimens.py arranges the specimens and the legend by legend group, with chapter prefixes on the card names.

Run: python3 -m unittest tests.test_specimens_groups -v   (from the skill folder)
"""
import copy
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "..", "scripts", "build_specimens.py")
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import build_specimens  # noqa: E402
from build_tokens import Tokens, groups_with, ext  # noqa: E402

EXT = "de.sternprodukt"


def colour(hex_value):
    return {"$type": "color", "$value": {"colorSpace": "oklch", "components": [0.5, 0.05, 250], "hex": hex_value},
            "$extensions": {EXT: {"status": "assumed"}}}


def role(target):
    return {"$type": "color", "$value": "{palette.%s}" % target, "$extensions": {EXT: {"status": "assumed"}}}


def line(description, group, order):
    symbol = {"form": "line", "layers": [{"kind": "line", "width": 0.4, "color": "{role.map.water}"}]}
    if group is not None:
        symbol["group"] = group
    if order is not None:
        symbol["order"] = order
    return {"$description": description, "$extensions": {EXT: {"symbol": symbol}}}


def typo(group=None):
    extension = {"printSize": "8pt", "status": "derived", "sample": "Ab"}
    if group:
        extension["group"] = group
    return {"$type": "typography",
            "$value": {"fontFamily": ["Source Sans 3", "sans-serif"], "fontWeight": 400, "fontSize": {"value": 12, "unit": "px"}, "lineHeight": 1.2},
            "$extensions": {EXT: extension}}


DATA = {
    "$extensions": {EXT: {"name": "Test"}},
    "palette": {"paper": colour("#f4f4f4"), "blue": colour("#3366aa")},
    "role": {"map": {"water": role("blue")}},
    # listed out of order on purpose: the order key, not the file, decides
    "symbol": {"road": line("Road", "Transport", 20), "lake": line("Lake", "Water", 11), "river": line("River", "Water", 10)},
}


def run_script(data, out, *args, setup=None):
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "tokens.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f)
        if setup:
            setup(out)
        return subprocess.run([sys.executable, SCRIPT, path, "--out", out, *args], capture_output=True, encoding="utf-8")


def symbols_of(data):
    return [(path, group, ext(group)["symbol"]) for path, group in groups_with(data, "symbol")]


def card_names(out):
    return sorted(os.listdir(os.path.join(out, "components")))


def read(out, name):
    with open(os.path.join(out, "components", name, "preview.html"), encoding="utf-8") as f:
        return f.read()


class SlugTest(unittest.TestCase):
    def test_slug_is_ascii_lower_dashed(self):
        self.assertEqual(build_specimens.slug("Gewässer"), "gewasser")
        self.assertEqual(build_specimens.slug("Land use & Co."), "land-use-co")
        self.assertEqual(build_specimens.slug("Überfahrt"), "uberfahrt")


class GroupCardsTest(unittest.TestCase):
    def test_cards_follow_legend_groups_in_order(self):
        with tempfile.TemporaryDirectory() as out:
            run = run_script(DATA, out)
            self.assertEqual(run.returncode, 0, run.stderr)
            names = card_names(out)
            self.assertEqual(names, ["B0_Palette", "B1_Roles", "C0_TypeRoles", "D01_water", "D02_transport", "E0_Legend"])
            self.assertNotIn("LineSymbols", names)
            water = read(out, "D01_water")
            self.assertLess(water.index("River"), water.index("Lake"))
            self.assertNotIn("Road", water)
            self.assertIn('subtitle="Water"', water)
            self.assertIn('group="Map"', water)
            self.assertIn("2 legend groups, 3 symbols", run.stdout)

    def test_group_rank_follows_the_smallest_order(self):
        data = copy.deepcopy(DATA)
        ext(data["symbol"]["road"])["symbol"]["order"] = 5       # Transport now starts before Water
        T = Tokens(data)
        cards = build_specimens.group_cards(T, symbols_of(data), "")
        self.assertEqual([(name, count) for name, _html, count in cards], [("D01_transport", 1), ("D02_water", 2)])

    def test_group_without_name_or_with_a_list_goes_under_other(self):
        data = copy.deepcopy(DATA)
        data["symbol"]["ferry"] = line("Ferry", ["Transport"], 30)      # a list is no group name
        data["symbol"]["ford"] = line("Ford", None, None)               # neither group nor order
        T = Tokens(data)
        cards = build_specimens.group_cards(T, symbols_of(data), "")
        self.assertEqual([name for name, _html, _count in cards], ["D01_water", "D02_transport", "D03_other"])
        other = cards[2][1]
        self.assertLess(other.index("Ferry"), other.index("Ford"))       # a row without order comes last
        self.assertEqual(cards[2][2], 2)
        legend = build_specimens.legend_card(T, symbols_of(data), "Map")
        self.assertIn("Other", legend)

    def test_symbols_without_any_group_still_give_cards(self):
        data = copy.deepcopy(DATA)
        for name in data["symbol"]:
            del ext(data["symbol"][name])["symbol"]["group"], ext(data["symbol"][name])["symbol"]["order"]
        with tempfile.TemporaryDirectory() as out:
            run = run_script(data, out)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertIn("D01_other", card_names(out))

    def test_rows_draw_by_form_and_special_symbols_too(self):
        with open(os.path.join(HERE, "fixtures", "format-1-0.json"), encoding="utf-8") as f:
            data = json.load(f)
        T = Tokens(data)
        cards = dict((name, html) for name, html, _count in build_specimens.group_cards(T, symbols_of(data), os.path.join(HERE, "fixtures")))
        self.assertEqual(list(cards), ["D01_transport", "D02_margin", "D03_land-use", "D04_sights"])
        self.assertIn("M1 7 V3 L4 1 L7 3 V7 Z", cards["D04_sights"])      # the chapel, drawn
        self.assertIn("<pattern", cards["D03_land-use"])                   # heath
        self.assertIn("<line", cards["D01_transport"])
        self.assertNotIn("param(", "".join(cards.values()))

    def test_pattern_layer_without_size_does_not_crash_the_text(self):
        T = Tokens({})
        text = build_specimens.layer_text(T, [{"kind": "pattern", "tile": "symbols/dot.svg", "color": "{role.map.water}"}])
        self.assertIn("pattern dot.svg", text)


class LegendTest(unittest.TestCase):
    def test_legend_sorted_by_group_then_order(self):
        T = Tokens(DATA)
        html = build_specimens.legend_card(T, symbols_of(DATA), "Map")
        positions = [html.index(word) for word in ("Water", "River", "Lake", "Transport", "Road")]
        self.assertEqual(positions, sorted(positions))
        self.assertLess(html.index(">River<"), html.index(">Lake<"))


class TypeCardTest(unittest.TestCase):
    def test_type_roles_grouped_by_label_kind(self):
        typography = {"place-large": typo("Places"), "water-text": typo("Water"), "place-small": typo("Places"), "note": typo()}
        T = Tokens({})
        html = build_specimens.type_card(T, typography, {})
        captions = re.findall(r'class="grp"[^>]*>([^<]+)<', html)
        self.assertEqual(captions, ["Places", "Water", "Other"])
        self.assertLess(html.index("place-large"), html.index("place-small"))
        self.assertLess(html.index("place-small"), html.index("water-text"))   # the group comes first, then its second role
        self.assertLess(html.index("water-text"), html.index(">note<"))


class CleanupTest(unittest.TestCase):
    def test_old_generated_cards_removed_hand_written_kept(self):
        def setup(out):
            for name, marked in (("LineSymbols", True), ("Legend", False), ("D09_gone", True)):
                folder = os.path.join(out, "components", name)
                os.makedirs(folder)
                head = f"<!-- @dsCard group=\"Map\" height=10 -->\n{build_specimens.MARK}\n" if marked else "<!-- @dsCard group=\"Map\" height=10 -->\n"
                with open(os.path.join(folder, "preview.html"), "w", encoding="utf-8") as f:
                    f.write(head + "<div>old</div>\n")
                with open(os.path.join(folder, "README.md"), "w", encoding="utf-8") as f:
                    f.write("old\n")
        with tempfile.TemporaryDirectory() as out:
            run = run_script(DATA, out, setup=setup)
            self.assertEqual(run.returncode, 0, run.stderr)
            names = card_names(out)
            self.assertNotIn("LineSymbols", names)
            self.assertNotIn("D09_gone", names)
            self.assertIn("Legend", names)
            self.assertEqual([n for n in names if n.endswith("Legend")], ["E0_Legend", "Legend"])
            self.assertIn("= components/Legend: kept (hand-written, old name)", run.stdout)
            self.assertIn("components/LineSymbols: removed", run.stdout)
            self.assertIn("<div>old</div>", read(out, "Legend"))

    def test_hand_written_cards_with_new_names_are_not_touched(self):
        def setup(out):
            for name in ("A0_Showcase", "E1_MapFragment", "E2_SheetLayout", "Cover"):
                os.makedirs(os.path.join(out, "components", name))
                with open(os.path.join(out, "components", name, "preview.html"), "w", encoding="utf-8") as f:
                    f.write("<!-- @dsCard group=\"Map\" -->\n<div>mine</div>\n")
        with tempfile.TemporaryDirectory() as out:
            run = run_script(DATA, out, setup=setup)
            self.assertEqual(run.returncode, 0, run.stderr)
            for name in ("A0_Showcase", "E1_MapFragment", "E2_SheetLayout", "Cover"):
                self.assertIn("mine", read(out, name))


class SinglePageTest(unittest.TestCase):
    def test_single_page_cover_first_then_prefixes(self):
        with tempfile.TemporaryDirectory() as out:
            for name in ("E1_MapFragment", "Cover", "B0_Palette", "A0_Showcase", "D01_water"):
                os.makedirs(os.path.join(out, "components", name))
                with open(os.path.join(out, "components", name, "preview.html"), "w", encoding="utf-8") as f:
                    f.write(f"<!-- @dsCard group=\"Map\" -->\n<div>{name}</div>\n")
            listing = {"color": {"tokens": []}, "type": {"families": {}}}
            page = build_specimens.single_page(out, listing, "Test")
            self.assertEqual(re.findall(r'<section id="([^"]+)"', page),
                             ["Cover", "A0_Showcase", "B0_Palette", "D01_water", "E1_MapFragment"])


class SizeFamilyTest(unittest.TestCase):
    def test_default_size_family_is_dimensions(self):
        with tempfile.TemporaryDirectory() as out:
            run = run_script(DATA, out)
            self.assertEqual(run.returncode, 0, run.stderr)
            with open(os.path.join(out, "tokens.json"), encoding="utf-8") as f:
                listing = json.load(f)
        self.assertIn("dimensions", listing)
        self.assertNotIn("printsize", listing)


if __name__ == "__main__":
    unittest.main()
