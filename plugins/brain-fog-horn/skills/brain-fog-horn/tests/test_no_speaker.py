"""No box says "I" or "me". A box has no speaker. After a box, the agent adds nothing."""

import re
import time
import unittest

from focus_base import Base, SKILL
import settings  # noqa: E402  (focus_base sets the import path)
import focus  # noqa: E402
import idea_hook  # noqa: E402
import board_hook  # noqa: E402

SPEAKER = re.compile(r"\b(I|me|I'll|I'm|I've|my own)\b")
TEXT = (SKILL / "SKILL.md").read_text(encoding="utf-8")


class NoSpeaker(Base):
    def assertClean(self, lines, where):
        for line in lines:
            # A phrase the user says, in quotes, is not the box speaking.
            self.assertIsNone(SPEAKER.search(re.sub(r'"[^"]*"', "", line)), (where, line))

    def test_the_cat_boxes_and_the_reminder_have_no_speaker(self):
        for name, lines in (("one", focus.CAT_ONE), ("three", focus.CAT_THREE),
                            ("break", focus.CAT_BREAK), ("leaving", idea_hook.LEAVING_BOX)):
            self.assertClean(lines, name)
        self.assertIn(" Or ignore this and carry on.", focus.CAT_ONE)
        self.assertIn(" A short break. This seat stays warm.", focus.CAT_BREAK)

    def test_every_box_the_tool_draws_has_no_speaker(self):
        for number, minutes in ((1, 8 * 1440), (2, 4 * 1440)):
            self.session(number, minutes)
        shown = [self.fog("top3").stdout, self.fog("board").stdout,
                 self.fog("tip").stdout, self.fog("tip", "--all").stdout,
                 self.fog("checkin").stdout]
        for answer in ("low", "medium", "high", "break"):
            settings.save(checkin_minutes=45, top3=False)
            self.write_state(checkin={"last": time.time() - 3000, "sid": "", "at": 0})
            self.say("start", session_id="a")
            shown.append(self.text(self.say(answer, session_id="a")))
        for text in shown:
            self.assertClean(text.splitlines(), text[:30])

    def test_the_notes_tell_the_agent_to_add_nothing(self):
        sentence = "The box is the whole reply. Add nothing."
        self.assertEqual(focus.ADD_NOTHING, sentence)
        self.assertEqual(idea_hook.ADD_NOTHING, sentence)
        for note in (focus.answer_note("check-in box"), focus.answer_note("top 3 box"),
                     idea_hook.LEAVING_NOTE, idea_hook.TIP_SHOWN,
                     idea_hook.TOP3_SHOWN, idea_hook.ON_SCREEN, board_hook.NOTE):
            self.assertIn(sentence, note)

    def test_a_box_beside_a_message_does_not_swallow_it(self):
        self.assertNotIn("whole reply", focus.NOTE_BOX)
        self.assertNotIn("Add nothing", focus.NOTE_BOX)
        for words in ("does not answer the user's message", "run any command it asks"):
            self.assertIn(words, focus.NOTE_BOX)

    def test_the_skill_says_the_same(self):
        rule = next(l for l in TEXT.splitlines() if l.startswith("16. "))
        self.assertIn("The box is the whole reply. Add nothing.", rule)
        for said in ("Low is fine.", "Enjoy your break."):
            self.assertIn(said, rule)  # named, so the agent knows what not to say


if __name__ == "__main__":
    unittest.main()
