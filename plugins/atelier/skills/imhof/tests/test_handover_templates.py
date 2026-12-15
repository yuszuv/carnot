"""Tests for the handover templates: the short kickoff to kanevas (stage 7 with kanevas installed).

Run: python3 -m unittest discover -s tests   (from the skill folder)

The short kickoff is a template with `<…>` slots that stage 7 fills; references/handover.md says how each slot is
filled, so every slot of the template must be named there verbatim. The kickoff hands the contract over to kanevas:
token format 1.0, the products, the content classes and the rights.

For a Ruby reader: `re.findall` is `String#scan`; `set(...)` is `Set.new(...)`; unittest is Minitest.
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


class ShortKickoffTest(unittest.TestCase):
    def test_short_kickoff_slots(self):
        kickoff, handover = read(KICKOFF), read(HANDOVER)
        slots = sorted(set(SLOT.findall(kickoff)))
        self.assertTrue(slots, "the short kickoff has no <…> slots")
        self.assertEqual([slot for slot in slots if slot not in handover], [],
                         "slots of kanevas-kickoff.md that references/handover.md does not explain")
        self.assertLessEqual(len(kickoff.splitlines()), 25, "the short kickoff is at most 25 lines")

    def test_short_kickoff_names_contract(self):
        kickoff = read(KICKOFF)
        for part in ("kanevas", "design/tokens.json", '"formatVersion": "1.0"', "tailoring.brief.products",
                     "`content`", "Rights", "source.rights"):
            self.assertIn(part, kickoff)


if __name__ == "__main__":
    unittest.main()
