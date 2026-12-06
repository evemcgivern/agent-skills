"""After "low", "medium" or "high", the reply offers a break. "take a break" or
"break" right after that draws the BREAK TIME box, once."""

import time
import unittest

from focus_base import Base

import settings  # noqa: E402  (focus_base sets the import path)
import focus  # noqa: E402


class BreakAfterAnswer(Base):
    def setUp(self):
        super().setUp()
        settings.save(checkin_minutes=45, top3=False)

    def answered(self, answer, sid="a"):
        """A check-in box was shown, and the user answered it."""
        self.write_state(checkin={"last": time.time() - 3000, "sid": "", "at": 0})
        self.assertIn("CHECK-IN", self.text(self.say("start", session_id=sid)))
        out = self.say(answer, session_id=sid)
        self.assertIn("CHECK-IN", self.text(out))
        return out

    def test_a_break_is_taken_once_after_each_energy_answer(self):
        for answer in ("low", "medium", "high"):
            for word in ("take a break", "Break."):
                with self.subTest(answer=answer, word=word):
                    self.answered(answer)
                    out = self.say(word, session_id="a")
                    self.assertIn("BREAK TIME", self.text(out))
                    self.assertIn("Add nothing.", out["hookSpecificOutput"]["additionalContext"])
                    self.assertIsNone(self.say(word, session_id="a"))  # only once

    def test_the_next_message_ends_the_offer(self):
        self.answered("low")
        self.assertIsNone(self.say("hello", session_id="a"))
        self.assertIsNone(self.say("take a break", session_id="a"))

    def test_another_session_cannot_take_it_and_does_not_end_it(self):
        self.answered("low")
        self.assertIsNone(self.say("take a break", session_id="b"))
        self.assertIn("BREAK TIME", self.text(self.say("take a break", session_id="a")))

    def test_it_runs_out(self):
        self.answered("medium")
        state = self.state()
        state["checkin"]["offer_at"] = time.time() - focus.ANSWER_S - 5
        self.write_state(**state)
        self.assertIsNone(self.say("take a break", session_id="a"))

    def test_a_bare_break_with_no_offer_is_an_ordinary_word(self):
        self.assertIsNone(self.say("take a break", session_id="a"))
        self.answered("low")
        self.say("take a break", session_id="a")
        self.assertIsNone(self.say("break", session_id="a"))

    def test_a_break_answers_the_box_without_an_offer_left_over(self):
        self.write_state(checkin={"last": time.time() - 3000, "sid": "", "at": 0})
        self.say("start", session_id="a")
        self.assertIn("BREAK TIME", self.text(self.say("break", session_id="a")))
        self.assertIsNone(self.say("break", session_id="a"))

    def test_the_offer_holds_only_a_session_id_and_a_time(self):
        self.answered("low")
        offer = self.state()["checkin"]
        self.assertEqual(sorted(offer), ["at", "last", "offer", "offer_at", "sid"])
        self.assertEqual(offer["offer"], "a")


if __name__ == "__main__":
    unittest.main()
