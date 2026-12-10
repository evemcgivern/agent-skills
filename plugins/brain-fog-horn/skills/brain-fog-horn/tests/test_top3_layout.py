"""The TOP 3 boxes: action first, one short row for each item, never wrapped."""

import json
import re
import time
from datetime import datetime, timedelta

from focus_base import Base, inside

import fog  # noqa: E402  (focus_base sets the import path)
import focus  # noqa: E402

DAY = 1440


def rows(text):
    """The inside of every box row."""
    return inside(text)


class Suggestion(Base):
    def setUp(self):
        super().setUp()
        self.session(1, 8 * DAY)
        self.session(2, 4 * DAY)
        self.session(3, 2 * DAY)

    def test_the_whole_screen(self):
        text = self.text(self.start())
        self.assertEqual(rows(text), [
            'Say "yes" to keep these.',
            "Or type an order, like 2 1 3.",
            'Or "ignore".',
            "",
            "1. p1  (8 days)",
            "2. p2  (4 days)",
            "3. p3  (2 days)",
            "",
            'Or say "where was I?" for the full board.',
        ])

    def test_the_box_has_short_double_rules_and_no_side_borders(self):
        lines = self.text(self.start()).splitlines()[1:]
        self.assertTrue(lines[0].startswith("══ TOP 3 ═"))
        self.assertEqual(lines[-1], "═" * fog.RULE_WIDTH)
        self.assertNotIn("║", "".join(lines))

    def test_the_question_text_and_board_prefix_are_gone(self):
        text = self.text(self.start())
        for word in ("Ship", "Board ", "waiting", "?)"):
            self.assertNotIn(word, text)

    def test_the_example_order_fits_the_number_of_items(self):
        self.session(4, 1 * DAY)
        self.assertEqual(focus.action_lines(1), ['Say "yes" to keep this.', 'Or "ignore".'])
        for count, order in ((2, "2 1"), (3, "2 1 3")):
            self.assertEqual(focus.action_lines(count), [
                'Say "yes" to keep these.', f"Or type an order, like {order}.",
                'Or "ignore".'])
        self.assertTrue(all(len(l) <= focus.INNER for n in (1, 2, 3)
                            for l in focus.action_lines(n)))

    def test_after_a_reorder_the_board_number_shows_only_where_it_differs(self):
        self.start()
        out = self.say("2,1,3")
        self.assertEqual(rows(self.text(out))[:5], [
            "Saved. Your top 3 for today:", "",
            "1. (board 2) p2  (4 days)",
            "2. (board 1) p1  (8 days)",
            "3. p3  (2 days)"])
        again = rows(self.text(self.hook("SessionStart", session_id="two",
                                         source="startup")))
        self.assertEqual(again[0], "Your top 3 for today:")
        self.assertEqual(again[1:3], ['("change" to update)', ""])
        self.assertEqual(again[3:6], ["1. (board 2) p2  (4 days)",
                                      "2. (board 1) p1  (8 days)", "3. p3  (2 days)"])
        self.assertEqual(again[-1:], ['Or say "where was I?" for the full board.'])

    def test_the_command_uses_the_same_layout(self):
        shown = self.fog("top3").stdout
        self.assertEqual(rows(shown)[0], 'Say "yes" to keep these.')
        self.assertIn("1. p1  (8 days)", shown)
        self.fog("top3", "--yes")
        self.assertEqual(rows(self.fog("top3").stdout)[0], "Your top 3 for today:")


class PullBack(Base):
    def test_the_pull_back_box_has_one_row_for_the_item(self):
        self.session(1, 3 * DAY)
        self.session(2, 1 * DAY)
        self.start()
        self.say("yes")
        out = self.hook("UserPromptSubmit", session_id="elsewhere", prompt="hi")
        self.assertEqual(rows(self.text(out)), [
            "Your #1 is:", "1. p1  (3 days)", "", 'Say "go back" to open it.',
            "Or ignore this and carry on."])
        for line in self.text(out).splitlines()[1:]:
            self.assertLessEqual(fog.text_width(line), focus.INNER)


class LongAndOddTopics(Base):
    def test_a_long_topic_is_cut_on_a_word_with_an_ellipsis_and_never_wraps(self):
        name = "Quarterly Planning Workspace For The Whole Team"
        self.session(1, 8 * DAY, folder_name=name)
        self.session(2, 2 * DAY)
        text = self.text(self.start())
        row = next(r for r in rows(text) if r.startswith("1. "))
        self.assertTrue(row.endswith("…  (8 days)"), row)
        self.assertLessEqual(fog.text_width(row), focus.INNER)
        cut = row[len("1. "):-len("  (8 days)")].rstrip("…")
        self.assertTrue(name.startswith(cut), cut)
        self.assertTrue(name[len(cut)] == " ", "cut in the middle of a word")
        self.assertEqual(len([r for r in rows(text) if re.match(r"\d\. ", r)]), 2)

    def test_markdown_and_control_characters_are_stripped(self):
        self.session(1, 8 * DAY, folder_name="**Bold** `code` #tag [x]")
        text = self.text(self.start())
        for mark in ("*", "`", "#", "[", "]"):
            self.assertNotIn(mark, text)
        self.assertIn("1. Bold code tag x  (8 days)", text)

    def test_wide_characters_still_fit(self):
        self.session(1, 8 * DAY, folder_name="日本語のとても長いプロジェクトの名前です")
        lines = self.text(self.start()).splitlines()[1:]
        self.assertLessEqual(max(map(fog.text_width, lines)), focus.INNER)

    def test_an_empty_topic_still_shows_a_row(self):
        self.assertEqual(focus.clip("**", 20), "no topic")
        self.assertEqual(focus.clip("a " * 30, 9), "a a a a…")
        self.assertEqual(focus.clip("Supercalifragilistic", 6), "Super…")
        self.assertEqual(focus.clip("abc def", 7), "abc def")
        self.assertEqual(focus.clip("abc def", 6), "abc…")

    def test_a_row_that_is_too_long_is_refused_by_the_frame(self):
        with self.assertRaises(ValueError):
            focus.frame("TOP 3", ["x" * (focus.INNER + 1)])


SENTENCE = "We have a search page in progress and need a review"


class Labels(Base):
    def test_the_label_is_the_folder_not_the_sentence(self):
        self.session(1, 8 * DAY, folder_name="trail-map", title=SENTENCE)
        self.session(2, 4 * DAY, folder_name="photo-sort", title="Ok, sorting from kitchen")
        text = self.text(self.start())
        self.assertIn("1. trail-map - search page  (8 days)", text)
        self.assertIn("2. photo-sort - sorting kitchen  (4 days)", text)
        for words in ("We have", "Ok,", "progress and"):
            self.assertNotIn(words, text)

    def test_a_permission_line_uses_its_sessions_folder(self):
        self.session(1, 8 * DAY, folder_name="trail-map", title=SENTENCE)
        self.dir.mkdir(parents=True, exist_ok=True)
        since = (datetime.now() - timedelta(days=10)).strftime("%Y-%m-%d %H:%M")
        (self.dir / "board.md").write_text(
            "# Board\n\n## Waiting on you\n\n- [ ] **" + SENTENCE + "**: needs your OK."
            " Only noted, nothing approved or blocked. Answer in that session. · tool: "
            "Bash · session: sess-1 · since " + since + " · id: abcd\n",
            encoding="utf-8")
        shown = [r for r in rows(self.text(self.start())) if re.match(r"\d\. ", r)]
        self.assertTrue(shown and all(r[3:].startswith("trail-map") for r in shown), shown)

    def test_a_line_with_no_known_folder_uses_its_topic_then_untitled(self):
        self.fog("wait-you", "atlas", "pick a color")
        self.dir.joinpath("board.md").write_text(
            self.dir.joinpath("board.md").read_text(encoding="utf-8").replace(
                "## Waiting on someone else",
                "- [ ] click Finish · since 2020-01-01 · id: zzzz\n\n"
                "## Waiting on someone else", 1), encoding="utf-8")
        shown = rows(self.fog("top3").stdout)
        labels = sorted(r.split(". ", 1)[1].split("  (")[0] for r in shown
                        if re.match(r"\d\. ", r))
        self.assertEqual(labels, ["Untitled", "atlas"])

    def test_two_rows_with_one_project_get_a_short_word_from_their_topics(self):
        self.session(1, 8 * DAY, folder_name="trail-map", title=SENTENCE)
        self.session(2, 4 * DAY, folder_name="trail-map",
                     title="Sort the vacation photos for gifts")
        self.session(3, 2 * DAY, folder_name="atlas", title="Anything at all here")
        shown = [r for r in rows(self.text(self.start())) if re.match(r"\d\. ", r)]
        self.assertEqual(shown, ["1. trail-map - search page  (8 days)",
                                 "2. trail-map - Sort vacation  (4 days)",
                                 "3. atlas  (2 days)"])
        for row in shown:
            self.assertLessEqual(fog.text_width(row), focus.INNER)

    def test_two_rows_with_nothing_to_tell_them_apart_stay_as_they_are(self):
        self.session(1, 8 * DAY, folder_name="trail-map")
        self.session(2, 4 * DAY, folder_name="trail-map")
        shown = [r for r in rows(self.text(self.start())) if re.match(r"\d\. ", r)]
        self.assertEqual([r.split("  (")[0] for r in shown],
                         ["1. trail-map", "2. trail-map"])

    def test_the_pull_back_box_uses_the_folder_too(self):
        self.session(1, 3 * DAY, folder_name="trail-map", title=SENTENCE)
        self.session(2, 1 * DAY)
        self.start()
        self.say("yes")
        out = self.hook("UserPromptSubmit", session_id="elsewhere", prompt="hi")
        self.assertIn("1. trail-map - search page  (3 days)", self.text(out))
        self.assertNotIn("We have", self.text(out))

    def test_a_row_with_a_board_number_still_fits_without_cutting_the_label(self):
        from focus import Entry
        entry = Entry("k", "Photo upload is slow", "n", None, (), False, "recipe-box")
        row = focus.item_row(1, entry, {"k": 2})
        self.assertEqual(row, "1. (board 2) recipe-box - Photo upload slow")
        self.assertLessEqual(fog.text_width(row), focus.INNER)

    def test_label_rules_in_one_place(self):
        entry = focus.Entry
        self.assertEqual(focus.labels([entry("k", "", "n", None, (), False)]),
                         ["Untitled"])
        self.assertEqual(focus.labels([entry("k", "topic text", "n", None, (), False)]),
                         ["topic text"])
        self.assertEqual(focus.labels([entry("k", "topic text", "n", None, (), False,
                                             "*Proj*")]), ["Proj - topic text"])
        self.assertEqual(focus.labels([entry("k", "", "n", None, (), False, "Proj")]),
                         ["Proj"])


def label_of(project, topic, room=focus.INNER):
    return focus.load_fog().label_names([(project, topic)], [room], focus.clean)[0]


class Summary(Base):
    def test_every_label_is_project_dash_a_few_meaningful_words(self):
        self.assertEqual(label_of("trail-map", "We have a search page in progress"),
                         "trail-map - search page progress")
        self.assertEqual(label_of("atlas", "Sort the vacation photos for gifts"),
                         "atlas - Sort vacation photos gifts")

    def test_two_to_four_words_and_no_filler_or_project_words(self):
        name = label_of("atlas", "the atlas map and the new legal notes for it please")
        words = name.split(" - ")[1].split()
        self.assertTrue(2 <= len(words) <= 4, words)
        for word in ("the", "and", "for", "it", "please", "atlas"):
            self.assertNotIn(word, words)

    def test_no_usable_words_means_the_project_alone(self):
        for topic in ("", "map-app", "the and of it", "a b c", "..."):
            self.assertEqual(label_of("map-app", topic), "map-app")

    def test_the_summary_is_cut_first_on_a_word_then_the_project(self):
        name = label_of("atlas", "search page progress review needed", 20)
        self.assertEqual(name, "atlas - search page")
        self.assertEqual(label_of("atlas", "search page", 8), "atlas")
        self.assertEqual(focus.clip(label_of("a-very-long-project-name-indeed", "legal"),
                                    20), "a-very-long-project…")

    def test_a_label_never_ends_on_a_filler_word(self):
        for topic in ("fix the build in", "we need to look at the", "ship it to"):
            tail = label_of("atlas", topic).split()[-1].casefold()
            self.assertNotIn(tail, ("the", "in", "to", "at", "it", "of", "and"))

    def test_the_keywords_are_never_made_up(self):
        topic = "Prepare quarterly invoices, then email Dana"
        words = {w.strip(",").casefold() for w in topic.split()}
        shown = label_of("books", topic).split(" - ")[1].split()
        self.assertTrue(all(w.casefold() in words for w in shown))


class Wide(Base):
    """Every small box fits in 44 columns, with short rules."""
    FULL = 'Or say "where was I?" for the full board.'

    def test_the_text_width_is_44_and_a_rule_at_most_24(self):
        self.assertEqual(focus.INNER, 44)
        self.assertLessEqual(fog.RULE_WIDTH, 24)

    def test_every_line_of_every_small_box_fits(self):
        self.session(1, 8 * DAY, folder_name="trail-map", title=SENTENCE)
        self.session(2, 4 * DAY)
        self.session(3, 2 * DAY)
        self.fog("checkin", "--minutes", "5")
        boxes = [self.text(self.start()),
                 self.text(self.say("2,1,3")),
                 self.text(self.hook("UserPromptSubmit", session_id="elsewhere", prompt="hi"))]
        self.write_state(checkin={"last": time.time() - 99999, "sid": "", "at": 0})
        boxes.append(self.text(self.say("hello", session_id="c1")))
        self.assertIn("CHECK-IN", boxes[-1])
        boxes.append(self.text(self.say("break", session_id="c1")))
        self.assertIn("BREAK TIME", boxes[-1])
        for text in boxes:
            lines = inside(text)
            self.assertTrue(lines, boxes.index(text))
            self.assertLessEqual(max(map(fog.text_width, lines)), focus.INNER, text)
            for line in text.splitlines():
                if line.startswith("═"):
                    self.assertLessEqual(fog.text_width(line), 24, text)

    def test_the_two_or_say_lines_are_one_line_and_yes_or_ignore_stay_two(self):
        self.session(1, 8 * DAY)
        self.session(2, 4 * DAY)
        shown = rows(self.text(self.start()))
        self.assertEqual(shown[-1], self.FULL)
        self.assertNotIn('Or say "where was I?"', shown[:-1])
        self.assertEqual(shown[:3], ['Say "yes" to keep these.', "Or type an order, like 2 1.",
                                     'Or "ignore".'])
        self.assertEqual(focus.FULL_BOARD, [self.FULL])

    def test_a_real_length_name_keeps_three_keywords(self):
        self.assertEqual(label_of("trail-map", "Fix the offline map tiles for me",
                                  focus.INNER - 3 - 10),
                         "trail-map - Fix offline map")
        self.assertEqual(
            focus.item_row(1, focus.Entry("k", "Fix offline map tiles", "n", None, (), False,
                                          "trail-map"), {}),
            "1. trail-map - Fix offline map tiles")
        self.assertEqual(
            focus.item_row(1, focus.Entry("k", "Fix offline map tiles", "n", time.time() - 8 * 86400,
                                          (), False, "trail-map"), {}),
            "1. trail-map - Fix offline map  (8 days)")


class Home(Base):
    def setUp(self):
        super().setUp()
        self.env["HOME"] = "/work/alex"
        import os
        os.environ["HOME"] = "/work/alex"

    def test_a_session_started_in_the_home_folder_is_called_home(self):
        self.session(1, 8 * 60, folder_name="alex", title=SENTENCE)
        self.session(2, 4 * 60, folder_name="alex-app", title="Ok, sorting")
        text = self.text(self.start())
        self.assertIn("1. Home - search page progress  (8 hours)", text)
        self.assertIn("2. alex-app", text)
        self.assertNotIn("alex -", text)

    def test_the_choices_say_home_too(self):
        self.session(1, 8 * 60, folder_name="alex", title=SENTENCE)
        got = json.loads(self.fog("board", "--json").stdout)["choices"]
        self.assertRegex(got[0], r"^Home - search page progress review: ")

    def test_a_permission_line_in_the_home_folder_is_called_home(self):
        self.session(1, 8 * 60, folder_name="alex", title=SENTENCE)
        since = (datetime.now() - timedelta(days=10)).strftime("%Y-%m-%d %H:%M")
        self.dir.mkdir(parents=True, exist_ok=True)
        (self.dir / "board.md").write_text(
            "# Board\n\n## Waiting on you\n\n- [ ] **" + SENTENCE + "**: needs your OK."
            " · tool: Bash · session: sess-1 · since " + since + " · id: abcd\n",
            encoding="utf-8")
        shown = [r for r in rows(self.text(self.start())) if re.match(r"\d\. ", r)]
        self.assertTrue(shown and all(r[3:].startswith("Home") for r in shown), shown)


class IdeasLine(Base):
    ROWS = ["1. p1  (8 days)", "2. p2  (4 days)"]
    TAIL = ["", 'Or say "where was I?" for the full board.']

    def setUp(self):
        super().setUp()
        self.session(1, 8 * DAY)
        self.session(2, 4 * DAY)

    def idea(self, text):
        return json.loads(self.fog("idea", text, "--json").stdout)["saved"]

    def shown(self):
        return rows(self.text(self.start()))

    def test_no_ideas_means_no_line_and_no_extra_blank_row(self):
        self.assertEqual(self.shown()[4:], self.ROWS + self.TAIL)

    def test_one_idea_is_singular_and_sits_under_the_rows(self):
        self.idea("secret words about llamas")
        self.assertEqual(self.shown()[4:], self.ROWS + ["", "Ideas: 1 idea open"]
                         + self.TAIL[1:])

    def test_many_ideas_are_counted_without_their_text(self):
        for n in range(4):
            self.idea(f"secret words about llamas {n}")
        out = self.start()
        shown = rows(self.text(out))
        self.assertEqual(shown[4:], self.ROWS + ["", "Ideas: 4 open"] + self.TAIL[1:])
        self.assertEqual(shown[:3], ['Say "yes" to keep these.', "Or type an order, like 2 1.",
                                     'Or "ignore".'])
        self.assertNotIn("llamas", json.dumps(out))

    def test_next_steps_are_not_counted_as_ideas(self):
        self.idea("one")
        self.idea("Next step: open the intake form")
        self.idea("Next step: call the printer")
        before = (self.dir / "ideas.md").read_text(encoding="utf-8")
        self.assertIn("Ideas: 1 idea open", self.shown())
        self.assertIn("Ideas: 1 idea open", self.fog("top3").stdout)
        self.assertEqual((self.dir / "ideas.md").read_text(encoding="utf-8"), before)

    def test_only_next_steps_means_no_ideas_line(self):
        self.idea("Next step: open the intake form")
        self.assertFalse([r for r in self.shown() if r.startswith("Ideas:")])

    def test_closed_ideas_are_not_counted(self):
        first, second = self.idea("one"), self.idea("two")
        self.idea("three")
        self.fog("close", first["id"], "--done")
        self.fog("close", second["id"], "--dropped")
        self.assertIn("Ideas: 1 idea open", self.shown())

    def test_only_closed_ideas_means_no_line(self):
        self.fog("close", self.idea("one")["id"], "--done")
        self.assertEqual(self.shown()[4:], self.ROWS + self.TAIL)

    def test_an_unreadable_ideas_file_means_no_line_and_no_error(self):
        self.dir.mkdir(parents=True, exist_ok=True)
        (self.dir / "ideas.md").mkdir()
        self.assertEqual(self.shown()[4:], self.ROWS + self.TAIL)

    def test_garbage_in_the_ideas_file_means_no_line(self):
        self.dir.mkdir(parents=True, exist_ok=True)
        (self.dir / "ideas.md").write_bytes(b"\xff\xfe\x00 not markdown")
        self.assertEqual(self.shown()[4:], self.ROWS + self.TAIL)

    def test_every_row_fits_and_the_saved_and_later_boxes_have_the_line(self):
        self.idea("one")
        self.idea("two")
        lines = self.text(self.start()).splitlines()[1:]
        self.assertLessEqual(max(map(fog.text_width, lines)), focus.INNER)
        saved = rows(self.text(self.say("2,1")))
        self.assertEqual(saved[-3:], ["", "Ideas: 2 open"] + self.TAIL[1:])
        again = rows(self.text(self.hook("SessionStart", session_id="two",
                                         source="startup")))
        self.assertEqual(again[-3:], ["", "Ideas: 2 open"] + self.TAIL[1:])

    def test_the_command_shows_it_and_the_pull_back_box_does_not(self):
        self.idea("one")
        self.assertIn("Ideas: 1 idea open", self.fog("top3").stdout)
        self.start()
        self.say("yes")
        out = self.hook("UserPromptSubmit", session_id="elsewhere", prompt="hi")
        self.assertNotIn("Ideas", self.text(out))


class Documented(Base):
    def test_readme_shows_the_same_words(self):
        from focus_base import SKILL
        readme = (SKILL / "README.md").read_text(encoding="utf-8")
        skill = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        for line in ('Say "yes" to keep these.', "Or type an order, like 2 1 3.", 'Or "ignore".',
                     'Or say "where was I?" for the full board.', "Your #1 is:"):
            self.assertIn(line, readme)
        rule = next(l for l in skill.splitlines() if l.startswith("15. "))
        self.assertIn("folder name", rule)
        self.assertIn("Ideas:", rule)
        self.assertIn("Untitled", rule)
        self.assertIn("one row for each item", rule)
        self.assertIn("(board N)", rule)


if __name__ == "__main__":
    import unittest
    unittest.main()


class NextStepInPullBack(Base):
    def test_the_pull_back_box_shows_the_newest_next_step_of_that_project(self):
        self.session(1, 3 * DAY)
        self.session(2, 1 * DAY)
        self.fog("idea", "--project", "p2", "--", "Next step: not this one")
        self.fog("idea", "--project", "p1", "--", "Next step: old step")
        self.fog("idea", "--project", "p1", "--", "Next step: open the intake form and read it")
        self.start()
        self.say("yes")
        out = self.hook("UserPromptSubmit", session_id="elsewhere", prompt="hi")
        self.assertEqual(rows(self.text(out)), [
            "Your #1 is:", "1. p1  (3 days)", "Next step: open the intake form and read it",
            "", 'Say "go back" to open it.', "Or ignore this and carry on."])
        for line in self.text(out).splitlines()[1:]:
            self.assertLessEqual(fog.text_width(line), focus.INNER)

    def test_a_long_next_step_wraps_to_at_most_three_rows(self):
        self.session(1, 3 * DAY)
        self.fog("idea", "--project", "p1", "--", "Next step: " + "word " * 60)
        self.start()
        self.say("yes")
        out = self.hook("UserPromptSubmit", session_id="elsewhere", prompt="hi")
        shown = rows(self.text(out))
        self.assertEqual(len([r for r in shown if r.startswith(("Next step", "  word"))]), 3)
        for line in self.text(out).splitlines()[1:]:
            self.assertLessEqual(fog.text_width(line), focus.INNER)


class NextStepInTop3(Base):
    def test_each_row_shows_a_one_line_next_step_and_the_box_still_fits(self):
        self.session(1, 8 * 1440)
        self.session(2, 4 * 1440)
        self.session(3, 2 * 1440)
        self.fog("idea", "--project", "p2", "--", "Next step: call back")
        self.fog("idea", "--project", "p1", "--", "Next step: open the intake form and read all of it twice")
        out = self.start()
        shown = rows(self.text(out))
        at = shown.index("1. p1  (8 days)")  # p1 has the newest step
        self.assertTrue(shown[at + 1].startswith("   Next step: open the intake form"))
        self.assertTrue(shown[at + 1].endswith("…"))
        self.assertEqual(shown[at + 2], "2. p2  (4 days)")
        self.assertEqual(shown[at + 3], "   Next step: call back")
        self.assertEqual(shown[at + 4], "3. p3  (2 days)")
        for line in self.text(out).splitlines()[1:]:
            self.assertLessEqual(fog.text_width(line), focus.INNER)
