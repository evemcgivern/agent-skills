"""Suggested top 3: projects with an open next step go first."""

import json
import re
import time
from datetime import date, timedelta

from focus_base import Base

import fog  # noqa: E402  (focus_base sets the import path)
import focus  # noqa: E402
import settings  # noqa: E402

DAY = 1440
DONE_LINE = '"done {}" uses the board number.'
BUMPED = "Still here, bumped by your next steps:"
GO_BACK = 'Say "go back" to open it.'


def rows(text):
    return [line[2:-2].rstrip() for line in text.splitlines() if line.startswith("║ ")]


def item_rows(text):
    return [r for r in rows(text) if r[:3] in ("1. ", "2. ", "3. ")]


def name_of(row):
    return re.sub(r"^\d\. (\(board \d+\) )?", "", row).split("  (")[0]


class Steps(Base):
    def step(self, project, words="call back"):
        done = self.fog("idea", "--project", project, "--json", "--", "Next step: " + words)
        return json.loads(done.stdout)["saved"]

    def widths_ok(self, text):
        found = {fog.text_width(l) for l in text.splitlines() if l[:1] in "╔║╚"}
        self.assertEqual(found, {focus.INNER + 4}, text)

    def board_of(self, row):
        return row.split("(board ")[1].split(")")[0]


class Order(Steps):
    def setUp(self):
        super().setUp()
        for n, days in ((1, 8), (2, 6), (3, 4), (4, 2)):
            self.session(n, days * DAY)

    def test_next_step_projects_go_first_newest_step_first(self):
        self.step("p3")
        self.step("p4")
        shown = item_rows(self.text(self.start()))
        self.assertEqual([name_of(r) for r in shown],
                         ["p4", "p3", "p1"])

    def test_the_command_and_change_use_the_same_order(self):
        self.step("p4")
        for args in (("top3",), ("top3", "--change")):
            self.assertIn("p4  (2 days)", item_rows(self.fog(*args).stdout)[0], args)
        self.fog("top3", "--yes")
        self.write_state(**dict(self.state(), seen={}))
        self.assertIn("p4  (2 days)", item_rows(self.fog("top3", "--change").stdout)[0])

    def test_one_row_per_step_project_with_its_longest_waiting_item(self):
        self.session(5, 3 * DAY, folder_name="p4")
        self.step("p4")
        shown = item_rows(self.text(self.start()))
        self.assertEqual(len([r for r in shown if "p4" in r]), 1, shown)
        self.assertIn("(3 days)", shown[0])

    def test_a_closed_step_does_not_move_its_project(self):
        self.fog("close", self.step("p4")["id"], "--done")
        shown = item_rows(self.text(self.start()))
        self.assertEqual(shown, ["1. p1  (8 days)", "2. p2  (6 days)", "3. p3  (4 days)"])

    def test_saved_lists_keep_their_saved_order(self):
        self.start()
        self.say("2,1,3")
        self.step("p3")
        shown = item_rows(self.fog("top3").stdout)
        self.assertEqual([name_of(r) for r in shown],
                         ["p2", "p1", "p3"])
        self.assertNotIn(BUMPED, self.fog("top3").stdout)
        self.assertNotIn("uses the board number", self.fog("top3").stdout)


class StepOnly(Steps):
    def setUp(self):
        super().setUp()
        self.session(1, 8 * DAY)
        self.step("trail-map", "draw the zebra legend")

    def test_the_row_has_an_age_and_no_board_number(self):
        text = self.text(self.start())
        shown = rows(text)
        at = shown.index("1. trail-map  (today)")
        self.assertEqual(shown[at + 1], "   Next step: draw the zebra legend")
        other = shown[at + 2]
        self.assertRegex(other, r"^2\. \(board \d+\) p1  \(8 days\)$")
        self.assertEqual(shown[at + 3], DONE_LINE.format(self.board_of(other)))
        self.assertNotIn(BUMPED, text)
        numbers = json.loads((self.dir / "numbers.json").read_text(encoding="utf-8"))
        self.assertEqual(len(numbers), 1)
        self.widths_ok(text)

    def test_every_other_row_shows_its_board_number_even_when_equal(self):
        shown = item_rows(self.text(self.start()))
        self.assertEqual(shown, ["1. trail-map  (today)",
                                 "2. (board 1) p1  (8 days)"])
        self.assertNotIn("(board", shown[0])
        self.session(2, 4 * DAY)
        shown = item_rows(self.fog("top3", "--change").stdout)
        self.assertTrue(all("(board " in r for r in shown[1:]), shown)

    def saved_on(self, value):
        path = self.dir / "ideas.md"
        text = path.read_text(encoding="utf-8")
        self.assertIn(date.today().isoformat(), text)
        path.write_text(text.replace(date.today().isoformat(), value), encoding="utf-8")

    def test_a_step_ages_by_the_day_and_never_expires(self):
        for days, age in ((1, "1 day"), (3, "3 days"), (400, "400 days")):
            self.saved_on((date.today() - timedelta(days=days)).isoformat())
            self.assertIn(f"1. trail-map  ({age})", self.fog("top3", "--change").stdout)
            self.saved_on_back((date.today() - timedelta(days=days)).isoformat())

    def saved_on_back(self, value):
        path = self.dir / "ideas.md"
        path.write_text(path.read_text(encoding="utf-8").replace(
            value, date.today().isoformat()), encoding="utf-8")

    def test_a_step_with_no_readable_date_has_no_age(self):
        self.saved_on("2026-13-45")
        self.assertEqual(item_rows(self.fog("top3").stdout)[0], "1. trail-map")

    def test_the_key_survives_yes_and_holds_no_words(self):
        self.start()
        saved = self.text(self.say("yes"))
        self.assertIn("1. trail-map  (today)", saved)
        raw = (self.dir / "focus.json").read_text(encoding="utf-8")
        for word in ("trail", "zebra", "legend"):
            self.assertNotIn(word, raw)
        self.assertEqual(len(self.state()["top3"]["keys"]), 2)
        again = self.fog("top3").stdout
        self.assertIn("1. trail-map  (today)", again)
        self.assertNotIn("uses the board number", again)

    def test_the_command_yes_keeps_it_too(self):
        self.fog("top3")
        done = self.fog("top3", "--yes")
        self.assertIn("1. trail-map  (today)", done.stdout)

    def test_it_disappears_when_the_step_is_closed(self):
        self.start()
        self.say("yes")
        ident = json.loads(self.fog("ideas", "--json").stdout)["items"][0]["id"]
        self.fog("close", ident, "--done")
        again = self.fog("top3").stdout
        self.assertNotIn("trail-map", again)
        self.assertIn("p1", again)

    def test_steps_alone_make_a_box_with_no_done_line(self):
        (self.root / "claude" / "projects" / "-work" / "sess-1.jsonl").unlink()
        text = self.text(self.start())
        self.assertIn("1. trail-map  (today)", text)
        self.assertNotIn("uses the board number", text)

    def test_the_pull_back_box_has_no_go_back_line(self):
        self.start()
        self.say("yes")
        out = self.hook("UserPromptSubmit", session_id="elsewhere", prompt="hi")
        self.assertEqual(rows(self.text(out)), [
            "Your #1 is:", "1. trail-map  (today)",
            "Next step: draw the zebra legend", "", "Or ignore this and carry on."])
        self.assertNotIn("go back", json.dumps(out))


class Bumped(Steps):
    def setUp(self):
        super().setUp()
        self.session(1, 8 * DAY)
        self.session(2, 6 * DAY, folder_name="photo-sync", title="login")
        self.session(3, 4 * DAY)
        self.session(4, 2 * DAY)

    def test_the_section_lists_what_was_pushed_out(self):
        self.session(5, 1 * DAY)
        self.step("p4")
        self.step("p5")
        text = self.text(self.start())
        shown = rows(text)
        self.assertEqual([name_of(r) for r in item_rows(text)], ["p5", "p4", "p1"])
        at = shown.index(BUMPED)
        self.assertEqual(shown[at - 1], "")
        self.assertRegex(shown[at + 1], r"^- \(board \d+\) photo-sync - login  \(6 days\)$")
        self.assertRegex(shown[at + 2], r"^- \(board \d+\) p3  \(4 days\)$")
        first = self.board_of(item_rows(text)[0])
        self.assertEqual(shown[at + 3], DONE_LINE.format(first))
        self.assertEqual(shown[-2:], ["", 'Or say "where was I?" for the full board.'])
        self.widths_ok(text)

    def test_at_most_three_and_only_from_the_longest_waiting_three(self):
        for n, name in ((5, "a"), (6, "b"), (7, "c")):
            self.session(n, DAY, folder_name=name)
            self.step(name)
        text = self.text(self.start())
        bumped = [r for r in rows(text) if r.startswith("- ")]
        self.assertEqual(len(bumped), 3)
        self.assertNotIn("p4", text)

    def test_no_section_on_saved_or_pull_back_boxes(self):
        self.step("p4")
        self.assertIn(BUMPED, self.text(self.start()))
        saved = self.text(self.say("yes"))
        again = self.fog("top3").stdout
        pull = self.text(self.hook("UserPromptSubmit", session_id="x", prompt="hi"))
        for text in (saved, again, pull):
            self.assertNotIn(BUMPED, text)
            self.assertNotIn("uses the board number", text)
        self.assertIn(GO_BACK, pull)

    def test_long_names_and_big_numbers_fit(self):
        (self.dir).mkdir(parents=True, exist_ok=True)
        now = int(time.time())
        (self.dir / "numbers.json").write_text(json.dumps(
            {str(n): [f"line:old{n}", now] for n in range(1, 996)}), encoding="utf-8")
        long = "Quarterly Planning Workspace For The Whole Team"
        for n, name in ((1, long), (2, "日本語のとても長いプロジェクトの名前です")):
            self.session(n, (9 - n) * 100 * DAY // 100, folder_name=name, title="login page")
        self.step("p3", "word " * 30)
        self.step("p4")
        self.step("an-extremely-long-project-name-that-cannot-fit-anywhere")
        text = self.text(self.start())
        self.assertIn(BUMPED, text)
        self.assertRegex(text, r"\(board 99\d\)")
        self.widths_ok(text)


class DoneLine(Steps):
    def test_a_suggestion_with_no_visible_number_has_no_line(self):
        self.session(1, 8 * DAY)
        self.assertNotIn("uses the board number", self.text(self.start()))


class CheckInWaits(Steps):
    def on(self):
        settings.save(checkin_minutes=45, top3=True)
        self.session(1)
        self.fog("top3")
        self.fog("top3", "--yes")
        self.due()

    def due(self, **more):
        state = self.state()
        state["checkin"] = {"last": time.time() - 50 * 60, "sid": "", "at": 0}
        state.update(more)
        self.write_state(**state)

    def held(self):
        self.assertLess(time.time() - self.state()["checkin"]["last"], 30)

    def test_change_after_the_saved_box(self):
        self.on()
        self.due(suggest={"a": {"at": time.time(), "keys": ["x"], "mode": "saved"}},
                 seen={"a": time.time()})
        text = self.text(self.say("change", session_id="a"))
        self.assertIn("TOP 3", text)
        self.assertNotIn("CHECK-IN", text)
        self.held()

    def test_the_asking_phrases(self):
        self.on()
        for phrase in ("show my top 3", "change my top 3", "/bfh show my top 3"):
            self.due()
            self.assertIsNone(self.say(phrase, session_id="a"), phrase)
            self.held()

    def test_a_phrase_before_the_check_in_is_due_restarts_the_wait(self):
        self.on()
        state = self.state()
        state["checkin"]["last"] = time.time() - 40 * 60
        state["seen"] = {"a": time.time()}
        self.write_state(**state)
        self.say("change my top 3", session_id="a")
        self.held()

    def test_the_command(self):
        self.on()
        for args in (("top3",), ("top3", "--change")):
            self.due()
            self.assertIn("TOP 3", self.fog(*args).stdout)
            self.held()
