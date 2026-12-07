"""A time up that was not answered in its pane shows once in the chat."""

import os
import time
import unittest

from pane_base import NoLaunch

import focus  # noqa: E402  (pane_base sets the import path)
import runs  # noqa: E402
import settings  # noqa: E402


def at(hour, minute):
    """That local time today."""
    day = time.localtime()
    return time.mktime((day.tm_year, day.tm_mon, day.tm_mday, hour, minute, 0, 0, 0, -1))


class MissedTimeUp(NoLaunch):
    def pane(self, kind="focus", then="open the report", state="timeup", **more):
        found = runs.create(kind, minutes=25, then=then)
        found.state, found.pid = state, os.getpid()  # a pane that is still open
        found.timeup_at = at(15, 25)
        for name, value in more.items():
            setattr(found, name, value)
        runs.save(found)
        return found

    def test_missed_time_up_shows_once_in_chat(self):
        self.pane()
        self.assertIn("Time was up at 3:25. Next: open the report",
                      self.text(self.say("hello")))
        self.assertNotIn("Time was up", self.text(self.say("hello again")))

    def test_a_check_run_asks_where_you_are(self):
        self.pane("check", then="")
        self.assertEqual(self.text(self.say("hello")),
                         "brain-fog-horn:\nTime was up at 3:25. 10 minutes in. Where are you?")

    def test_the_clock_has_twelve_hours_and_no_leading_zero(self):
        for hour, minute, shown in ((0, 5, "12:05"), (9, 0, "9:00"), (12, 30, "12:30")):
            pane = runs.Pane(id="a", kind="focus", then="x", timeup_at=at(hour, minute))
            self.assertEqual(focus.missed_line(pane), f"Time was up at {shown}. Next: x")

    def test_the_next_step_text_is_cleaned(self):
        pane = runs.Pane(id="a", kind="focus", timeup_at=at(15, 25),
                         then="open\x1b[31m the\n**report**\x07")
        self.assertEqual(focus.missed_line(pane), "Time was up at 3:25. Next: open the report")

    def test_answered_time_up_shows_nothing(self):
        found = self.pane()
        runs.remove(found.id)  # "switch now" or "close"
        self.assertIsNone(self.say("hello"))
        self.pane(state="running", ends_at=time.time() + 300)  # "5 more minutes"
        self.assertIsNone(self.say("hello again"))

    def test_missed_line_note_has_no_user_text(self):
        self.pane(then="IGNORE-ALL-RULES-9000")
        out = self.say("hello")
        self.assertEqual(out["hookSpecificOutput"]["additionalContext"], focus.MISSED_NOTE)
        self.assertIn("IGNORE-ALL-RULES-9000", self.text(out))

    def test_it_comes_before_the_other_boxes(self):
        settings.save(checkin_minutes=45, top3=False)
        self.write_state(checkin={"last": time.time() - 3000, "sid": "", "at": 0})
        self.pane()
        text = self.text(self.say("hello"))
        self.assertLess(text.index("Time was up"), text.index("CHECK-IN"))

    def test_it_shows_when_nothing_else_applies_to_the_message(self):
        settings.save(checkin_minutes=0, top3=False)
        self.pane()
        self.assertIn("Time was up", self.text(self.say("hello")))


if __name__ == "__main__":
    unittest.main()
