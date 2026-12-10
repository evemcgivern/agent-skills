"""Interests, the on and off setting and the picture so far. Synthetic data only."""

from __future__ import annotations

import json
import unittest

from test_study_cli import NO_SITTING, CliBase


class PicturesTest(CliBase):
    def state(self) -> dict:
        return json.loads(self.out("pictures")[0])

    def sit_down(self):
        path = self.write_doc("a.md", "# One\ntext\n# Two\ntext\n")
        self.out("cut", "--", path, "One", "line 1", "Two", "line 3")
        self.out("sit", "--plan", "2", path)
        return path

    def test_a_new_reader_is_to_be_asked(self):
        self.assertEqual(self.state(), {
            "state": "ask", "interests": [], "interest": None, "picture": ""})
        self.assertFalse((self.dir / "study-pictures.json").exists())

    def test_saved_interests_are_reused(self):
        self.assertEqual(self.out("pictures", "save", "--", "chess", "baking"),
                         ["Saved on this computer: chess, baking."])
        self.assertEqual(self.state(), {
            "state": "on", "interests": ["chess", "baking"],
            "interest": "chess", "picture": ""})

    def test_a_skip_is_remembered(self):
        self.assertEqual(self.out("pictures", "save"),
                         ["Skipped. You will not be asked again."])
        self.assertEqual(self.state()["state"], "none")

    def test_off_and_on_keep_the_interests(self):
        self.out("pictures", "save", "--", "chess")
        self.assertEqual(self.out("pictures", "off"), ["Pictures are off."])
        self.assertEqual(self.state()["state"], "off")
        self.assertEqual(self.out("pictures", "on"), ["Pictures are on."])
        self.assertEqual(self.state()["interest"], "chess")

    def test_pictures_on_after_a_skip_asks_again(self):
        self.out("pictures", "save")
        self.out("pictures", "on")
        self.assertEqual(self.state()["state"], "ask")

    def test_off_before_asking_means_no_question(self):
        self.out("pictures", "off")
        self.assertEqual(self.state()["state"], "off")

    def test_next_goes_round_the_interests(self):
        self.out("pictures", "save", "--", "chess", "baking")
        self.assertEqual(self.out("pictures", "next"), ["Now using: baking."])
        self.assertEqual(self.out("pictures", "next"), ["Now using: chess."])

    def test_next_needs_a_second_interest(self):
        self.out("pictures", "save", "--", "chess")
        self.assertEqual(self.out("pictures", "next"),
                         ["No other interest is saved."])

    def test_more_than_three_interests_are_refused(self):
        self.refused("pictures", "save", "--", "a", "b", "c", "d")
        self.assertEqual(self.state()["state"], "ask")

    def test_interests_are_cleaned_and_empty_ones_dropped(self):
        self.out("pictures", "save", "--", "  board\n games‮ ", " ")
        self.assertEqual(self.state()["interests"], ["board games"])

    def test_the_picture_so_far_survives_a_new_sitting(self):
        self.out("pictures", "save", "--", "chess", "baking")
        path = self.sit_down()
        self.assertEqual(self.out("pictures", "line", "--", "A board with one king."),
                         ["Picture saved."])
        self.out("stop")
        self.out("sit", "--plan", "1", path)
        self.assertEqual(self.state()["picture"], "A board with one king.")
        # A picture made from one interest is not carried to another.
        self.out("pictures", "next")
        self.assertEqual(self.state()["picture"], "")

    def test_cutting_again_keeps_the_picture(self):
        self.out("pictures", "save", "--", "chess")
        path = self.sit_down()
        self.out("pictures", "line", "--", "A board.")
        self.out("cut", "--", path, "One", "line 1")
        self.out("sit", "--plan", "1", path)
        self.assertEqual(self.state()["picture"], "A board.")

    def test_a_picture_needs_a_sitting_and_an_interest(self):
        self.out("pictures", "save", "--", "chess")
        self.assertEqual(self.out("pictures", "line", "--", "x"), [NO_SITTING])
        self.out("pictures", "forget")
        self.sit_down()
        self.refused("pictures", "line", "--", "x")

    def test_forget_removes_interests_and_every_picture(self):
        self.out("pictures", "save", "--", "chess")
        self.sit_down()
        self.out("pictures", "line", "--", "A chess board.")
        self.assertEqual(self.out("pictures", "forget"),
                         ["Forgot your interests and their pictures."])
        self.assertEqual(self.state()["state"], "ask")
        kept = "".join(p.read_text(encoding="utf-8")
                       for p in self.dir.glob("study-*.json"))
        self.assertNotIn("chess", kept.lower())

    def test_a_foreign_settings_file_is_left_alone(self):
        path = self.dir / "study-pictures.json"
        for content in ("not mine", '{"format": 1, "on": "yes"}'):
            path.write_text(content, encoding="utf-8")
            self.refused("pictures")
            self.refused("pictures", "off")
            self.assertEqual(path.read_text(encoding="utf-8"), content)

    def test_an_unknown_action_is_refused(self):
        for words in (["shout"], ["on", "extra"], ["line"]):
            done = self.study("pictures", *words)
            self.assertNotEqual(done.returncode, 0, words)


if __name__ == "__main__":
    unittest.main()
