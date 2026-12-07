"""A shorter board: one START HERE line, one "out of date" note, rows of 2 lines at
most, and choices without a doubled number. The choice "Show my top 3"."""

import json
import sys
import unittest
from datetime import timedelta
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_fog_cli import BoardLimitTests, items  # noqa: E402
from test_manage import Manage  # noqa: E402

NOTE = "Session lines may be out of date."
LONG = "Should we ship the new map tiles now or wait for the review of every screen " * 3 + "today?"


class Short(Manage):
    def box_rows(self, *args):
        return [line for line in self.ok("board", *args).splitlines()
                if line.startswith("║")]

    def test_the_suggested_item_is_listed_once(self):
        self.session(1, "Ship the first?", age=timedelta(hours=9))
        self.session(2, "Ship the second?", age=timedelta(hours=3))
        shown = self.ok("board")
        self.assertEqual(shown.count("Ship the first?"), 1)
        self.assertIn("START HERE: ", shown.split("Ship the first?")[0].splitlines()[-1])
        self.assertEqual(shown.count("Ship the second?"), 1)
        self.assertEqual(len(self.json("board")["you"]), 2)  # the JSON keeps both

    def test_a_board_line_that_is_suggested_is_listed_once(self):
        self.write_board([self.line("atlas", "pick a color", "aaaa", "2020-01-01 10:00")])
        self.assertEqual(self.ok("board").count("pick a color"), 1)

    def test_start_here_keeps_its_waiting_time_when_the_question_is_long(self):
        self.session(1, LONG, age=timedelta(hours=9))
        rows = self.rows(section="NEEDS YOU")
        self.assertEqual(len(rows), 2)  # START HERE, then the one note
        self.assertRegex(rows[0], r"^START HERE: 1\. p01: .*… \(waiting 9 hours\)$")
        self.assertEqual(len([l for l in self.box_rows() if "START HERE" in l or l.startswith("║  ")]), 2)

    def test_out_of_date_is_said_once_at_the_bottom_of_needs_you(self):
        for n in range(4):
            self.session(n, f"Ship {n}?", age=timedelta(hours=9 - n))
        shown = self.ok("board")
        self.assertEqual(shown.count("may be out of date"), 1)
        rows = self.box_rows()
        self.assertTrue(rows[-1].startswith(f"║ > {NOTE}"))

    def test_a_board_with_no_session_says_nothing_about_logs(self):
        self.write_board([self.line("atlas", "pick", "aaaa")])
        self.assertNotIn("out of date", self.ok("board"))

    def test_a_row_is_cut_to_two_lines_with_an_ellipsis(self):
        self.write_board([self.line("atlas", "first one", "aaaa", "2020-01-01 10:00"),
                          self.line("site", LONG, "bbbb")])
        rows = self.box_rows()
        self.assertEqual(len(rows), 4)  # START HERE (1 or 2 lines), then the row, cut at 2
        long = [r for r in rows if "site" in r or r.startswith("║   ")]
        self.assertTrue(any("…" in r for r in rows))
        self.assertLessEqual(len(long), 3)
        for row in rows:
            self.assertEqual(len(row), len(rows[0]))

    def test_the_other_boxes_keep_the_same_limits(self):
        self.session(1, LONG, age=timedelta(days=5))
        self.session(2, LONG, age=timedelta(days=6))
        self.assertTrue(all(len(r) <= 52 for r in self.ok("board", "--older").splitlines()))


class Choices(Manage):
    def choices(self, *args):
        return json.loads(self.ok("board", "--json", *args))["choices"]

    def test_the_number_is_not_in_front(self):
        self.session(1, age=timedelta(hours=5))
        self.session(2, age=timedelta(hours=3))
        got = self.choices()
        for choice in got[:2]:
            self.assertRegex(choice, r"^p0\d: .* \(board \d+\)$")
            self.assertNotRegex(choice, r"^\d")
        self.assertNotIn("Item", " ".join(got))
        self.assertNotIn("Session with this title", " ".join(got))

    def test_show_my_top_3_is_a_choice_when_there_is_room(self):
        self.session(1, age=timedelta(hours=5))
        got = self.choices()
        self.assertEqual([got[0].split(":")[0], got[1:]], ["p01", ["Show my top 3", "Something else"]])

    def test_ideas_and_top_3_both_fit_with_one_item(self):
        self.session(1, age=timedelta(hours=5))
        self.idea("zoom")
        got = self.choices("--ideas")
        self.assertEqual(got[1:], ["Your ideas", "Show my top 3", "Something else"])
        self.assertEqual(len(got), 4)

    def test_the_list_never_goes_past_four(self):
        for n in range(6):
            self.session(n, age=timedelta(hours=9 - n))
        self.idea("zoom")
        got = self.choices("--ideas")
        self.assertEqual(len(got), 4)
        self.assertNotIn("Show my top 3", got)
        self.assertEqual(got[-1], "Something else")

    def test_two_items_leave_room_for_one_more(self):
        self.session(1, age=timedelta(hours=5))
        self.session(2, age=timedelta(hours=3))
        self.idea("zoom")
        got = self.choices("--ideas")
        self.assertEqual(got[2:], ["Your ideas", "Something else"])

    def test_no_top_3_choice_when_it_is_off_or_nothing_waits(self):
        self.session(1, age=timedelta(hours=5))
        self.ok("top3", "--off")
        self.assertNotIn("Show my top 3", self.choices())
        self.ok("top3", "--on")
        self.assertIn("Show my top 3", self.choices())

    def test_nothing_waiting_has_no_top_3_choice(self):
        self.assertEqual(self.choices(), ["The whole board", "Something else"])

    def test_the_hook_note_explains_the_choice(self):
        import idea_hook
        for words in ("ends with (board N)", "Show my top 3", "Skill tool",
                      "no description of your own", "Session with this title"):
            self.assertIn(words, idea_hook.ON_SCREEN)


class Words(unittest.TestCase):
    TEXT = (SKILL / "SKILL.md").read_text(encoding="utf-8")

    def rule(self, number):
        return next(l for l in self.TEXT.splitlines() if l.startswith(f"{number}. "))

    def test_the_skill_says_the_same(self):
        for words in ('"(board N)"', "no filler", '"Show my top 3"'):
            self.assertIn(words, self.rule(12) + self.rule(13))
        self.assertIn("Skill tool", self.rule(13))
        self.assertIn("`top3`", self.rule(13))


if __name__ == "__main__":
    unittest.main()
