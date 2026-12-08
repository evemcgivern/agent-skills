"""Shared set-up for the fog-study tests. Synthetic data only."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
SCRIPTS = SKILL / "scripts"
STUDY = SCRIPTS / "study.py"
HOOK = SCRIPTS / "study_hook.py"
sys.path.insert(0, str(SCRIPTS))


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        saved = dict(os.environ)
        os.environ["BRAIN_FOG_HORN_DIR"] = str(self.dir)
        self.addCleanup(lambda: (os.environ.clear(), os.environ.update(saved)))

    def study(self, *args, cwd=None) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, "-I", str(STUDY), *map(str, args)], cwd=cwd,
            capture_output=True, encoding="utf-8", timeout=30)

    def hook(self, prompt: str, sid: str = "s1") -> dict | None:
        event = {"hook_event_name": "UserPromptSubmit", "session_id": sid,
                 "prompt": prompt}
        done = subprocess.run(
            [sys.executable, "-I", str(HOOK)], input=json.dumps(event),
            capture_output=True, encoding="utf-8", timeout=30)
        self.assertEqual(done.returncode, 0, done.stderr)
        return json.loads(done.stdout) if done.stdout.strip() else None

    def doc_json(self, key: str) -> dict:
        path = self.dir / f"study-{key}.json"
        return json.loads(path.read_text(encoding="utf-8"))
