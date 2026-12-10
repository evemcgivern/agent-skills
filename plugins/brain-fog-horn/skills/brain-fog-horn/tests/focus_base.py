"""Shared set-up for the top 3 and check-in tests. Synthetic data only."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
SCRIPTS = SKILL / "scripts"
HOOK = SCRIPTS / "focus_hook.py"
FOG = SCRIPTS / "fog.py"
sys.path.insert(0, str(SCRIPTS))


def inside(text):
    """The rows between a double title rule and its closing rule."""
    found, shown = [], False
    for line in text.splitlines():
        if line.startswith("═"):
            shown = line.startswith("══ ")
        elif shown:
            found.append(line)
    return found


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.dir = self.root / "data"
        # Never read the real session logs from a test.
        self.env = dict(os.environ, BRAIN_FOG_HORN_DIR=str(self.dir),
                        CLAUDE_CONFIG_DIR=str(self.root / "claude"),
                        CODEX_HOME=str(self.root / "codex"))
        saved = dict(os.environ)
        os.environ.update(self.env)
        self.addCleanup(lambda: (os.environ.clear(), os.environ.update(saved)))

    def session(self, number, minutes=60, reply=None, folder_name=None, title=None):
        """A synthetic Claude session that asked a question `minutes` ago."""
        folder = self.root / "claude" / "projects" / "-work"
        folder.mkdir(parents=True, exist_ok=True)
        at = datetime.now(timezone.utc) - timedelta(minutes=minutes)
        record = {"type": "assistant", "sessionId": f"sess-{number}",
                  "cwd": f"/work/{folder_name or 'p' + str(number)}", "timestamp": at.strftime(
                      "%Y-%m-%dT%H:%M:%S.000Z"),
                  "message": {"stop_reason": "end_turn", "content": [
                      {"type": "text", "text": reply or f"Ship {number}?"}]}}
        path = folder / f"sess-{number}.jsonl"
        lines = [json.dumps(record)]
        if title:  # Claude Code's generated title: here the first words of a message
            lines.append(json.dumps({"type": "ai-title", "aiTitle": title,
                                     "sessionId": f"sess-{number}"}))
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        os.utime(path, (at.timestamp(), at.timestamp()))

    def fog(self, *args):
        return subprocess.run([sys.executable, "-I", str(FOG), *args], env=self.env,
                              cwd=self.root, capture_output=True, encoding="utf-8",
                              timeout=60)

    def hook(self, event, raw=None, **fields):
        """The parsed output of the hook, or None if it printed nothing."""
        data = raw if raw is not None else json.dumps(
            dict({"hook_event_name": event, "session_id": "me"}, **fields)).encode()
        done = subprocess.run([sys.executable, "-I", str(HOOK)], input=data,
                              env=self.env, cwd=self.root, capture_output=True,
                              timeout=60)
        self.assertEqual((done.returncode, done.stderr), (0, b""))
        return json.loads(done.stdout) if done.stdout.strip() else None

    def start(self, **fields):
        return self.hook("SessionStart", source="startup", **fields)

    def say(self, prompt, **fields):
        return self.hook("UserPromptSubmit", prompt=prompt, **fields)

    def state(self):
        return json.loads((self.dir / "focus.json").read_text(encoding="utf-8"))

    def write_state(self, **parts):
        self.dir.mkdir(parents=True, exist_ok=True)
        (self.dir / "focus.json").write_text(json.dumps(parts), encoding="utf-8")

    def text(self, out):
        return out["systemMessage"] if out else ""
