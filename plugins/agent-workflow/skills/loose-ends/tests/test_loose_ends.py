"""Black-box tests for loose_ends.py, with made-up session logs."""

import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from datetime import datetime, timezone
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "loose_ends.py"
DAY = 86_400
FENCE = "```"


def iso(days_ago):
    return datetime.fromtimestamp(time.time() - days_ago * DAY, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")


class LooseEnds(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.repo = self.root / "shop"
        (self.repo / ".git").mkdir(parents=True)
        self.env = dict(os.environ, HOME=str(self.root), CLAUDE_CONFIG_DIR=str(self.root / "claude"),
                        CODEX_HOME=str(self.root / "codex"), LOOSE_ENDS_DIR=str(self.root / "state"))

    def run_cli(self, *args, code=0):
        r = subprocess.run([sys.executable, "-I", str(SCRIPT), *args], capture_output=True, text=True,
                           env=self.env, cwd=self.repo)
        self.assertEqual(r.returncode, code, r.stdout + r.stderr)
        return r.stdout + r.stderr

    def scan(self, *args):
        return json.loads(self.run_cli("scan", "--json", *args))

    def texts(self, *args):
        return [i["text"] for i in self.scan(*args)["items"]]

    def claude(self, session, turns, days=1, cwd=None, extra=None):
        folder = self.root / "claude" / "projects" / "p"
        folder.mkdir(parents=True, exist_ok=True)
        lines = []
        for n, (who, text) in enumerate(turns):
            content = text if who == "user" else [{"type": "text", "text": text}]
            lines.append(json.dumps({"type": who, "timestamp": iso(days - n / 10_000), "sessionId": session,
                                     "cwd": str(cwd or self.repo), "gitBranch": "main",
                                     "message": {"role": who, "content": content}, **(extra or {})}))
        (folder / (session + ".jsonl")).write_text("\n".join(lines) + "\nnot json\n", encoding="utf-8")

    def codex(self, session, turns, days=1, meta=None, turn_id="t1"):
        folder = self.root / "codex" / "sessions" / "2026" / "01" / "01"
        folder.mkdir(parents=True, exist_ok=True)
        rows = [{"type": "session_meta", "timestamp": iso(days), "payload": {"id": session, "cwd": str(self.repo), **(meta or {})}},
                {"type": "event_msg", "timestamp": iso(days), "payload": {"type": "task_started", "turn_id": turn_id}}]
        for who, text in turns:
            kind = "input_text" if who == "user" else "output_text"
            rows.append({"type": "response_item", "timestamp": iso(days),
                         "payload": {"type": "message", "role": who, "content": [{"type": kind, "text": text}]}})
        (folder / ("rollout-" + session + ".jsonl")).write_text("\n".join(map(json.dumps, rows)), encoding="utf-8")

    def test_finds_each_kind(self):
        self.claude("s1", [("user", "go"), ("assistant", "All good here.\n\n"
                    "Noticed: tmp/ isn't gitignored. Did not touch it.\n\n"
                    "- Not checked: negative amounts.\n- Still owed: the cost chart.\n"
                    "- I can sort the menu. Say go if you want it.\n"
                    "⏸ you: approve PR #12\n⏸ you: nothing right now")])
        got = {i["kind"]: i["text"] for i in self.scan()["items"]}
        self.assertEqual(set(got), {"noticed", "unchecked", "owed", "offered"})
        self.assertIn("gitignored", got["noticed"])
        self.assertEqual(len(self.texts("--wide")), 5)

    def test_passing_mentions_are_counted_but_only_listed_with_wide(self):
        self.claude("s1", [("assistant", "Paddle's figure is their own claim, not verified, and sources differ.\n\n"
                            "Quick recap: chart merged, export not tested.")])
        self.assertEqual(self.texts(), [])
        self.assertIn("2 weaker", self.run_cli("scan"))
        self.assertEqual(len(self.texts("--wide")), 2)

    def test_note_the_person_quoted_back_needs_wide(self):
        note = "Noticed the export test fails on a timing check. Did not touch it."
        self.claude("s1", [("assistant", note), ("user", f'"{note}" Fix it')])
        self.assertEqual(self.texts(), [])
        self.assertIn("1 they already picked up", self.run_cli("scan"))
        self.assertTrue(self.scan("--wide")["items"][0]["picked_up"])

    def test_heading_with_a_list_keeps_the_list(self):
        self.claude("s1", [("assistant", "**Not checked:**\n- phone width\n- screen reader\n\nDone.")])
        self.assertEqual(self.texts(), ["Not checked: phone width", "Not checked: screen reader"])

    def test_curly_apostrophe(self):
        self.claude("s1", [("assistant", "I haven\u2019t tested the export.")])
        self.assertEqual(len(self.texts()), 1)

    def test_only_the_last_reply_of_a_turn_counts(self):
        self.claude("s1", [("user", "go"), ("assistant", "I haven't checked the export yet."),
                           ("assistant", "Export checked and working.")])
        self.assertEqual(self.texts(), [])

    def test_tool_results_do_not_end_a_turn(self):
        self.claude("s1", [("user", "go"), ("assistant", "I haven't checked the export yet.")])
        log = self.root / "claude" / "projects" / "p" / "s1.jsonl"
        result = {"type": "user", "timestamp": iso(0.5), "sessionId": "s1", "cwd": str(self.repo),
                  "message": {"role": "user", "content": [{"type": "tool_result", "content": "ok"}]}}
        done = {"type": "assistant", "timestamp": iso(0.4), "sessionId": "s1", "cwd": str(self.repo),
                "message": {"role": "assistant", "content": [{"type": "text", "text": "Export works."}]}}
        log.write_text(log.read_text() + json.dumps(result) + "\n" + json.dumps(done) + "\n")
        self.assertEqual(self.texts(), [])

    def test_code_blocks_and_quotes_are_skipped(self):
        self.claude("s1", [("assistant", f"Format:\n{FENCE}\nNoticed: a broken widget.\n{FENCE}\n> Noticed: quoted text.")])
        self.assertEqual(self.texts(), [])

    def test_shows_the_reply_that_followed(self):
        self.claude("s1", [("assistant", "Say go if you want the menu sorted."), ("user", "no, leave it")])
        self.assertEqual(self.scan()["items"][0]["reply"], "no, leave it")

    def test_machine_messages_are_not_replies(self):
        self.claude("s1", [("assistant", "Say go if you want the menu sorted."),
                           ("user", "<task-notification>done</task-notification>"),
                           ("user", "Another Claude session sent a message: <x>hi</x>"), ("user", "leave it")])
        self.assertEqual(self.scan()["items"][0]["reply"], "leave it")

    def test_left_undecided_is_noticed(self):
        notes = ["The code says 500 but the README says 1000. I don't know which is right, so I left both.",
                 "The map text is unused, so I'm leaving it alone.", "Two menus look identical. I left them as they are."]
        for n, note in enumerate(notes):
            self.claude(f"s{n}", [("assistant", note)])
        self.assertEqual(sorted(self.texts()), sorted(notes))

    def test_left_in_other_senses_is_not_noticed(self):
        self.claude("s1", [("assistant", "The user left it open in a tab.\n\nThe left panel has both menus.")])
        self.assertEqual(self.texts("--wide"), [])

    def test_quoted_examples_are_skipped(self):
        self.claude("s1", [("assistant", '| "Noticed a test failing. Did not touch it." | "Fix it" |\n\n'
                            'It finds \u201cnot checked\u201d and "say go" notes.\n\nNot checked: the "Export" button.')])
        self.assertEqual(self.texts(), ['Not checked: the "Export" button.'])

    def test_say_so_as_advice_is_not_an_offer(self):
        self.claude("s1", [("assistant", "If the words can be read two ways, say so and ask.")])
        self.assertEqual(self.texts(), [])

    def test_subagent_lines_are_skipped(self):
        self.claude("s1", [("assistant", "Not checked: the export.")], extra={"isSidechain": True})
        self.assertEqual(self.texts(), [])

    def test_codex_logs(self):
        self.codex("c1", [("user", "go"), ("assistant", "Not tested: the export."), ("user", "test it")])
        item = self.scan()["items"][0]
        self.assertEqual((item["tool"], item["reply"], item["session"]), ("codex", "test it", "c1"))

    def test_codex_helper_and_script_runs_are_skipped(self):
        for n, meta in enumerate([{"thread_source": "subagent"}, {"source": {"subagent": "review"}},
                                  {"originator": "Claude Code"}, {"originator": "codex_exec", "source": "exec"}]):
            self.codex(f"h{n}", [("assistant", f"Not tested: helper part {n}.")], meta=meta)
        self.assertEqual(self.texts("--wide"), [])

    def test_codex_copies_of_claude_sessions_are_skipped(self):
        self.codex("c1", [("assistant", "Not tested: the export.")], turn_id="external-import-turn-1")
        self.assertEqual(self.texts(), [])

    def test_claude_script_runs_are_skipped(self):
        self.claude("s1", [("assistant", "Not tested: the export.")], extra={"entrypoint": "sdk-cli"})
        self.assertEqual(self.texts(), [])

    def test_project_filter_covers_worktrees_only_of_this_repo(self):
        tree, other = self.root / "shop-wt", self.root / "other"
        tree.mkdir()
        (tree / ".git").write_text(f"gitdir: {self.repo}/.git/worktrees/shop-wt\n")
        (other / ".git").mkdir(parents=True)
        self.claude("s1", [("assistant", "Not tested: in the worktree.")], cwd=tree)
        self.claude("s2", [("assistant", "Not tested: in another repo.")], cwd=other)
        self.assertEqual(self.texts(), ["Not tested: in the worktree."])
        self.assertEqual(len(self.texts("--all")), 2)

    def test_days_and_session_filters(self):
        self.claude("s1", [("assistant", "Not tested: old thing.")], days=40)
        self.claude("s2", [("assistant", "Not tested: new thing.")])
        self.claude("s3", [("assistant", "Not tested: third thing.")])
        self.assertEqual(len(self.texts()), 2)
        self.assertEqual(self.texts("--session", "s2"), ["Not tested: new thing."])

    def test_same_note_twice_is_one_item_with_newest_date(self):
        self.claude("s1", [("assistant", "Not tested: the export.")], days=5)
        self.claude("s2", [("assistant", "**Not tested:** the export")], days=1)
        items = self.scan()["items"]
        self.assertEqual((len(items), items[0]["session"], items[0]["seen"]), (1, "s2", 2))

    def test_limit_says_how_many_are_hidden(self):
        self.claude("s1", [("assistant", "\n".join(f"- Not tested: part {n}." for n in range(6)))])
        self.assertIn("4 more not shown", self.run_cli("scan", "--limit", "2"))

    def test_close_hides_and_reopen_restores(self):
        self.claude("s1", [("assistant", "Not tested: the export.")])
        ident = self.scan()["items"][0]["id"]
        self.run_cli("close", ident, "--as", "filed", "--note", "#12")
        self.assertEqual(self.texts(), [])
        self.assertIn("#12", self.run_cli("closed"))
        self.run_cli("reopen", ident)
        self.assertEqual(len(self.texts()), 1)

    def test_reworded_dropped_note_is_flagged_not_hidden(self):
        self.claude("s1", [("assistant", "Noticed: the tmp folder is not gitignored in this repo.")], days=3)
        self.run_cli("close", self.scan()["items"][0]["id"], "--as", "dropped")
        self.claude("s2", [("assistant", "Noticed that the tmp folder still is not gitignored in this repo.")])
        items = self.scan()["items"]
        self.assertEqual(len(items), 1)
        self.assertIn("tmp folder", items[0]["like_dropped"])

    def test_close_reaches_notes_older_than_the_scan(self):
        self.claude("s1", [("assistant", "Not checked: the export button.")], days=30)
        ident = self.scan("--days", "60")["items"][0]["id"]
        self.assertIn(ident, self.run_cli("close", ident, "--as", "checked"))

    def test_close_unknown_id_changes_nothing(self):
        self.assertIn("No loose end", self.run_cli("close", "ffffffff", "--as", "dropped", code=1))
        self.assertFalse((self.root / "state").exists())

    def test_scan_writes_nothing(self):
        self.claude("s1", [("assistant", "Not tested: the export.")])
        self.scan()
        self.assertFalse((self.root / "state").exists())

    def test_damaged_record_is_not_overwritten(self):
        self.claude("s1", [("assistant", "Not tested: the export.")])
        ident = self.scan()["items"][0]["id"]
        (self.root / "state").mkdir()
        record = self.root / "state" / "closed.json"
        record.write_text("{broken")
        self.run_cli("close", ident, "--as", "dropped", code=1)
        self.assertEqual(record.read_text(), "{broken")

    def test_control_characters_are_removed(self):
        self.claude("s1", [("assistant", "Not tested: \x1b[31mred\x07 text.")])
        self.assertNotRegex(self.texts()[0], r"[\x00-\x1f]")

    def test_no_logs(self):
        self.assertIn("No loose ends", self.run_cli("scan"))


if __name__ == "__main__":
    unittest.main()
