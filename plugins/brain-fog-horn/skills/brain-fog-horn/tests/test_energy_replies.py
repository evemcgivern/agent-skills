"""The reply to "low", "medium" or "high": still pictures, plain lines, 44 columns at
most. The pictures are decoration. Nothing is timed. No benefit is claimed."""

import re
import time
import unittest

from focus_base import Base, SKILL

import settings  # noqa: E402  (focus_base sets the import path)
import focus  # noqa: E402

README = (SKILL / "README.md").read_text(encoding="utf-8")
FORBIDDEN = ("improve", "performance", "productiv", "proven", "cures", "treat", "diagnos")


class Replies(Base):
    def lines(self, answer):
        return focus.energy_reply(answer, time.time())

    def test_every_line_fits_the_box(self):
        self.session(1, 20, reply="Short?")
        self.session(2, 8 * 1440, reply="A very long question " * 12 + "?")
        for answer in ("low", "medium", "high"):
            for line in self.lines(answer):
                self.assertLessEqual(len(line), focus.INNER, (answer, line))
            focus.frame("CHECK-IN", self.lines(answer))  # refuses a line that is too wide

    def test_low_has_a_still_clock_the_break_line_and_the_small_item(self):
        self.session(1, 20, reply="Short?")
        lines = self.lines("low")
        self.assertEqual(lines[:len(focus.CLOCK)], focus.CLOCK)
        self.assertIn('A short break may help. Say "take a break".', lines)
        self.assertIn("One small thing is waiting:", lines)
        self.assertRegex(lines[-1], r"^Board \d+: Short\?$")

    def test_the_item_shows_the_question_cut_to_two_lines(self):
        self.session(1, 8 * 1440, reply="Which of the three options should we use for "
                     "the first version of this project, given the deadline and the "
                     "budget we talked about last week at length?")
        lines = self.lines("high")
        at = lines.index("Good energy. Your longest-waiting item is:")
        shown = lines[at + 1:lines.index("", at)]
        self.assertEqual(len(shown), 2)
        self.assertTrue(shown[0].startswith("Board "))
        self.assertTrue(shown[1].startswith("   "))
        self.assertTrue(shown[1].endswith("…"))
        self.assertNotIn("p1", " ".join(shown))
        self.session(3, 1, reply="x" * 30 + " " + "y" * 30 + " " + "z" * 30 + " ?")
        for answer in ("low", "high"):
            for line in self.lines(answer):
                self.assertLessEqual(len(line), focus.INNER)

    def test_low_with_nothing_small_has_no_item_part(self):
        lines = self.lines("low")
        self.assertEqual(lines, focus.CLOCK + ["", 'A short break may help. Say "take a break".'])

    def test_medium_says_look_away_and_does_not_push_a_break(self):
        lines = self.lines("medium")
        self.assertEqual(lines, ["Look away from the screen for", "15 to 30 seconds.",
                                 "Then carry on.", "", 'Or say "cards".'])
        self.assertNotIn("break", " ".join(lines))

    def test_high_shows_a_sun_and_the_longest_waiting_item(self):
        self.session(1, 8 * 1440, reply="Oldest one?")
        self.session(2, 20, reply="Newest one?")
        lines = self.lines("high")
        self.assertEqual(lines[:3], focus.SUN)
        self.assertIn("Good energy. Your longest-waiting item is:", lines)
        self.assertRegex(lines[lines.index("Good energy. Your longest-waiting item is:") + 1],
                         r"^Board \d+: Oldest one\?$")
        self.assertEqual(lines[-1], "Or pick your own.")

    def test_high_with_no_item_leaves_that_part_out(self):
        self.assertEqual(self.lines("high"), focus.SUN + ["", "Good energy."])

    def test_no_timer_no_countdown_and_no_health_claim(self):
        every = " ".join(self.lines("low") + self.lines("medium") + self.lines("high"))
        for word in FORBIDDEN:
            self.assertNotIn(word, every.lower())
        self.assertNotRegex(every, r"\d+:\d\d")
        self.assertNotRegex(every, r"\bin \d+ (seconds|minutes)")
        self.assertIn("may help", every)
        self.assertEqual(self.lines("low")[:len(focus.CLOCK)], focus.CLOCK)  # a still picture, the same every time

    def test_the_reply_is_drawn_in_the_check_in_box_after_an_answer(self):
        settings.save(checkin_minutes=45, top3=False)
        self.write_state(checkin={"last": time.time() - 3000, "sid": "", "at": 0})
        self.say("start", session_id="a")
        text = self.text(self.say("medium", session_id="a"))
        self.assertIn("╔═ CHECK-IN", text)
        self.assertIn("║ Look away from the screen for", text)


class Documented(unittest.TestCase):
    def rows(self):
        start = README.index("## What you can say")
        text = README[start:README.index("\n## ", start + 5)]
        return [x for x in text.splitlines() if x.startswith("| ") and not x.startswith("| **Area**")]

    def test_the_readme_rows_say_no_research_and_name_the_pictures_as_decoration(self):
        rows = {r.split(" | ")[1]: r for r in self.rows()}
        for word in ('"medium" (after a box)', '"high" (after a box)'):
            self.assertTrue(rows[word].rstrip(" |").endswith(" | No research behind it"), word)
        low = next(r for c, r in rows.items() if c.startswith('"low"'))
        self.assertIn("clock", low)
        self.assertIn("decoration", README)
        self.assertIn("runs no timer", README)

    def test_the_readme_has_the_replies_word_for_word(self):
        for line in ("Look away from the screen for 15 to 30 seconds.",
                     "Good energy. Your longest-waiting item is:",
                     'A short break may help. Say "take a break".'):
            self.assertIn(line, re.sub(r"\s+", " ", README.replace("║", " ")))


if __name__ == "__main__":
    unittest.main()
