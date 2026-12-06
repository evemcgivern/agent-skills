"""Reply layout: topic first, short bullets, five at most, and say what is left."""

import sys
import unittest
from datetime import timedelta
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_fog_cli import Base, BoardLimitTests  # noqa: E402

TEXT = (SKILL / "SKILL.md").read_text(encoding="utf-8")


class Lists(Base):
    session = BoardLimitTests.session

    def test_ideas_show_the_newest_five_and_count_the_rest(self):
        for n in range(7):
            self.idea(f"idea{n}", "map")
        out = self.ok("ideas").splitlines()
        self.assertEqual([l.split(" (")[0] for l in out[:5]],
                         [f"- map: idea{n}" for n in range(2, 7)])
        self.assertEqual(out[5:], ['2 more left (say "show every idea")'])
        self.assertEqual(len(self.ok("ideas", "--full").splitlines()), 7)
        self.assertEqual(len(self.json("ideas")["items"]), 7)

    def test_five_or_fewer_have_no_count_line(self):
        for n in range(5):
            self.idea(f"idea{n}", "map")
        out = self.ok("ideas").splitlines()
        self.assertEqual(len(out), 5)
        self.assertTrue(all(l.startswith("- map: ") for l in out))

    def test_sessions_show_the_newest_five_and_count_the_rest(self):
        for n in range(6):
            self.session(n, age=timedelta(minutes=30 - n))
        out = self.ok("sessions").splitlines()
        self.assertTrue(out[0].startswith("- p05 (Claude Code): "))
        self.assertEqual(out[5:], ['1 more left (say "list every session")'])
        self.assertEqual(len(self.ok("sessions", "--full").splitlines()), 6)
        self.assertEqual(len(self.json("sessions")["sessions"]), 6)

    def test_the_board_stays_a_box_with_every_line(self):
        for n in range(7):
            self.ok("wait-you", f"t{n}", "pick")
        self.assertEqual(self.ok("board").count(": pick ("), 7)  # START HERE shows one


class Words(unittest.TestCase):
    def test_skill_states_the_layout(self):
        part = TEXT.split("## Reply layout")[1].split("\n## ")[0]
        for words in ("topic first", "short bullets", "5 at most", "how many are left",
                      "The board stays a box"):
            self.assertIn(words, part)
        rows = {l.split("|")[1].strip(): l.split("|")[2].strip()
                for l in TEXT.splitlines() if l.startswith('| "')}
        self.assertEqual(rows['"show every idea"'], "`ideas --full`")
        self.assertEqual(rows['"list every session"'], "`sessions --full`")
        for phrase in ("show every idea", "list every session"):
            self.assertIn(f'\\"{phrase}\\"', TEXT.split("---")[1])


if __name__ == "__main__":
    unittest.main()
