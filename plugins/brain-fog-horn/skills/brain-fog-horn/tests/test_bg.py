"""/fog-bg starts one background session and passes the task through unchanged."""

import contextlib
import io
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SKILL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL / "scripts"))

import bg  # noqa: E402

TASK = "fix the signup bug; test it; don't merge $(touch nope) `id`"


class Command(unittest.TestCase):
    def test_the_task_is_one_argument_after_the_separator(self):
        self.assertEqual(bg.command("signup-fix", TASK, False),
                         ["claude", "--bg", "--name", "signup-fix", "--", TASK])

    def test_a_git_project_gets_a_worktree(self):
        cmd = bg.command("signup-fix", TASK, True)
        self.assertIn("--worktree", cmd)
        self.assertEqual(cmd[cmd.index("--settings") + 1], bg.FROM_HERE)
        self.assertEqual(cmd[-2:], ["--", TASK])

    def test_the_name_is_cleaned(self):
        self.assertEqual(bg.slug("Signup Fix!"), "signup-fix")
        self.assertEqual(bg.slug("../../etc"), "etc")


class Start(unittest.TestCase):
    def setUp(self):
        old = os.getcwd()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(os.chdir, old)
        os.chdir(tmp.name)
        self.folder = Path(tmp.name)

    def run_main(self, name, task, code=0, said="id abc123", extra=()):
        real, calls = subprocess.run, []

        def fake(cmd, **kw):
            if cmd[0] != "claude":
                return real(cmd, **kw)
            calls.append(cmd)
            return subprocess.CompletedProcess(cmd, code, said, "")

        out = io.StringIO()
        with mock.patch.object(bg.subprocess, "run", fake), contextlib.redirect_stdout(out):
            result = bg.main(["--name", name, *extra, "--", task])
        return result, out.getvalue(), calls

    def test_outside_git_there_is_no_worktree(self):
        result, out, calls = self.run_main("signup-fix", TASK)
        self.assertEqual(result, 0)
        self.assertIn("Started: signup-fix", out)
        self.assertNotIn("--worktree", calls[0])

    def test_a_taken_name_gets_a_number(self):
        subprocess.run(["git", "init", "-q"], check=True)
        (self.folder / ".claude" / "worktrees" / "signup-fix").mkdir(parents=True)
        _, out, calls = self.run_main("signup-fix", TASK)
        self.assertIn("Started: signup-fix-2", out)
        self.assertEqual(calls[0][3], "signup-fix-2")

    def test_repo_starts_in_the_project_beside_this_folder(self):
        for name in ("here", "CritForge"):
            (self.folder / name).mkdir()
            subprocess.run(["git", "init", "-q", name], check=True)
        os.chdir(self.folder / "here")
        result, out, calls = self.run_main("fix", TASK, extra=("--repo", "critforge"))
        self.assertEqual((result, Path.cwd().name), (0, "CritForge"))
        self.assertIn("--worktree", calls[0])

    def test_an_unknown_repo_starts_nothing(self):
        result, out, calls = self.run_main("fix", TASK, extra=("--repo", "no-such-project-xyz"))
        self.assertEqual((result, calls), (1, []))
        self.assertIn("Not started", out)

    def test_uncommitted_changes_are_warned_about(self):
        subprocess.run(["git", "init", "-q"], check=True)
        (self.folder / "work.txt").write_text("half done")
        _, out, _ = self.run_main("signup-fix", TASK)
        self.assertIn("WARNING", out)

    def test_a_failure_is_shown_and_not_called_a_start(self):
        result, out, _ = self.run_main("x", TASK, code=1, said="Workspace not trusted.")
        self.assertEqual(result, 1)
        self.assertIn("Workspace not trusted.", out)
        self.assertNotIn("Started", out)

    def test_an_empty_task_starts_nothing(self):
        result, _, calls = self.run_main("x", "  ")
        self.assertEqual((result, calls), (1, []))


if __name__ == "__main__":
    unittest.main()
