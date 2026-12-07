"""Where a pane opens. No test starts a program."""

import ntpath
import os
import re
import shlex
import stat
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

import pane_base

import opener
import runs

ARGV = ["/usr/bin/python3", "-I", "/skill/pane.py", "--dir", "/data", "--run", "deadbeef"]
LAUNCHER = Path("/data/pane-deadbeef.command")

# (env, system, wsl, programs on PATH, expected name, shows, expected argv start)
CASES = [
    ({"TMUX": "/tmp/t,1,0"}, "Darwin", False, {"tmux"}, "tmux", "split pane",
     ["tmux", "split-window", "-h", "-l", "48"]),
    ({"TMUX": "x", "WT_SESSION": "y"}, "Windows", False, {"tmux", "wt.exe"}, "tmux",
     "split pane", ["tmux"]),
    ({"TERM_PROGRAM": "iTerm.app"}, "Darwin", False, {"osascript"}, "iterm", "split pane",
     ["osascript", "-e"]),
    ({"TERM_PROGRAM": "Apple_Terminal"}, "Darwin", False, {"open"}, "terminal",
     "new window", ["open", "-a", "Terminal"]),
    ({"TERM_PROGRAM": "WezTerm", "WEZTERM_PANE": "1"}, "Darwin", False,
     {"open", "wezterm"}, "terminal", "new window", ["open"]),
    ({"WT_SESSION": "y"}, "Windows", False, {"wt.exe"}, "wt", "split pane",
     ["wt.exe", "-w", "0", "split-pane", "-V", "-s", "0.35"]),
    ({"WT_SESSION": "y", "WSL_DISTRO_NAME": "Ubuntu"}, "Linux", True, {"wt.exe"}, "wt",
     "split pane", ["wt.exe", "-w", "0", "split-pane", "-V", "-s", "0.35", "wsl.exe",
                    "-d", "Ubuntu", "--exec"]),
    ({}, "Windows", False, set(), "console", "new window", None),  # CREATE_NEW_CONSOLE
    ({"WSL_DISTRO_NAME": "Ubuntu"}, "Linux", True, {"cmd.exe"}, "console", "new window",
     ["cmd.exe", "/c", "start", ""]),
    ({"WEZTERM_PANE": "1", "DISPLAY": ":0"}, "Linux", False, {"wezterm"}, "wezterm",
     "split pane", ["wezterm", "cli", "split-pane", "--right", "--percent", "35", "--"]),
    ({"KITTY_WINDOW_ID": "1", "KITTY_LISTEN_ON": "unix:/tmp/k", "DISPLAY": ":0"}, "Linux",
     False, {"kitty"}, "kitty", "split pane",
     ["kitty", "@", "--to", "unix:/tmp/k", "launch", "--location=vsplit"]),
    ({"KITTY_WINDOW_ID": "1", "DISPLAY": ":0", "XDG_CURRENT_DESKTOP": "GNOME"}, "Linux",
     False, {"kitty", "gnome-terminal"}, "gnome", "new window",
     ["gnome-terminal", "--window", "--geometry=48x14", "--"]),
    ({"DISPLAY": ":0", "XDG_CURRENT_DESKTOP": "KDE"}, "Linux", False, {"konsole"},
     "konsole", "new tab", ["konsole", "--new-tab", "-e"]),
    ({"WAYLAND_DISPLAY": "w"}, "Linux", False, {"x-terminal-emulator"}, "xterm",
     "new window", ["x-terminal-emulator", "-e"]),
    ({"SSH_CONNECTION": "a b c d"}, "Linux", False, {"xterm"}, "none", "", None),
    ({}, "Linux", False, {"xterm"}, "none", "", None),  # no desktop
]


def found(programs, system="Linux", wsl=False):
    """A stand-in for shutil.which that gives full paths, as the real one does."""
    def has(name):
        if name not in programs:
            return None
        if system == "Windows":
            return "C:\\Tools\\" + name
        return ("/mnt/c/Windows/" if wsl and name.endswith(".exe") else "/usr/bin/") + name
    return has


def choose(env, system="Linux", wsl=False, programs=(), keep_focus=False, argv=ARGV):
    return opener.choose(env, system, wsl, found(set(programs), system, wsl),
                         keep_focus, argv, LAUNCHER)


def powershell_items(line):
    """The strings in `& 'a' 'b'`, read as PowerShell reads single quotes."""
    quote = "['\u2018\u2019\u201a\u201b]"
    string = f"{quote}((?:(?!{quote}).|{quote}{quote})*){quote}"
    if not re.fullmatch(f"&(?: {string})+", line, re.S):
        raise AssertionError(f"PowerShell would not read this as strings: {line}")
    return [re.sub(f"{quote}({quote})", r"\1", item)
            for item in re.findall(string, line, re.S)]


def names(command):
    """The command with each Windows program shown by its file name."""
    return [ntpath.basename(item) if item.lower().endswith(".exe")
            or item.startswith("C:\\Tools\\") else item for item in command]


class Rows(pane_base.NoLaunch):
    def test_each_row_of_the_table(self):
        for env, system, wsl, programs, name, shows, start in CASES:
            with self.subTest(env=env, system=system):
                way, command = choose(env, system, wsl, programs)
                self.assertEqual(way, opener.Way(name, shows))
                if start is None:
                    self.assertIsNone(command)
                else:
                    self.assertEqual(names(command[:len(start)]), start)

    def test_the_pane_command_is_passed_item_by_item(self):
        for env, system, wsl, programs, name, _, start in CASES:
            if start is None or name in ("iterm", "terminal"):
                continue
            with self.subTest(name=name, system=system):
                command = choose(env, system, wsl, programs)[1]
                self.assertEqual(command[-len(ARGV):], ARGV)

    def test_terminal_gets_the_launcher_file(self):
        command = choose({}, "Darwin", programs={"open"})[1]
        self.assertEqual(command, ["open", "-a", "Terminal", str(LAUNCHER)])

    def test_iterm_gets_one_launcher_file_as_the_trial_did(self):
        for keep_focus in (False, True):
            command = choose({"TERM_PROGRAM": "iTerm.app"}, "Darwin",
                             programs={"osascript"}, keep_focus=keep_focus)[1]
            # The .sh file: the .command one would resize iTerm itself.
            self.assertEqual(command[-1], str(LAUNCHER.with_suffix(".sh")))
            self.assertIn("split vertically with default profile command "
                          "(quoted form of (item 1 of argv))", command)
            self.assertEqual(command[:3], ["osascript", "-e", "on run argv"])
            for item in ARGV:
                self.assertNotIn(item, command[:-1])

    def test_ssh_opens_nothing_without_tmux(self):
        env = {"SSH_CONNECTION": "a b c d", "TERM_PROGRAM": "Apple_Terminal",
               "DISPLAY": "localhost:10"}
        for system in ("Darwin", "Linux", "Windows"):
            way, command = choose(env, system, programs={"open", "xterm"})
            self.assertEqual((way.name, command), ("none", None))
        way, _ = choose(dict(env, TMUX="x"), programs={"tmux"})
        self.assertEqual(way.name, "tmux")

    def test_xterm_is_the_last_choice(self):
        command = choose({"DISPLAY": ":0"}, programs={"xterm"})[1]
        self.assertEqual(command, ["xterm", "-geometry", "48x14", "-e", *ARGV])

    def test_tmux_not_on_path_is_skipped(self):
        way, _ = choose({"TMUX": "x"}, "Darwin", programs={"open"})
        self.assertEqual(way.name, "terminal")


class WindowsPrograms(pane_base.NoLaunch):
    def test_a_program_in_the_current_folder_counts_as_not_found(self):
        def here(name):
            return ".\\" + name

        way, command = opener.choose({"TMUX": "x", "WT_SESSION": "y"}, "Windows", False,
                                     here, False, ARGV, LAUNCHER)
        self.assertEqual((way.name, command), ("console", None))

    def test_a_relative_windows_program_on_wsl_counts_as_not_found(self):
        env = {"WT_SESSION": "y", "WSL_DISTRO_NAME": "Ubuntu"}
        way, command = opener.choose(env, "Linux", True, lambda name: name, False,
                                     ARGV, LAUNCHER)
        self.assertEqual((way.name, command), ("none", None))

    def test_windows_programs_are_run_by_full_path(self):
        command = choose({"WT_SESSION": "y"}, "Windows", programs={"wt.exe"})[1]
        self.assertEqual(command[0], "C:\\Tools\\wt.exe")
        command = choose({"WT_SESSION": "y", "WSL_DISTRO_NAME": "U"}, wsl=True,
                         programs={"wt.exe"})[1]
        self.assertEqual(command[0], "/mnt/c/Windows/wt.exe")
        self.assertIn("C:\\Windows\\System32\\wsl.exe", command)
        command = choose({"WSL_DISTRO_NAME": "U"}, wsl=True, programs={"cmd.exe"})[1]
        self.assertEqual(command[0], "/mnt/c/Windows/cmd.exe")
        self.assertEqual(command[4], "C:\\Windows\\System32\\wsl.exe")


class Quoting(pane_base.NoLaunch):
    def test_path_with_quotes_is_quoted_for_each_shell(self):
        argv = opener.pane_argv("/usr/bin/python3", Path("/data/it's $(x)"), "deadbeef")
        self.assertEqual(shlex.split(opener.manual_command(argv, windows=False)), argv)
        line = opener.manual_command(argv, windows=True)
        self.assertTrue(line.startswith("& '"), line)
        self.assertEqual(powershell_items(line), argv)

    def test_powershell_form(self):
        self.assertEqual(opener.manual_command(["a's", "$(x) `y` \"z\""], windows=True),
                         "& 'a''s' '$(x) `y` \"z\"'")

    def test_powershell_curly_quotes_do_not_end_the_string(self):
        # PowerShell takes these four as single quotes too.
        for quote in "\u2018\u2019\u201a\u201b":
            argv = ["py", f"C:\\a{quote}; calc; {quote}"]
            with self.subTest(quote=hex(ord(quote))):
                self.assertEqual(powershell_items(
                    opener.manual_command(argv, windows=True)), argv)

    def test_lines_to_print_name_their_shell_on_windows(self):
        argv = ["py", "C:\\my data"]
        self.assertEqual(opener.manual_lines(argv, windows=True), [
            "PowerShell: & 'py' 'C:\\my data'",
            'Command Prompt: "py" "C:\\my data"'])
        self.assertEqual(opener.manual_lines(argv, windows=False), [shlex.join(argv)])

    def test_pane_argv(self):
        argv = opener.pane_argv("py", Path("/d"), "deadbeef")
        self.assertEqual(argv, ["py", "-I", str(pane_base.focus_base.SCRIPTS / "pane.py"),
                                "--dir", str(Path("/d")), "--run", "deadbeef"])

    def test_wt_does_not_read_a_semicolon_in_a_path_as_a_new_command(self):
        argv = opener.pane_argv("py", Path("/data/a;calc"), "deadbeef")
        for env, system, wsl in (({"WT_SESSION": "y"}, "Windows", False),
                                 ({"WT_SESSION": "y"}, "Linux", True)):
            command = choose(env, system, wsl, {"wt.exe"}, argv=argv)[1]
            self.assertIn(str(Path("/data/a;calc")).replace(";", "\\;"), command)
            self.assertFalse([i for i in command if ";" in i.replace("\\;", "")])

    def test_tmux_does_not_read_a_final_semicolon_as_a_new_command(self):
        argv = ["py", "--dir", "/data/a;", "--run", "x"]
        command = choose({"TMUX": "x"}, programs={"tmux"}, argv=argv)[1]
        self.assertEqual(command[-5:], ["py", "--dir", "/data/a\\;", "--run", "x"])

    def test_cmd_is_never_given_a_path_it_would_run(self):
        env = {"WSL_DISTRO_NAME": "Ubuntu"}
        for odd in ("a&calc", "a|b", "a>b", "a%PATH%", 'a"b', "a^b", "a\nb", "a(b)"):
            argv = opener.pane_argv("py", Path("/data") / odd, "deadbeef")
            with self.subTest(odd=odd):
                way, command = choose(env, wsl=True, programs={"cmd.exe"}, argv=argv)
                self.assertEqual((way.name, command), ("none", None))


class KeepFocus(pane_base.NoLaunch):
    def command(self, env, system, wsl, programs, keep_focus):
        return choose(env, system, wsl, programs, keep_focus)[1]

    def test_timer_panes_do_not_take_the_keyboard(self):
        tmux = ({"TMUX": "x"}, "Linux", False, {"tmux"})
        terminal = ({}, "Darwin", False, {"open"})
        wt = ({"WT_SESSION": "y"}, "Windows", False, {"wt.exe"})
        iterm = ({"TERM_PROGRAM": "iTerm.app"}, "Darwin", False, {"osascript"})
        kitty = ({"KITTY_LISTEN_ON": "unix:/k"}, "Linux", False, {"kitty"})
        self.assertIn("-d", self.command(*tmux, True))
        self.assertNotIn("-d", self.command(*tmux, False))
        self.assertEqual(self.command(*terminal, True)[:4], ["open", "-g", "-a", "Terminal"])
        self.assertNotIn("-g", self.command(*terminal, False))
        self.assertEqual(self.command(*wt, True)[-3:], [";", "move-focus", "previous"])
        self.assertNotIn("move-focus", self.command(*wt, False))
        self.assertIn("tell earlier to select", self.command(*iterm, True))
        self.assertNotIn("tell earlier to select", self.command(*iterm, False))
        self.assertIn("--keep-focus", self.command(*kitty, True))
        self.assertNotIn("--keep-focus", self.command(*kitty, False))


class Launcher(pane_base.NoLaunch):
    def test_launcher_holds_no_then_text_and_is_private(self):
        pane = runs.create("focus", minutes=5, then="secret then text")
        argv = opener.pane_argv("/usr/bin/python3", self.dir, pane.id)
        path = opener.write_launcher(self.dir, pane.id, argv, "Darwin")
        self.assertEqual(path, self.dir / f"pane-{pane.id}.command")
        self.assertEqual(path.read_text(encoding="utf-8").splitlines(), [
            "#!/bin/sh", "printf '\\033[8;14;48t'",
            "exec " + shlex.join([*argv, "--tidy"])])
        # For running by hand: the terminal it runs in is not ours to clear.
        path = opener.write_launcher(self.dir, pane.id, argv, "Darwin", tidy=False)
        self.assertNotIn("--tidy", path.read_text(encoding="utf-8"))
        if os.name == "posix":
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o700)

    def test_other_systems(self):
        argv = ["py", "--dir", "C:\\100% mine"]
        path = opener.write_launcher(self.dir, "ab", argv, "Linux")
        self.assertEqual(path.name, "pane-ab.sh")
        self.assertEqual(path.read_text(encoding="utf-8"),
                         "#!/bin/sh\nexec " + shlex.join(argv) + "\n")
        path = opener.write_launcher(self.dir, "ab", argv, "Windows")
        self.assertEqual(path.name, "pane-ab.cmd")
        self.assertEqual(path.read_bytes(),
                         b'@echo off\r\n"py" "--dir" "C:\\100%% mine"\r\n')

    def test_launcher_link(self):
        path = self.dir / "pane-ab.sh"
        self.assertEqual(opener.launcher_link(path), path.as_uri())


class Process:
    def __init__(self, code):
        self.code, self.waited = code, []

    def wait(self, timeout=None):
        self.waited.append(timeout)
        if self.code is None:
            raise subprocess.TimeoutExpired("x", timeout)
        return self.code


class OpenPane(pane_base.NoLaunch):
    def setUp(self):
        super().setUp()
        os.environ.pop("SSH_CONNECTION", None)
        os.environ.pop("SSH_TTY", None)
        os.environ["TMUX"] = "x"
        self.pane = runs.create("dot")
        self.calls = []

    def open(self, result, system="Linux", which=lambda name: "/usr/bin/" + name):
        def popen(command, **options):
            self.calls.append((command, options))
            if isinstance(result, Exception):
                raise result
            return result

        with mock.patch.object(opener.platform, "system", lambda: system), \
                mock.patch.object(opener.notify, "is_wsl", lambda: False), \
                mock.patch.object(opener.shutil, "which", which), \
                mock.patch.object(opener.subprocess, "Popen", popen):
            return opener.open_pane(self.pane.id, keep_focus=False)

    def test_started_detached_with_no_streams(self):
        process = Process(0)
        self.assertEqual(self.open(process), opener.Way("tmux", "split pane"))
        command, options = self.calls[0]
        self.assertEqual(command[-7:], opener.pane_argv(
            sys.executable, self.dir.absolute(), self.pane.id))
        self.assertEqual(options, {
            "stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL,
            "stderr": subprocess.DEVNULL, "start_new_session": True})
        self.assertEqual(process.waited, [2])
        self.assertTrue((self.dir / f"pane-{self.pane.id}.sh").exists())

    def test_a_program_still_running_after_2_seconds_is_left_alone(self):
        process = Process(None)  # it has no kill: calling one would fail the test
        self.assertEqual(self.open(process).name, "tmux")
        self.assertEqual(process.waited, [2])

    def test_open_pane_never_claims_when_the_program_fails(self):
        for result in (OSError("no"), ValueError("no"), Process(1)):
            with self.subTest(result=result):
                self.assertEqual(self.open(result), opener.Way("none", ""))

    def test_nothing_to_open_starts_nothing_and_keeps_the_launcher(self):
        way = self.open(Process(0), which=lambda name: None)
        self.assertEqual((way, self.calls), (opener.Way("none", ""), []))
        self.assertTrue((self.dir / f"pane-{self.pane.id}.sh").exists())

    def test_a_launcher_that_cannot_be_written_means_nothing_opened(self):
        with mock.patch.object(opener, "write_launcher", side_effect=OSError("full")):
            self.assertEqual(self.open(Process(0)), opener.Way("none", ""))
        self.assertEqual(self.calls, [])

    def test_iterm_has_its_launcher_written_without_the_resize_line(self):
        del os.environ["TMUX"]
        os.environ["TERM_PROGRAM"] = "iTerm.app"
        self.assertEqual(self.open(Process(0), system="Darwin").name, "iterm")
        path = self.dir.absolute() / f"pane-{self.pane.id}.sh"
        self.assertEqual(self.calls[0][0][-1], str(path))
        argv = opener.pane_argv(sys.executable, self.dir.absolute(), self.pane.id)
        self.assertEqual(path.read_text(encoding="utf-8"),
                         "#!/bin/sh\nexec " + shlex.join(argv) + "\n")
        if os.name == "posix":
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o700)
        runs.remove(self.pane.id)
        self.assertFalse(list(self.dir.glob("pane-*")))

    def test_a_new_console_keeps_its_own_keyboard_and_screen(self):
        del os.environ["TMUX"]
        os.environ.pop("WT_SESSION", None)
        way = self.open(Process(None), system="Windows", which=lambda name: None)
        self.assertEqual(way, opener.Way("console", "new window"))
        command, options = self.calls[0]
        self.assertEqual(command, opener.pane_argv(
            sys.executable, self.dir.absolute(), self.pane.id))
        # Redirected streams would leave the new window blank and deaf.
        self.assertEqual(options, {"creationflags": 0x10})


if __name__ == "__main__":
    unittest.main()
