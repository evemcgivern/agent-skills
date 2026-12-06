"""The way back: the command that reopens an item's session. Never run by the tool."""

import json
import os
import re
import shlex
import sys
import unittest
from datetime import timedelta
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import fog  # noqa: E402
import idea_hook  # noqa: E402
from test_fog_cli import Base, stamp  # noqa: E402

TEXT = (SKILL / "SKILL.md").read_text(encoding="utf-8")


def encoded(folder):
    return re.sub(r"[^A-Za-z0-9]", "-", folder)


class LogBase(Base):
    def write(self, path, records):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")

    def claude(self, sid="sess-1", cwd="/work/atlas", later=None, name=None):
        base = {"sessionId": sid, "timestamp": stamp(timedelta(minutes=5))}
        records = [
            dict(base, type="user", cwd=cwd,
                 message={"role": "user", "content": "Draft it."}),
            dict(base, type="assistant", cwd=later or cwd, message={
                "role": "assistant", "stop_reason": "end_turn",
                "content": [{"type": "text", "text": "Should I ship it?"}]}),
        ]
        self.write(self.root / "claude" / "projects" / encoded(cwd)
                   / f"{name or sid}.jsonl", records)

    def codex(self, sid="cx-1", cwd="/work/harbor"):
        when = stamp(timedelta(minutes=5))
        records = [{"timestamp": when, "type": kind, "payload": payload}
                   for kind, payload in (
                       ("session_meta", {"id": sid, "cwd": cwd}),
                       ("event_msg", {"type": "task_started"}),
                       ("event_msg", {"type": "task_complete"}))]
        self.write(self.root / "codex" / "sessions" / "rollout-1.jsonl", records)

    def back(self, wanted):
        return self.ok("back", "--", wanted).splitlines()


@unittest.skipIf(os.name == "nt", "POSIX commands")
class Commands(LogBase):
    def test_claude_session(self):
        self.claude()
        self.assertEqual(self.back("sess-1"), [
            "atlas (Claude Code)", "To get back, run this yourself:",
            "cd /work/atlas && claude --resume sess-1"])

    def test_codex_session(self):
        self.codex()
        self.assertEqual(self.back("cx-1")[-1], "cd /work/harbor && codex resume cx-1")

    def test_folder_is_quoted_and_stays_one_word(self):
        folder = "/work/a  $(touch x); `y` & \"z\""
        self.claude(cwd=folder)
        command = self.back("sess-1")[-1]
        self.assertEqual(shlex.split(command),
                         ["cd", folder, "&&", "claude", "--resume", "sess-1"])

    def test_claude_uses_the_folder_the_log_is_filed_under(self):
        self.claude(cwd="/work/atlas", later="/work/atlas/docs")
        self.assertEqual(self.back("sess-1")[-1],
                         "cd /work/atlas && claude --resume sess-1")

    def test_folder_that_other_shells_read_differently_gets_no_cd_line(self):
        for mark in ("'", "\\", "\u2018", "\u2019", "\u201a", "\u201b"):
            folder = f"/work/a{mark}b"
            self.claude(cwd=folder)
            out = self.back("sess-1")
            self.assertIn("quote or backslash", out[1], repr(mark))
            self.assertEqual(out[2:], [f"Folder: {folder}",
                                       "Then: claude --resume sess-1"])
            self.assertNotIn("&&", "\n".join(out))

    def test_claude_start_folder_not_certain(self):
        # No recorded folder matches the name the log is filed under.
        for filed in ("-work-other", "-work-atlas-1x2y3z"):
            self.claude()
            logs = self.root / "claude" / "projects"
            (logs / "-work-atlas").rename(logs / filed)
            self.assertEqual(self.back("sess-1")[1:], [
                "No command shown: start folder not certain.", "Folder: not known."])
            self.assertIsNone(self.json("back", "sess-1")["command"])
            (logs / filed / "sess-1.jsonl").unlink()

    def test_claude_takes_the_first_matching_folder(self):
        # Both folders encode to the same name.
        self.claude(cwd="/work/a-b", later="/work/a/b")
        self.assertEqual(self.back("sess-1")[-1],
                         "cd /work/a-b && claude --resume sess-1")

    def test_board_line_with_a_session(self):
        self.claude()
        saved = self.json("wait-you", "Release", "pick a date",
                          "--session", "sess-1")["saved"]
        out = self.back(saved["id"])
        self.assertEqual(out[0], "Release: pick a date (Claude Code)")
        self.assertEqual(out[-1], "cd /work/atlas && claude --resume sess-1")

    def test_json(self):
        self.claude()
        self.assertEqual(self.json("back", "sess-1"), {
            "command": "cd /work/atlas && claude --resume sess-1",
            "folder": "/work/atlas", "reason": None})

    def test_board_never_shows_the_command(self):
        self.claude()
        for args in (("board",), ("board", "--all"), ("board", "--about=atlas"),
                     ("sessions",)):
            self.assertNotIn("--resume", self.ok(*args))
            self.assertNotIn("--resume", self.ok(*args, "--json"))


class NoSession(LogBase):
    def test_idea(self):
        saved = self.idea("dark mode", "map")
        self.assertEqual(self.back(saved["id"]), [
            "map: dark mode", "No session to reopen: an idea is not tied to one.",
            "Folder: not known."])

    def test_waiting_on_someone_else(self):
        saved = self.json("wait-other", "Review", "the draft", "--who", "Sam")["saved"]
        self.assertEqual(self.back(saved["id"]), [
            "Review: the draft",
            "No session to reopen: this line waits on someone else.",
            "Folder: not known."])

    def test_board_line_with_no_session(self):
        saved = self.json("wait-you", "Release", "pick a date")["saved"]
        self.assertEqual(self.back(saved["id"])[1],
                         "No session to reopen: this line records none.")

    def test_board_line_whose_log_is_gone(self):
        saved = self.json("wait-you", "Release", "pick", "--session", "gone-1")["saved"]
        out = self.back(saved["id"])
        self.assertIn("no log of its session", out[1])
        self.assertEqual(out[2], "Folder: not known.")

    def test_hand_typed_line_by_its_text(self):
        self.dir.mkdir()
        self.board.write_text("## Waiting on you\n- [ ] **Taxes**: sign\n",
                              encoding="utf-8")
        self.assertEqual(self.back("Taxes: sign")[0], "Taxes: sign")

    def test_unknown_item(self):
        done = self.run_fog("back", "--", "nope")
        self.assertEqual(done.returncode, 1)
        self.assertIn("No item with id 'nope'", done.stderr)

    def test_a_missing_item_is_not_reported_as_not_saved(self):
        self.assertNotIn("Not saved", self.run_fog("back").stderr)


class Untrusted(unittest.TestCase):
    def way(self, sid="sess-1", folder="/work/atlas", tool="claude", windows=False):
        return fog.way_back(tool, sid, folder, windows)

    def test_unsafe_ids(self):
        for sid in ("", "-x", "--help", "a b", "a;rm", "a$(x)", "a'b", "a`b`", "a\n",
                    "a\nrm", "a\u202eb", "é", "a" * 129, "../x", "a.b", None, 5):
            command, folder, reason = self.way(sid=sid)
            self.assertIsNone(command, repr(sid))
            self.assertIn("session id", reason)
            self.assertEqual(folder, "/work/atlas")

    def test_unsafe_folders(self):
        for bad in ("\n", "\r", "\t", "\x00", "\x1b", "\x7f", "\x9b", "\u200b",
                    "\u200d", "\u202e", "\u2028", "\u2029", "\u00a0", "\u3000",
                    "\ufeff", "\u3164", "\u034f", "\ufe0f", "\u2800", "\ud800",
                    "\U000e0041", "\ue000"):
            command, folder, reason = self.way(folder=f"/work/a{bad}b")
            self.assertEqual((command, folder), (None, None), repr(bad))
            self.assertIn("hidden or control", reason)

    def test_folder_that_is_not_a_full_path(self):
        for bad in ("work", "-P", "~/x", "."):
            self.assertIsNone(self.way(folder=bad)[0], bad)
        self.assertEqual(self.way(folder="")[:2], (None, None))

    def test_accented_folders_are_fine(self):
        for folder in ("/work/café", "/work/cafe\u0301", "/work/漢字"):
            self.assertIsNotNone(self.way(folder=folder)[0], folder)

    def test_windows_gets_no_posix_command(self):
        folder = "C:\\Users\\a b\\it's"
        command, shown, reason = self.way(folder=folder, windows=True)
        self.assertEqual((command, shown), ("claude --resume sess-1", folder))
        lines = fog.way_lines(command, shown, reason, True)
        self.assertIn("not supported", lines[0])
        self.assertEqual(lines[1:], [f"Folder: {folder}", "Then: claude --resume sess-1"])
        self.assertNotIn("cd ", "\n".join(lines))
        self.assertNotIn("&&", "\n".join(lines))
        self.assertIsNone(self.way(sid="a&b", folder=folder, windows=True)[0])

    def test_unsafe_values_are_not_printed(self):
        command, folder, reason = self.way(sid="a;evil", folder="/w/\nevil")
        self.assertNotIn("evil", "\n".join(fog.way_lines(command, folder, reason, False)))


class Words(unittest.TestCase):
    def test_description_and_rules(self):
        self.assertIn('\\"how do I get back to it?\\"', TEXT.split("---")[1])
        rule = next(l for l in TEXT.splitlines() if l.startswith("14. "))
        for words in ("`back -- ID`", "Only when", "Never run", "code block",
                      "letters, digits, hyphens and underscores",
                      "check is for ids only", '"Run the script"'):
            self.assertIn(words, rule)
        fog.parser().parse_args(["back", "--", "ab12"])

    def test_phrase_gets_the_soft_note(self):
        for prompt in ("how do I get back to it?", "How do I get back to it"):
            self.assertEqual(idea_hook.route(prompt), idea_hook.MAYBE)
        for prompt in ("how do I get back to it in git?",
                       "how do I get back to the main branch", "get back to it"):
            self.assertIsNone(idea_hook.route(prompt))


if __name__ == "__main__":
    unittest.main()
