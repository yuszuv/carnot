"""tokens_io.py: the text halo per medium and the print knockout of type roles.

Run: python3 -m unittest tests.test_tokens_io -v   (from the skill folder)

The tokens are small dicts built in the tests; nothing here needs QGIS or a file.

For a Ruby reader: unittest is Minitest; `self.assertEqual(a, b)` is `assert_equal b, a`; a tuple `("print",)` is a frozen Array.
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import tokens_io  # noqa: E402


def color(extension: dict = None) -> dict:
    token = {"$type": "color", "$value": "{palette.paper}"}
    if extension is not None:
        token["$extensions"] = {tokens_io.EXT: extension}
    return token


def typography(extension: dict = None) -> dict:
    token = {"$type": "typography", "$value": {"fontFamily": ["Fira Sans"], "fontSize": {"value": 11, "unit": "px"}}}
    if extension is not None:
        token["$extensions"] = {tokens_io.EXT: extension}
    return token


def tokens(halo: dict = None, **types) -> tokens_io.Tokens:
    """A Tokens with a role.text.halo (when `halo` is given: its extension, {} for none) and the typography tokens `types`."""
    role_text = {} if halo is None else {"halo": color(halo)}
    return tokens_io.Tokens({"role": {"text": role_text}, "typography": types})


class HaloMediaTest(unittest.TestCase):
    def test_no_halo_role_means_no_media(self):
        self.assertEqual(tokens_io.halo_media(tokens()), ())

    def test_halo_media_default_is_both(self):
        self.assertEqual(tokens_io.halo_media(tokens(halo={})), ("print", "screen"))
        self.assertEqual(tokens_io.MEDIA, ("print", "screen"))

    def test_halo_media_screen_only(self):
        self.assertEqual(tokens_io.halo_media(tokens(halo={"media": ["screen"]})), ("screen",))

    def test_halo_media_follow_the_order_of_media(self):
        self.assertEqual(tokens_io.halo_media(tokens(halo={"media": ["screen", "print"]})), ("print", "screen"))


class KnockoutRolesTest(unittest.TestCase):
    def test_knockout_roles_sorted(self):
        T = tokens(**{"water": typography({"knockout": True}), "area": typography({"knockout": True}),
                      "street": typography({"knockout": False}), "place": typography(), "note": typography({"knockout": "yes"})})
        self.assertEqual(tokens_io.knockout_roles(T), ["typography.area", "typography.water"])

    def test_knockout_ignores_the_source_group(self):
        T = tokens_io.Tokens({"source": {"typography": {"label": typography({"knockout": True})}},
                              "typography": {"label": typography({"knockout": True})}})
        self.assertEqual(tokens_io.knockout_roles(T), ["typography.label"])

    def test_no_knockout_is_an_empty_list(self):
        self.assertEqual(tokens_io.knockout_roles(tokens(label=typography())), [])


if __name__ == "__main__":
    unittest.main()
