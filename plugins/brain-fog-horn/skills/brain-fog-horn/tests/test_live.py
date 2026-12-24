"""The open sessions come from `claude agents --json`, and a failure shows nothing."""

import json
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import live  # noqa: E402

ENTRIES = [{"name": "a", "status": "idle", "kind": "interactive"},
           {"name": "b", "status": "busy", "kind": "interactive"},
           {"name": "c", "state": "blocked", "kind": "background"}]


def ask(out, code=0):
    done = subprocess.CompletedProcess([], code, out, "")
    with mock.patch.object(live.shutil, "which", return_value="claude"), \
            mock.patch.object(live.subprocess, "run", return_value=done):
        return live.open_sessions()


class Live(unittest.TestCase):
    def test_blocked_first_and_idle_last(self):
        self.assertEqual([r[0] for r in ask(json.dumps(ENTRIES))], ["c", "b", "a"])

    def test_the_board_names_what_is_not_idle_and_counts_the_rest(self):
        self.assertEqual(live.board_rows(ask(json.dumps(ENTRIES)), "say more"),
                         ["blocked: c (background)", "working: b", "1 idle (say more)"])

    def test_nothing_open_gives_no_rows(self):
        self.assertEqual(live.board_rows(ask("[]"), "x"), [])

    def test_a_failure_is_not_an_empty_list(self):
        self.assertIsNone(ask("", 1))
        self.assertIsNone(ask("not json"))


if __name__ == "__main__":
    unittest.main()
