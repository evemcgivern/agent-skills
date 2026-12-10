"""Top of mind: items that match rank first in the top 3. Synthetic data only."""

import json
import re
import unittest

from focus_base import Base


class TopOfMind(Base):
    def four(self):
        """Four waiting sessions, the oldest first. The newest is trail-map."""
        for number, (minutes, name) in enumerate(
                ((400, "alpha"), (300, "bravo"), (200, "charlie"), (100, "trail-map")), 1):
            self.session(number, minutes=minutes, folder_name=name)

    def box(self, *args):
        done = self.fog(*args)
        self.assertEqual(done.returncode, 0, done.stderr)
        return done.stdout

    def test_a_match_ranks_first_and_says_why(self):
        self.four()
        self.box("top-of-mind", "--", "trail-map")
        out = self.box("top3")
        self.assertIn("1. (board", out)
        self.assertLess(out.index("trail-map"), out.index("alpha"))
        self.assertIn("Top of mind: trail-map", out)
        self.assertNotIn("charlie -", out.split("Still here")[0])
        self.assertIn("Still here, moved down:", out)

    def test_hyphens_and_spaces_are_the_same(self):
        import focus
        self.assertTrue(focus.mentions("trail map", "trail-map"))
        self.assertTrue(focus.mentions("trail-map", "the trail map"))
        self.assertTrue(focus.mentions("launch fog-study", "launch the fog study"))
        self.assertFalse(focus.mentions("launch fog-study", "fog study notes"))
        self.assertFalse(focus.mentions("fog-study", "brain-fog-horn"))
        self.assertFalse(focus.mentions("tax", "taxes"))

    def test_one_shared_word_is_not_a_match(self):
        import focus
        self.assertFalse(focus.mentions("tax return", "check the return value"))
        self.assertFalse(focus.mentions("new site", "a new idea"))
        self.assertTrue(focus.mentions("tax return", "return the tax form"))
        self.assertTrue(focus.mentions("the new site", "new site draft"))
        self.assertFalse(focus.mentions("get out", "out of tea"))

    def test_without_a_top_of_mind_no_step_is_looked_up(self):
        import focus
        entry = focus.Entry("k", "t", "n", None, (), False, "p")
        looked = focus.open_steps
        self.addCleanup(setattr, focus, "open_steps", looked)
        focus.open_steps = lambda: self.fail("read the ideas file")
        self.assertIsNone(focus.first_match(entry, [], {}))

    def test_an_unmatched_thing_gets_a_short_line_and_no_row(self):
        self.four()
        self.box("top-of-mind", "--", "taxes")
        out = self.box("top3")
        self.assertIn("taxes: nothing saved yet", out)
        self.assertNotIn("Top of mind:", out)
        self.assertLess(out.index("alpha"), out.index("bravo"))

    def test_a_saved_idea_counts_as_saved(self):
        self.four()
        self.box("idea", "--", "file the taxes")
        self.box("top-of-mind", "--", "taxes")
        self.assertNotIn("nothing saved yet", self.box("top3"))

    def test_waiting_on_someone_else_counts_as_saved(self):
        self.four()
        self.box("wait-other", "--who", "Sam", "taxes", "send the taxes")
        self.box("top-of-mind", "--", "taxes")
        self.assertNotIn("nothing saved yet", self.box("top3"))

    def test_a_board_line_put_off_today_counts_as_saved(self):
        self.four()
        self.box("wait-you", "money", "send the taxes")
        number = re.search(r"(\d+)\. money", self.box("board")).group(1)
        self.box("not-today", number)
        self.box("top-of-mind", "--", "taxes")
        self.assertNotIn("nothing saved yet", self.box("top3"))

    def test_a_session_put_off_today_counts_as_saved(self):
        self.session(1, reply="File the taxes?")
        found = re.search(r"(\d+)\. ", self.box("board"))
        self.box("not-today", found.group(1))
        self.box("top-of-mind", "--", "taxes")
        out = self.box("top3")
        self.assertIn("Nothing is waiting.", out)
        self.assertNotIn("nothing saved yet", out)

    def test_a_next_step_can_match(self):
        self.four()
        self.box("idea", "--project", "delta", "--", "Next step: book the dentist")
        self.box("idea", "--project", "echo", "--", "Next step: open the form")
        self.box("top-of-mind", "--", "dentist")
        out = self.box("top3")
        self.assertLess(out.index("delta"), out.index("echo"))

    def test_show_replace_and_clear(self):
        self.assertIn("No top of mind", self.box("top-of-mind"))
        self.box("top-of-mind", "--", "trail-map, taxes")
        self.assertIn("- taxes", self.box("top-of-mind"))
        self.box("top-of-mind", "--off")
        self.assertIn("No top of mind", self.box("top-of-mind"))

    def test_refuses_more_than_three_or_too_long(self):
        for text in ("a1, b2, c3, d4", "x" * 41, " , "):
            self.assertNotEqual(self.fog("top-of-mind", "--", text).returncode, 0, text)
        self.assertFalse((self.dir / "settings.json").exists())

    def test_says_when_it_is_old(self):
        self.four()
        self.box("top-of-mind", "--", "alpha")
        self.assertNotIn("days old", self.box("top3"))
        path = self.dir / "settings.json"
        found = json.loads(path.read_text(encoding="utf-8"))
        found["top_of_mind_day"] = "2020-01-01"
        path.write_text(json.dumps(found), encoding="utf-8")
        self.assertIn("days old", self.box("top3"))

    def test_the_session_start_box_uses_it_and_the_agent_never_sees_it(self):
        self.four()
        self.box("top-of-mind", "--", "trail-map")
        out = self.start()
        self.assertIn("Top of mind: trail-map", self.text(out))
        self.assertNotIn("trail-map", json.dumps(out["hookSpecificOutput"]))


if __name__ == "__main__":
    unittest.main()
