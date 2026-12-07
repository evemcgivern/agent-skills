"""Plain writing: short sentences, one word for one thing, no jargon, no claims."""

import re
import sys
import unittest
from datetime import timedelta
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_fog_cli import Base, BoardLimitTests, items  # noqa: E402

TEXT = (SKILL / "SKILL.md").read_text(encoding="utf-8")


def sentences(text):
    return [s for s in re.split(r"(?<=[.?!:])\s+", re.sub(r"`[^`]*`", "X", text)) if s]


class Rules(unittest.TestCase):
    def part(self):
        return TEXT.split("## Plain writing")[1].split("\n## ")[0]

    def test_skill_has_the_rules(self):
        part = self.part()
        for words in ("short sentences", "one instruction", "same word",
                      "no jargon", "friendly"):
            self.assertIn(words, part)

    def test_the_rules_follow_themselves(self):
        for sentence in sentences(self.part()):
            self.assertLessEqual(len(sentence.split()), 20, sentence)
        self.assertNotIn(";", self.part())

    def test_no_claim_of_a_standard(self):
        for name in ("SKILL.md", "README.md", "CHANGELOG.md", "scripts/fog.py"):
            text = (SKILL / name).read_text(encoding="utf-8")
            if name == "README.md":
                # The one place it is named: the credit, which claims nothing.
                before, credit = text.split("**Credits.**", 1)
                credit, after = credit.split("\n## ", 1)
                self.assertIn("uses ideas from ASD-STE100 and is not checked against it",
                              credit)
                text = before + after
            text = text.lower()
            self.assertNotIn("ste100", text, name)
            self.assertNotIn("simplified technical english", text, name)


class Messages(Base):
    session = BoardLimitTests.session

    def test_a_session_with_no_end_is_said_in_plain_words(self):
        source = (SKILL / "scripts" / "fog.py").read_text(encoding="utf-8")
        self.assertNotIn("end of turn", source)
        self.assertIn("stopped part way", source)

    def test_board_lines_use_one_word_for_one_thing(self):
        self.ok("wait-you", "atlas", "pick")
        self.ok("wait-other", "site", "review", "--who", "Sam")
        shown = self.ok("board", "--all")
        # "waiting on someone else" is the name of the other list. Not "others".
        self.assertNotIn("others", shown.lower())
        self.assertNotIn("stalled", shown)


if __name__ == "__main__":
    unittest.main()
