"""The hook that shows permission prompts on the board. It only observes."""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
HOOK = SKILL / "scripts" / "permission_hook.py"
FOG = SKILL / "scripts" / "fog.py"
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_fog_cli import items  # noqa: E402
PLUGIN = SKILL.parent.parent
TEXT = ("needs your OK. Only noted, nothing approved or blocked. "
        "Answer in that session.")
SECRET = "SECRET-COMMAND-9000"
CLEARING = ("PostToolUse", "PostToolUseFailure", "UserPromptSubmit", "Stop",
            "Interrupt", "SessionEnd")


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.dir = self.root / "data"
        self.board = self.dir / "board.md"
        self.project = self.root / "map-app"
        self.project.mkdir()
        self.env = dict(os.environ, BRAIN_FOG_HORN_DIR=str(self.dir))

    def payload(self, event, session="s1"):
        return {"hook_event_name": event, "session_id": session,
                "cwd": str(self.project), "tool_name": "Bash",
                "tool_input": {"command": f"echo {SECRET}",
                               "file_path": f"/{SECRET}"}}

    def raw(self, data, script=HOOK):
        done = subprocess.run([sys.executable, "-I", str(script)], input=data,
                              env=self.env, cwd=self.root, capture_output=True,
                              timeout=60)
        # Never a decision, never a failure.
        self.assertEqual((done.returncode, done.stdout, done.stderr), (0, b"", b""))

    def send(self, event, session="s1", **more):
        data = dict(self.payload(event, session), **more)
        self.raw(json.dumps(data).encode())

    def transcript(self, *records):
        path = self.root / "log.jsonl"
        path.write_text("".join(json.dumps(r) + "\n" for r in records))
        return str(path)

    def waiting(self):
        if not self.board.exists():
            return []
        text = self.board.read_text(encoding="utf-8")
        part = text.split("## Waiting on you")[1].split("\n## ")[0]
        return [line for line in part.splitlines() if line.startswith("- [")]

    def fog(self, *args):
        subprocess.run([sys.executable, "-I", str(FOG), *args], env=self.env,
                       cwd=self.root, capture_output=True, check=True, timeout=60)


class Request(Base):
    def test_adds_one_line_topic_first(self):
        self.send("PermissionRequest")
        [line] = self.waiting()
        self.assertTrue(line.startswith(f"- [ ] **map-app**: {TEXT} · "), line)
        self.assertIn("session: s1", line)

    def test_repeated_requests_keep_one_line(self):
        self.send("PermissionRequest")
        first = self.board.read_bytes()
        self.send("PermissionRequest")
        self.assertEqual(self.board.read_bytes(), first)

    def test_a_marked_worktree_folder_is_not_taken_as_a_title(self):
        main = self.root / "main-repo"
        private = main / ".git" / "worktrees" / "x"
        private.mkdir(parents=True)
        (private / "commondir").write_text("../..\n", encoding="utf-8")
        tree = self.root / "bob's-tree"
        tree.mkdir()
        (tree / ".git").write_text(f"gitdir: {private}\n", encoding="utf-8")
        path = self.transcript(
            {"type": "user", "sessionId": "s1", "cwd": str(tree),
             "timestamp": "2026-12-05T10:00:00Z",
             "message": {"role": "user", "content": "go"}})
        self.send("PermissionRequest", cwd=str(tree), transcript_path=path)
        self.assertTrue(self.waiting()[0].startswith("- [ ] **main-repo**: "))

    def test_command_text_is_never_written(self):
        self.send("PermissionRequest", agent_id="agent-7")
        files = [p for p in self.root.rglob("*") if p.is_file()]
        self.assertTrue(files)
        for path in files:
            self.assertNotIn(SECRET.encode(), path.read_bytes())

    def test_stores_only_tool_and_agent_from_the_request(self):
        self.send("PermissionRequest", agent_id="agent-7")
        [line] = self.waiting()
        self.assertRegex(line, r"session: s1 · tool: Bash · agent: agent-7 · "
                         r"check: [0-9a-f]{12} · id: \w{4}$")

    def test_topic_is_what_a_claude_session_works_on(self):
        path = self.transcript(
            {"type": "user", "sessionId": "s1", "cwd": str(self.project),
             "timestamp": "2026-12-05T10:00:00Z",
             "message": {"role": "user", "content": "go"}},
            {"type": "ai-title", "aiTitle": "Fix **map** zoom", "sessionId": "s1"})
        self.send("PermissionRequest", transcript_path=path)
        self.assertIn("**Fix map zoom**: " + TEXT, self.waiting()[0])

    def test_codex_message_text_is_never_saved(self):
        path = self.transcript(
            {"type": "session_meta", "timestamp": "2026-12-05T10:00:00Z",
             "payload": {"id": "s1", "cwd": str(self.project)}},
            {"type": "response_item", "timestamp": "2026-12-05T10:00:01Z",
             "payload": {"type": "message", "role": "user", "content": [
                 {"type": "input_text", "text": f"my key is {SECRET}"}]}},
            {"type": "event_msg", "timestamp": "2999-01-01T00:00:00Z",
             "payload": {"type": "task_started"}})
        self.send("PermissionRequest", transcript_path=path)
        self.assertIn("**map-app**: ", self.waiting()[0])
        self.assertNotIn(SECRET, self.board.read_text(encoding="utf-8"))

    def test_worktree_uses_the_main_project_name(self):
        private = self.root / "atlas" / ".git" / "worktrees" / "side"
        private.mkdir(parents=True)
        (private / "commondir").write_text("../..\n")
        (self.project / ".git").write_text(f"gitdir: {private}\n")
        untitled = self.transcript(
            {"type": "user", "sessionId": "s1", "cwd": str(self.project),
             "timestamp": "2026-12-05T10:00:00Z",
             "message": {"role": "user", "content": f"use {SECRET}"}})
        for path in (untitled, None):
            with self.subTest(path=path):
                self.send("PermissionRequest", transcript_path=path)
                self.assertIn("**atlas**: ", self.waiting()[0])
                self.send("Stop")

    def test_unreadable_log_falls_back_to_the_project(self):
        for path in (str(self.root / "missing.jsonl"), self.transcript([1]), 7):
            with self.subTest(path=path):
                self.send("PermissionRequest", transcript_path=path)
                self.assertIn("**map-app**: ", self.waiting()[0])
                self.send("Stop")

    def test_later_agent_request_does_not_take_over_the_line(self):
        self.send("PermissionRequest")
        self.fog("wait-you", "--session", "s1", "--", "map", "review the plan")
        self.assertEqual(len(self.waiting()), 2)
        self.send("Stop")
        [line] = self.waiting()
        self.assertIn("review the plan", line)

    def test_agent_request_of_the_same_session_is_kept(self):
        self.fog("wait-you", "--session", "s1", "--", "map", "review the plan")
        self.send("PermissionRequest")
        self.assertEqual(len(self.waiting()), 2)
        self.send("Stop")
        [line] = self.waiting()
        self.assertIn("review the plan", line)


class Clearing(Base):
    def test_each_event_clears_only_its_session(self):
        for event in CLEARING:
            with self.subTest(event=event):
                self.send("PermissionRequest", "s1")
                self.send("PermissionRequest", "s2")
                self.send(event, "s1")
                [line] = self.waiting()
                self.assertIn("session: s2", line)
                self.send(event, "s2")
                self.assertEqual(self.waiting(), [])

    def test_other_tool_or_subagent_does_not_clear(self):
        for event in ("PostToolUse", "PostToolUseFailure"):
            with self.subTest(event=event):
                self.send("PermissionRequest", agent_id="a1")
                self.send(event, tool_name="Read", agent_id="a1")
                self.send(event, agent_id="a2")
                self.send(event)  # the main agent
                self.assertEqual(len(self.waiting()), 1)
                self.send(event, agent_id="a1")
                self.assertEqual(self.waiting(), [])
                self.send("PermissionRequest")
                self.send(event, agent_id="a1")
                self.assertEqual(len(self.waiting()), 1)
                self.send(event)
                self.assertEqual(self.waiting(), [])

    def test_session_events_clear_every_line_of_the_session(self):
        for event in ("UserPromptSubmit", "Stop", "SessionEnd", "Interrupt"):
            with self.subTest(event=event):
                self.send("PermissionRequest")
                self.send("PermissionRequest", tool_name="Edit", agent_id="a1")
                self.assertEqual(len(self.waiting()), 2)
                self.send(event)
                self.assertEqual(self.waiting(), [])

    def test_cleared_line_is_deleted_and_nothing_else(self):
        self.fog("wait-you", "--session", "s1", "--", "map", "review the plan")
        self.fog("wait-you", "--session", "s2", "--", "map", TEXT)  # not the hook's
        before = self.board.read_bytes()
        self.send("PermissionRequest")
        self.send("PermissionRequest", "s2")
        self.send("Stop")
        self.send("Stop", "s2")
        self.assertEqual(self.board.read_bytes(), before)

    def test_a_line_the_user_touched_is_left_as_it_is(self):
        cases = {
            "text after the id": lambda line: line + " call Sam first",
            "text after the id, after a dot": lambda line: line + " · call Sam",
            "edited topic": lambda line: line.replace("**map-app**", "**urgent**"),
            "ticked box": lambda line: line.replace("- [ ]", "- [x]"),
            "edited text": lambda line: line.replace("needs your OK", "NEEDS OK"),
            "removed check": lambda line: re.sub(r" · check: \w+", "", line),
            "indented note": lambda line: line + "\n  my note",
            "note after a blank line": lambda line: line + "\n\n  my note",
            "plain note": lambda line: line + "\nmy note",
        }
        for name, edit in cases.items():
            for event in ("Stop", "PostToolUse"):
                with self.subTest(name=name, event=event):
                    if self.board.exists():
                        self.board.unlink()
                    self.send("PermissionRequest")
                    [line] = self.waiting()
                    text = self.board.read_text(encoding="utf-8")
                    self.board.write_text(text.replace(line, edit(line)),
                                          encoding="utf-8")
                    before = self.board.read_bytes()
                    self.send(event)
                    self.assertEqual(self.board.read_bytes(), before)

    def test_touched_line_does_not_hide_a_new_prompt(self):
        self.send("PermissionRequest")
        [line] = self.waiting()
        text = self.board.read_text(encoding="utf-8")
        self.board.write_text(text.replace(line, line + "\n  my note"),
                              encoding="utf-8")
        self.send("PermissionRequest")
        self.assertEqual(len(self.waiting()), 2)
        self.send("Stop")
        self.assertEqual(len(self.waiting()), 1)
        self.assertIn("  my note", self.board.read_text(encoding="utf-8"))

    def test_nothing_to_do_creates_no_folder(self):
        for event in CLEARING + ("PreToolUse",):
            with self.subTest(event=event):
                self.send(event)
                self.assertFalse(self.dir.exists())


class WaitingTime(Base):
    def board_text(self):
        done = subprocess.run([sys.executable, "-I", str(FOG), "board"],
                              env=dict(self.env, CLAUDE_CONFIG_DIR=str(self.root / "c"),
                                       CODEX_HOME=str(self.root / "x")),
                              capture_output=True, encoding="utf-8", timeout=60,
                              check=True)
        return done.stdout

    def line_since(self, since):
        self.dir.mkdir(exist_ok=True)
        stamp = f" · since {since}" if since else ""
        self.board.write_text(
            f"# Board\n\n## Waiting on you\n- [ ] **map**: {TEXT}{stamp}"
            " · session: s1 · tool: Bash · id: abcd\n", encoding="utf-8")
        before = self.board.read_bytes()
        shown = self.board_text()
        self.assertEqual(self.board.read_bytes(), before)  # never rewritten
        return shown

    def ago(self, **age):
        return (datetime.now() - timedelta(**age)).strftime("%Y-%m-%d %H:%M")

    def test_minutes_hours_days(self):
        # "since" has no seconds, so allow the next minute.
        for age, wanted in ((dict(minutes=12), r"waiting 1[23] min"),
                            (dict(hours=3, minutes=5), r"waiting 3 hours"),
                            (dict(hours=1, minutes=5), r"waiting 1 hour\b"),
                            (dict(days=2, hours=1), r"waiting 2 days"),
                            (dict(days=1, hours=1), r"waiting 1 day\b")):
            with self.subTest(age=age):
                shown = " ".join(re.sub(r"[║>]", " ", self.line_since(self.ago(**age))).split())
                self.assertRegex(shown, wanted)  # the line may wrap, so join its rows

    def test_unknown_time_shows_nothing_extra(self):
        # No time, a date with no clock time, an impossible one, a future one.
        for since in ("", "2026-01-01", "2026-13-40 10:00", "2999-01-01 10:00"):
            with self.subTest(since=since):
                shown = " ".join(items(self.line_since(since)))
                self.assertIn("map: needs your OK", shown)
                self.assertNotRegex(shown, r"waiting \d")

    def test_other_lines_get_no_waiting_time(self):
        self.fog("wait-you", "--", "map", "review the plan")
        # The START HERE line has its own waiting time. items() leaves it out.
        self.assertNotRegex(" ".join(items(self.board_text())), r"waiting \d")


class BadInput(Base):
    def test_writes_nothing(self):
        good = self.payload("PermissionRequest")
        cases = [b"", b"not json", b"\xff\xfe", b"[]", b"null", b"[" * 100000]
        for change in ({"session_id": None}, {"session_id": ""},
                       {"session_id": 7}, {"hook_event_name": "PreToolUse"},
                       {"hook_event_name": ["Stop"]}):
            cases.append(json.dumps(dict(good, **change)).encode())
        for data in cases:
            with self.subTest(data=data[:60]):
                self.raw(data)
                self.assertFalse(self.dir.exists())

    def test_missing_cwd_still_adds_a_line(self):
        data = self.payload("PermissionRequest")
        del data["cwd"]
        self.raw(json.dumps(data).encode())
        self.assertIn("**a session**", self.waiting()[0])

    def test_unusable_data_folder_exits_0(self):
        self.dir.write_text("a file, not a folder")
        self.send("PermissionRequest")

    def test_held_lock_gives_up_quickly(self):
        self.dir.mkdir()
        (self.dir / "board.md.lock").write_text("someone")
        self.send("PermissionRequest")
        self.assertFalse(self.board.exists())

    def test_broken_import_exits_0(self):
        lonely = self.root / "lonely" / HOOK.name
        lonely.parent.mkdir()
        shutil.copy(HOOK, lonely)
        self.raw(json.dumps(self.payload("PermissionRequest")).encode(), lonely)


class PluginHooks(Base):
    def hooks(self):
        return json.loads((PLUGIN / "hooks" / "hooks.json").read_text())["hooks"]

    def test_events_and_commands(self):
        hooks = self.hooks()
        self.assertEqual(set(hooks), {"PermissionRequest", "SessionStart", *CLEARING}
                         - {"Interrupt"})
        for event, groups in hooks.items():
            if event == "SessionStart":
                continue  # test_top3.py checks it
            # test_idea_hook.py and test_board_hook.py check the other hooks
            hook = groups[0]["hooks"][0]
            self.assertIn("skills/brain-fog-horn/scripts/permission_hook.py",
                          hook["command"])
            self.assertTrue(hook["command"].endswith("; exit 0"))
            self.assertLessEqual(hook["timeout"], 10)

    @unittest.skipIf(os.name == "nt", "needs sh")
    def test_command_runs_in_a_shell_and_exits_0(self):
        command = self.hooks()["PermissionRequest"][0]["hooks"][0]["command"]
        spaced = self.root / "with space"
        shutil.copytree(PLUGIN, spaced, ignore=shutil.ignore_patterns("tests"))
        for root, lines in ((spaced, 1), (self.root / "gone", 1)):
            done = subprocess.run(
                ["sh", "-c", command], env=dict(self.env, CLAUDE_PLUGIN_ROOT=str(root)),
                input=json.dumps(self.payload("PermissionRequest")).encode(),
                capture_output=True, timeout=60)
            self.assertEqual((done.returncode, done.stdout), (0, b""))
            self.assertEqual(len(self.waiting()), lines)

    def test_codex_on_windows_is_not_offered(self):
        readme = (SKILL / "README.md").read_text(encoding="utf-8")
        self.assertNotIn("commandWindows", readme)
        self.assertIn("Codex on Windows is not supported yet", readme)
        security = (PLUGIN.parent.parent / "SECURITY.md").read_text(encoding="utf-8")
        self.assertIn("Codex on Windows is not supported yet", security)

    def test_readme_codex_example(self):
        readme = (SKILL / "README.md").read_text(encoding="utf-8")
        block = readme.split("## Optional: permission prompts in Codex")[1]
        hooks = json.loads(block.split("```json")[1].split("```")[0])["hooks"]
        self.assertEqual(set(hooks), {"PermissionRequest", *CLEARING}
                         - {"PostToolUseFailure"})
        self.assertLessEqual(hooks["SessionEnd"][0]["hooks"][0]["timeout"], 3)



class RealQuestions(Base):
    def test_question_tools_get_no_permission_line(self):
        for tool in ("AskUserQuestion", "ExitPlanMode"):
            self.send("PermissionRequest", tool_name=tool)
            self.assertFalse(self.dir.exists(), tool)


@unittest.skipIf(os.name == "nt", "needs sh")
class InterpreterChain(Base):
    def test_every_command_tries_all_three_and_exits_0(self):
        # ";" and not "||": Windows PowerShell 5.1 cannot parse "||".
        bin_dir = self.root / "bin"
        bin_dir.mkdir()
        ran = self.root / "ran"
        for name, code in (("python3", 127), ("python", 49), ("py", 1)):
            fake = bin_dir / name
            fake.write_text(f"#!/bin/sh\necho {name} >> '{ran}'\nexit {code}\n")
            fake.chmod(0o755)
        hooks = json.loads((PLUGIN / "hooks" / "hooks.json").read_text())["hooks"]
        for event, groups in hooks.items():
            with self.subTest(event=event):
                for hook in [h for group in groups for h in group["hooks"]]:
                    command = hook["command"]
                    self.assertNotIn("||", command)
                    self.assertNotIn("&&", command)
                    ran.write_text("")
                    done = subprocess.run(["/bin/sh", "-c", command],
                                          env=dict(self.env, PATH=str(bin_dir)),
                                          capture_output=True, timeout=60)
                    self.assertEqual(done.returncode, 0)
                    self.assertEqual(ran.read_text().split(),
                                     ["python3", "python", "py"])


if __name__ == "__main__":
    unittest.main()
