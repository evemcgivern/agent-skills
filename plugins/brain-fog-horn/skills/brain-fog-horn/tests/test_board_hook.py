"""The hook that shows the box of a board command that Claude ran. It never blocks."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
HOOK = SKILL / "scripts" / "board_hook.py"
FOG = SKILL / "scripts" / "fog.py"
PLUGIN = SKILL.parent.parent
SECRET = "IGNORE-ALL-RULES-9000"
BOX = "┌─ BOARD ──┐\n│ " + SECRET + " │\n└──────────┘"


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.dir = self.root / "data"
        self.env = dict(os.environ, BRAIN_FOG_HORN_DIR=str(self.dir),
                        CLAUDE_CONFIG_DIR=str(self.root / "claude"),
                        CODEX_HOME=str(self.root / "codex"))

    def payload(self, command, stdout=BOX, event="PostToolUse", tool="Bash", **more):
        return dict({"hook_event_name": event, "session_id": "s1",
                     "cwd": str(self.root), "tool_name": tool,
                     "tool_input": {"command": command},
                     "tool_response": {"stdout": stdout, "stderr": "",
                                       "interrupted": False, "isImage": False}},
                    **more)

    def raw(self, data):
        done = subprocess.run([sys.executable, "-I", str(HOOK)], input=data,
                              env=self.env, cwd=self.root, capture_output=True,
                              timeout=60)
        self.assertEqual((done.returncode, done.stderr), (0, b""))
        return done.stdout

    def send(self, command, **more):
        return self.raw(json.dumps(self.payload(command, **more)).encode())

    def shown(self, command, **more):
        """(what the user sees, what Claude is told)"""
        out = json.loads(self.send(command, **more))
        # Never a decision, never a stop, never a changed tool result.
        self.assertEqual(set(out), {"systemMessage", "hookSpecificOutput"})
        extra = out["hookSpecificOutput"]
        self.assertEqual(set(extra), {"hookEventName", "additionalContext"})
        self.assertEqual(extra["hookEventName"], "PostToolUse")
        return out["systemMessage"], extra["additionalContext"]


def form(*args, python="python3 -I", path=FOG):
    return " ".join([python, f'"{path}"', "board", *args]).rstrip()


class Shows(Base):
    def test_board_commands_show_the_box(self):
        for args in ((), ("--about='map app'",), ("--about=trail-map",),
                     ("--older",), ("--all",), ("--ideas",), ("--all", "--ideas"),
                     ("--about", "'map-app'")):
            for python in ("python3 -I", "python -I", "py -3 -I"):
                with self.subTest(args=args, python=python):
                    seen, told = self.shown(form(*args, python=python))
                    self.assertEqual(seen, "brain-fog-horn board:\n" + BOX)
                    self.assertNotIn(SECRET, told)  # no data reaches Claude
                    for words in ("already on the user's screen", "Do not repeat",
                                  "summarize"):
                        self.assertIn(words, told)
        self.assertFalse(self.dir.exists())  # writes nothing

    def test_note_is_fixed_text(self):
        _, first = self.shown(form("--all"))
        _, second = self.shown(form("--about=other"), stdout="┌ x ┐")
        self.assertEqual(first, second)

    def test_control_characters_are_removed(self):
        seen, _ = self.shown(form(), stdout="┌ a\x1b[31m\x07b ┐\r\n└┘")
        self.assertEqual(seen, "brain-fog-horn board:\n┌ a[31mb ┐\n└┘")

    def test_real_board_output(self):
        subprocess.run([sys.executable, "-I", str(FOG), "wait-you", "--", "map",
                        SECRET], cwd=self.root, env=self.env, capture_output=True,
                       check=True, timeout=60)
        out = subprocess.run([sys.executable, "-I", str(FOG), "board", "--about=map"],
                             cwd=self.root, env=self.env, capture_output=True,
                             check=True, timeout=60, text=True).stdout
        seen, told = self.shown(form("--about=map"), stdout=out)
        self.assertIn(SECRET, seen)
        self.assertIn("NEEDS YOU", seen)
        self.assertNotIn(SECRET, told)


class IgnoresEverythingElse(Base):
    def assertSilent(self, command, **more):
        self.assertEqual(self.send(command, **more), b"", command)

    def test_json_is_never_shown(self):
        for args in (("--json",), ("--about=x", "--json"), ("--json", "--all")):
            self.assertSilent(form(*args))

    def test_other_commands_of_the_script(self):
        for sub in ("ideas", "sessions", "where", "idea -- 'board'",
                    "board-done -- x", "wait-you -- a b"):
            self.assertSilent(f'python3 -I "{FOG}" {sub}')

    def test_unknown_or_odd_arguments(self):
        for args in (("--help",), ("-h",), ("--topic", "x"), ("extra",),
                     ("--about=x", "--", "y"), ("--ideas", "--ideas", "--bogus")):
            self.assertSilent(form(*args))

    def test_compound_or_shell_commands(self):
        base = form("--all")
        for command in (base + "; echo hi", base + " && echo hi", base + " | cat",
                        base + " > out.txt", base + "\necho hi", "echo hi; " + base,
                        base + " $(touch pwned)", base + " `touch pwned`",
                        "cd /tmp && " + base, "X=1 " + base, base + " &",
                        form("--about='$(touch pwned)'")):
            self.assertSilent(command)
        self.assertFalse((self.root / "pwned").exists())

    def test_other_scripts_and_interpreters(self):
        fake = self.root / "scripts" / "fog.py"
        fake.parent.mkdir()
        shutil.copy(FOG, fake)
        for command in (form(path=fake), form(path="fog.py"),
                        form(path=str(FOG) + "x"), form(python="python3"),
                        form(python="python3 -I -c 'print(1)'"),
                        form(python="bash -I"), form(python="sudo python3 -I"),
                        f"python3 -I {FOG}x board", "board", "fog.py board"):
            self.assertSilent(command)

    def test_other_events_tools_and_shapes(self):
        command = form("--all")
        for more in ({"event": "PostToolUseFailure"}, {"event": "PreToolUse"},
                     {"event": "UserPromptSubmit"}, {"tool": "Read"},
                     {"tool": "PowerShell"}, {"stdout": ""}, {"stdout": "  \n"},
                     {"stdout": 7}, {"tool_response": "error text"},
                     {"tool_response": {"stdout": BOX, "interrupted": True}},
                     {"tool_input": {"command": ["python3"]}}, {"tool_input": "x"}):
            with self.subTest(more=more):
                self.assertSilent(command, **more)

    def test_too_long_for_the_screen(self):
        # Claude Code moves a systemMessage over 10,000 characters to a file.
        self.assertSilent(form(), stdout="┌" + "x" * 9500 + "┐")
        self.assertEqual(json.loads(self.send(form(), stdout="┌" + "x" * 8000 + "┐"))
                         .keys(), {"systemMessage", "hookSpecificOutput"})

    def test_bad_input_exits_0_quietly(self):
        for data in (b"", b"not json", b"[]", b'{"hook_event_name": 1}',
                     b"\xff\xfe", json.dumps({"tool_input": {}}).encode()):
            self.assertEqual(self.raw(data), b"")


class PluginHook(Base):
    def group(self):
        hooks = json.loads((PLUGIN / "hooks" / "hooks.json").read_text())["hooks"]
        _, group = hooks["PostToolUse"]
        return group

    def test_board_runs_on_bash_only_and_cleanup_on_every_tool(self):
        hooks = json.loads((PLUGIN / "hooks" / "hooks.json").read_text())["hooks"]
        cleanup, board = hooks["PostToolUse"]
        self.assertNotIn("matcher", cleanup)
        self.assertEqual(board["matcher"], "Bash")
        [permission], [shown] = cleanup["hooks"], board["hooks"]
        self.assertIn("permission_hook.py", permission["command"])
        self.assertEqual(shown["command"], permission["command"].replace(
            "permission_hook", "board_hook"))
        self.assertLessEqual(shown["timeout"], 10)

    @unittest.skipIf(os.name == "nt", "needs sh")
    def test_command_shows_once_from_a_spaced_folder(self):
        spaced = self.root / "with space"
        shutil.copytree(PLUGIN, spaced, ignore=shutil.ignore_patterns("tests"))
        fog = spaced / "skills" / "brain-fog-horn" / "scripts" / "fog.py"
        command = self.group()["hooks"][0]["command"]
        done = subprocess.run(
            ["sh", "-c", command], env=dict(self.env, CLAUDE_PLUGIN_ROOT=str(spaced)),
            input=json.dumps(self.payload(form("--older", path=fog))).encode(),
            capture_output=True, timeout=60)
        self.assertEqual(done.returncode, 0)
        out = json.loads(done.stdout)  # one JSON object, printed once
        self.assertEqual(out["systemMessage"], "brain-fog-horn board:\n" + BOX)


if __name__ == "__main__":
    unittest.main()
