"""Tests for the handover templates: the short kickoff to kanevas (stage 7 with kanevas installed).

Run: python3 -m unittest discover -s tests   (from the skill folder)

The short kickoff is a template with `<…>` slots that stage 7 fills; the slot table in references/handover.md
(*Short kickoff*) says how each slot is filled, so the template's slots and the table's first column are the same set.
The filled file stays within 25 lines with up to four products, one line each; the template, with its one products
line, may therefore have at most 22. The kickoff hands the contract over to kanevas: token format 1.0, the products,
the content classes and the rights.

For a Ruby reader: `re.findall` is `String#scan`; `set(...)` is `Set.new(...)`; `str.partition` splits at the first
match like `String#partition`; unittest is Minitest.
"""
import os
import re
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.normpath(os.path.join(HERE, ".."))
KICKOFF = os.path.join(SKILL, "assets", "handover", "kanevas-kickoff.md")
HANDOVER = os.path.join(SKILL, "references", "handover.md")
SLOT = re.compile(r"<[^<>\n]+>")   # a slot: `<…>` on one line


def read(path: str) -> str:
    with open(path, encoding="utf-8") as f:
        return f.read()


def slot_table(handover: str) -> set:
    """The slots in the first column of the slot table under `## Short kickoff`: rows like "| `<map name>` | … |"."""
    section = handover.partition("## Short kickoff")[2].partition("\n## ")[0]
    return set(re.findall(r"^\| `(<[^`]+>)` \|", section, flags=re.M))


class ShortKickoffTest(unittest.TestCase):
    def test_short_kickoff_slots(self):
        kickoff = read(KICKOFF)
        slots = set(SLOT.findall(kickoff))
        self.assertTrue(slots, "the short kickoff has no <…> slots")
        self.assertEqual(sorted(slots), sorted(slot_table(read(HANDOVER))),
                         "the slots of kanevas-kickoff.md and the first column of handover.md's slot table differ")
        self.assertLessEqual(len(kickoff.splitlines()), 22,
                             "the template has at most 22 lines, so the filled kickoff with four products stays within 25")

    def test_short_kickoff_names_contract(self):
        kickoff = read(KICKOFF)
        for part in ("kanevas", "design/tokens.json", '"formatVersion": "1.0"', "tailoring.brief.products",
                     "`content`", "Rights", "source.rights"):
            self.assertIn(part, kickoff)


if __name__ == "__main__":
    unittest.main()
