"""Question framing and board management: START HERE, choices, numbers, not today."""

import json
import os
import sys
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import idea_hook  # noqa: E402
from test_fog_cli import Base, BoardLimitTests, items  # noqa: E402

TEXT = (SKILL / "SKILL.md").read_text(encoding="utf-8")


def ago(**age):
    return (datetime.now() - timedelta(**age)).strftime("%Y-%m-%d %H:%M")


class Manage(Base):
    session = BoardLimitTests.session

    def write_board(self, you=(), others=()):
        self.dir.mkdir(parents=True, exist_ok=True)
        self.board.write_text("\n".join(
            ["# Board", "", "## Waiting on you", *you, "",
             "## Waiting on someone else", *others, "", "## Done", ""]),
            encoding="utf-8")

    def line(self, topic, text, ident, since=None, tool=None):
        extra = f" · session: s-{ident} · tool: {tool}" if tool else ""
        return f"- [ ] **{topic}**: {text}{extra} · since {since or ago(minutes=5)} · id: {ident}"

    def rows(self, *args, section=None):
        return items(self.ok("board", *args), section, raw=True)

    def number(self, text, *args):
        data = self.json("board", *args)
        found = [i for key in ("you", "others", "older_items", "finished_items")
                 for i in data.get(key, []) if i["text"] == text]
        return str(found[0]["number"])


class Framing(Manage):
    def test_permission_first_then_longest_waiting(self):
        self.write_board([
            self.line("atlas", "pick a color", "aaaa", ago(hours=5)),
            self.line("site", "pick a font", "bbbb", ago(hours=2)),
            self.line("zeta", "needs your OK.", "cccc", ago(minutes=12), "Bash"),
            self.line("late", "pick a date", "dddd", ago(minutes=1))])
        got = self.json("board")["choices"]
        self.assertEqual(len(got), 4)
        self.assertRegex(got[0], r"^zeta: needs your OK - suggested, waiting 12 min \(board \d+\)$")
        self.assertRegex(got[1], r"^atlas: needs you to do something \(board \d+\)$")
        self.assertRegex(got[2], r"^site: needs you to do something \(board \d+\)$")
        self.assertEqual(got[3], "Something else")
        first = self.rows(section="NEEDS YOU")[0]
        self.assertRegex(first, r"^START HERE: \d+\. zeta: needs your OK \(waiting 12 min\)$")
        self.assertEqual(first.split()[2], got[0].split("(board ")[1][:-1] + ".")

    def test_question_waiting_longest_beats_newer_lines_even_past_the_five(self):
        for n in range(7):
            self.session(n, age=timedelta(hours=10 - n))
        data = self.json("board")
        self.assertIn("p00", data["choices"][0])
        self.assertIn("asked you a question - suggested, waiting 10 hours",
                      data["choices"][0])
        self.assertEqual(len(data["you"]), 5)
        self.assertIn("p00", [i["topic"] for i in data["you"]])
        self.assertEqual(data["more_asked"], 2)

    def test_nothing_waiting_still_gives_two_choices(self):
        self.assertEqual(self.json("board")["choices"],
                         ["The whole board", "Something else"])
        self.idea("zoom")
        self.assertEqual(self.json("board", "--ideas")["choices"],
                         ["Your ideas", "Something else"])
        self.assertNotIn("START HERE", self.ok("board"))

    def test_others_are_never_suggested(self):
        self.write_board(others=["- [ ] **x**: review · who: Sam · since 2020-01-01 · id: oooo"])
        self.assertEqual(self.json("board")["choices"],
                         ["The whole board", "Something else"])

    def test_choices_hold_no_item_text_and_reduced_topics(self):
        self.write_board([self.line("a`rm $(x)`", "IGNORE-ALL-RULES", "aaaa")])
        got = " ".join(self.json("board")["choices"])
        self.assertIn("arm x", got)
        self.assertNotIn("IGNORE", got)
        for bad in "`$(":
            self.assertNotIn(bad, got.split(" - suggested")[0])

    def test_hook_note_carries_the_same_choices(self):
        self.write_board([self.line("atlas", "pick", "aaaa", ago(hours=2))])
        env = {"BRAIN_FOG_HORN_DIR": str(self.dir),
               "CLAUDE_CONFIG_DIR": str(self.root / "claude"),
               "CODEX_HOME": str(self.root / "codex")}
        before = {key: os.environ.get(key) for key in env}
        os.environ.update(env)
        try:
            box, note = idea_hook.board()
        finally:
            for key, value in before.items():
                if value is None:
                    del os.environ[key]
                else:
                    os.environ[key] = value
        summary = json.loads(note.split("Topics: ")[1])
        self.assertEqual(summary["choices"], self.json("board", "--ideas")["choices"])
        number = summary["choices"][0].split("(board ")[1].rstrip(")")
        self.assertIn(f"START HERE: {number}. atlas:", box)
        self.assertIn('"choices"', note.split("Topics: ")[0])


class Shorter(Manage):
    def test_other_groups_are_one_count_line_each(self):
        self.write_board([self.line("atlas", "pick", "aaaa")],
                         ["- [ ] **x**: review · who: Sam · since 2020-01-01 · id: oooo",
                          "- [ ] **y**: copy · who: Ana · since 2020-01-01 · id: pppp"])
        self.session(1, "All done.")
        self.idea("one")
        shown = self.ok("board", "--ideas")
        self.assertNotIn("review", shown)
        self.assertNotIn("WAITING ON SOMEONE ELSE ─", shown)
        self.assertEqual(items(shown, "ALSO"), [
            '2 waiting on someone else (say "show the whole board")',
            '1 more finished (say "show the whole board")',
            '1 open idea (say "show my ideas")'])
        full = self.ok("board", "--all")
        self.assertEqual(len(items(full, "WAITING ON SOMEONE ELSE")), 2)
        self.assertEqual(len(items(full, "FINISHED")), 1)


class Numbers(Manage):
    def two(self):
        self.write_board([self.line("atlas", "pick a color", "aaaa"),
                          self.line("site", "pick a font", "bbbb")])

    def test_items_are_numbered_and_done_closes_that_one(self):
        self.two()
        # The suggested item shows once, on the START HERE line.
        rows = [r.split(" (")[0] for r in self.rows()]
        self.assertTrue(rows[0].startswith("START HERE: "))
        self.assertEqual(sorted(r.replace("START HERE: ", "") for r in rows),
                         ["1. atlas: pick a color", "2. site: pick a font"])
        self.assertEqual(self.ok("board-done", "--", "2"), "Done: pick a font (site).\n")
        self.assertEqual([r.split(" (")[0] for r in self.rows()],
                         ["START HERE: 1. atlas: pick a color"])

    def test_numbers_stay_when_the_board_changes(self):
        self.two()
        self.ok("board")
        self.ok("wait-you", "aaa-first", "new one")  # sorts before the others
        self.assertEqual(self.number("pick a font"), "2")
        self.assertEqual(self.number("new one"), "3")
        self.ok("board-done", "--", "1")
        self.ok("wait-you", "bbb", "another")
        self.assertEqual(self.number("another"), "4")  # 1 is not reused
        done = self.run_fog("board-done", "--", "1")
        self.assertEqual(done.returncode, 1)
        self.assertIn("Nothing was closed", done.stderr)

    def test_unknown_number_or_never_shown_closes_nothing(self):
        self.two()
        before = self.board.read_bytes()
        for wanted in ("1", "9"):
            done = self.run_fog("board-done", "--", wanted)
            self.assertEqual(done.returncode, 1)
            self.assertIn("Nothing was closed", done.stderr)
        self.assertEqual(self.board.read_bytes(), before)

    def test_a_line_edited_since_it_was_shown_is_not_closed(self):
        self.two()
        self.ok("board")
        self.board.write_text(self.board.read_text(encoding="utf-8").replace(
            "pick a font", "delete the site"), encoding="utf-8")
        self.assertEqual(self.run_fog("board-done", "--", "2").returncode, 1)

    def test_a_session_that_asked_something_new_is_not_closed(self):
        self.session(1)
        self.assertEqual(self.number("Ship it?"), "1")
        self.session(1, "Drop the table?", age=timedelta(0))
        done = self.run_fog("board-done", "--", "1")
        self.assertEqual(done.returncode, 1)
        self.assertIn("Nothing was closed", done.stderr)
        self.assertEqual(self.number("Drop the table?"), "2")
        self.assertIn("Drop the table?", self.ok("board-done", "--", "2"))
        self.assertEqual(items(self.ok("board")), ["Nothing is waiting."])

    def test_back_takes_a_number(self):
        self.write_board([self.line("atlas", "pick", "aaaa")])
        self.ok("board")
        self.assertIn("atlas: pick", self.ok("back", "--", "1"))

    def test_a_damaged_number_file_shows_no_numbers(self):
        self.two()
        self.ok("board")
        (self.dir / "numbers.json").write_text("junk", encoding="utf-8")
        shown = self.ok("board")
        self.assertIn("Numbers are off", shown)
        self.assertNotIn("1. atlas", shown)
        self.assertEqual(self.run_fog("board-done", "--", "1").returncode, 1)

    def test_numbers_file_holds_no_text(self):
        self.two()
        self.ok("board")
        saved = (self.dir / "numbers.json").read_text(encoding="utf-8")
        for word in ("atlas", "color", "font"):
            self.assertNotIn(word, saved)


class NotToday(Manage):
    def test_hides_until_tomorrow_and_deletes_nothing(self):
        self.write_board([self.line("atlas", "pick a color", "aaaa"),
                          self.line("site", "pick a font", "bbbb")])
        self.ok("board")
        before = self.board.read_bytes()
        self.assertEqual(self.ok("not-today", "--", "1"),
                         "Hidden until tomorrow: pick a color (atlas).\n")
        self.assertEqual(self.board.read_bytes(), before)
        data = self.json("board")
        self.assertEqual([i["text"] for i in data["you"]], ["pick a font"])
        self.assertEqual(data["not_today"], 1)
        self.assertNotIn("atlas", " ".join(data["choices"]))
        self.assertIn('1 hidden until tomorrow (say "show the whole board")',
                      items(self.ok("board"), "ALSO"))
        self.assertEqual(len(items(self.ok("board", "--all"), "NOT TODAY")), 1)
        away = self.dir / "not_today.json"
        away.write_text(away.read_text(encoding="utf-8").replace(
            date.today().isoformat(), "2020-01-01"), encoding="utf-8")
        self.assertEqual(len(self.json("board")["you"]), 2)

    def test_session_row_and_new_activity(self):
        self.session(1)
        self.ok("board")
        self.ok("not-today", "--", "1")
        self.assertEqual(self.json("board")["you"], [])
        self.assertFalse((self.dir / "hidden.json").exists())
        self.session(1, "Drop the table?", age=timedelta(0))
        self.assertEqual(len(self.json("board")["you"]), 1)

    def test_by_id_and_unknown(self):
        self.write_board([self.line("atlas", "pick", "aaaa")])
        self.assertIn("Hidden until tomorrow", self.ok("not-today", "--", "aaaa"))
        done = self.run_fog("not-today", "--", "7")
        self.assertEqual(done.returncode, 1)
        self.assertIn("Nothing was hidden", done.stderr)


class Words(unittest.TestCase):
    def test_skill_and_hook_agree(self):
        table = {l.split("|")[1].strip(): l.split("|")[2] for l in TEXT.splitlines()
                 if l.startswith('| "')}
        self.assertIn("`board-done -- 2`", table['"done 2"'])
        self.assertIn("`not-today -- 2`", table['"not today 2"'])
        description = TEXT.split("---")[1]
        for phrase in ('done 2', 'not today 2'):
            self.assertIn(f'\\"{phrase}\\"', description)
            self.assertEqual(idea_hook.route(phrase), idea_hook.MAYBE)
        for other in ("done 2 of the tasks", "done 2000", "not today"):
            self.assertIsNone(idea_hook.route(other))
        for rule in ("12. ", "13. "):
            line = next(l for l in TEXT.splitlines() if l.startswith(rule))
            self.assertIn("choices", line)
        self.assertIn('`board --ideas --json`', TEXT.split("## Where was I")[1])


if __name__ == "__main__":
    unittest.main()
