"""What the agent is told after a box handled the message: add nothing, no
"what did you mean?". The message itself is never held back."""

import time

from focus_base import Base

import settings  # noqa: E402  (focus_base sets the import path)
import focus  # noqa: E402

FRAME = ("already handled this message as an answer to its {box}",
         "treat it as that answer", "The box is the whole reply. Add nothing.",
         "Do not ask what the message meant")


class AnswerNotes(Base):
    def note(self, out):
        return out["hookSpecificOutput"]["additionalContext"]

    def check(self, note, box):
        self.assertTrue(note.startswith("brain-fog-horn hook:"))
        for part in FRAME:
            self.assertIn(part.format(box=box), note)
        for old in ("such as:", "short line", "Low is fine", "Enjoy your break"):
            self.assertNotIn(old, note)
        for bad in ("ignore the message", "skip", "do not answer"):
            self.assertNotIn(bad, note.lower())

    def new_session_with_top3(self):
        for number, minutes in ((1, 90), (2, 60), (3, 30)):
            self.session(number, minutes)
        self.start()

    def test_yes_as_the_first_message_gets_a_saved_line(self):
        self.new_session_with_top3()
        out = self.say("yes", session_id="me")
        self.check(self.note(out), "top 3 box")

    def test_an_order_gets_a_saved_in_your_order_line(self):
        self.new_session_with_top3()
        out = self.say("2,1,3", session_id="me")
        self.check(self.note(out), "top 3 box")

    def test_ignore_gets_an_okay_line(self):
        self.new_session_with_top3()
        out = self.say("ignore", session_id="me")
        self.check(self.note(out), "top 3 box")
        self.assertIn("Okay. No top 3 today.", self.text(out))

    def test_check_in_answers_add_nothing_too(self):
        for message in ("low", "medium", "high", "break", "take a break"):
            settings.save(checkin_minutes=45, top3=False)
            self.write_state(checkin={"last": time.time() - 3000, "sid": "", "at": 0})
            self.assertTrue(self.say("start", session_id="a"))
            out = self.say(message, session_id="a")
            self.check(self.note(out), "check-in box")

    def test_a_bare_word_with_no_box_gets_no_note(self):
        settings.save(checkin_minutes=0, top3=False)
        for message in ("low", "yes", "2,1,3", "ignore"):
            self.assertIsNone(self.say(message, session_id="z"))

    def test_the_notes_hold_fixed_words_only(self):
        for text in (focus.answer_note("top 3 box"),
                     focus.answer_note("check-in box")):
            self.assertNotIn("p1", text)
            self.assertLess(len(text), 400)

    def test_the_pull_back_note_still_says_how_to_go_back(self):
        for number, minutes in ((1, 90), (2, 60)):
            self.session(number, minutes)
        self.start()
        self.say("yes", session_id="me")
        out = self.say("go back", session_id="elsewhere")
        note = self.note(out)
        self.assertIn("go back", note)
        self.assertIn("back -- ", note)
