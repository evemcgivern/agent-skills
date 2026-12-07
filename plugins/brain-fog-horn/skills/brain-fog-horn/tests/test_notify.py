"""Notifications and the chime. No test sends one or plays one."""

import os
import subprocess
import unittest
from unittest import mock

from pane_base import NoLaunch

import notify

ODD = "it's $(rm -rf ~) `x` \"y\"\nnext -z 🙂"
BUS = {"DBUS_SESSION_BUS_ADDRESS": "x"}
WSL_PS = "/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe"
ROOT = {"SystemRoot": r"C:\Windows"}
WIN_PS = r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe"


def which_all(name):
    return f"/usr/bin/{name}"


def only(*names):
    return lambda name: which_all(name) if name in names else None


class Commands(NoLaunch):
    def setUp(self):
        super().setUp()
        # As on a Windows machine with PowerShell. NoLaunch puts os.environ back.
        os.environ.update(ROOT)
        patch = mock.patch.object(notify.os.path, "exists", lambda p: p == WIN_PS)
        patch.start()
        self.addCleanup(patch.stop)

    def test_text_is_one_argv_item_never_in_the_script(self):
        argv, extra = notify.notify_argv(ODD, "Darwin", False, which_all, {})
        self.assertEqual(argv[:2], ["osascript", "-e"])
        self.assertEqual(argv[-2:], ["brain-fog-horn", notify.clean_text(ODD)])
        self.assertNotIn("rm -rf", " ".join(argv[:-1]))
        argv, extra = notify.notify_argv(ODD, "Windows", False, which_all, ROOT)
        self.assertEqual(argv[0], WIN_PS)
        self.assertNotIn("rm -rf", " ".join(argv))
        self.assertEqual(extra["BFH_NOTE"], notify.clean_text(ODD))

    def test_clean_text_drops_controls_collapses_and_cuts(self):
        self.assertEqual(notify.clean_text(" a\x00\x1b[31m\r\n\tb\x7f\x9bc \udcff"),
                         "a [31m b c")
        self.assertEqual(notify.clean_text("x" * 500), "x" * notify.TEXT_MAX)
        self.assertEqual(notify.TEXT_MAX, 200)

    def test_wsl_passes_the_text_through_wslenv(self):
        argv, extra = notify.notify_argv("hi", "Linux", True, which_all, {"WSLENV": "A/u"})
        self.assertEqual(extra["WSLENV"], "A/u:BFH_NOTE/u")
        _, extra = notify.notify_argv("hi", "Linux", True, which_all, {})
        self.assertEqual(extra["WSLENV"], "BFH_NOTE/u")

    def test_wsl_finds_powershell_off_the_path(self):
        with mock.patch.object(notify.os.path, "exists", lambda p: p == WSL_PS):
            argv, _ = notify.notify_argv("hi", "Linux", True, only(), {})
        self.assertEqual(argv[0], WSL_PS)
        self.assertEqual(notify.chime_argv("Linux", True, only(), lambda p: p == WSL_PS)[0],
                         WSL_PS)
        with mock.patch.object(notify.os.path, "exists", lambda p: False):
            self.assertIsNone(notify.notify_argv("hi", "Linux", True, only(), BUS))
        self.assertIsNone(notify.chime_argv("Linux", True, only(), lambda p: False))

    def test_windows_uses_only_the_system_powershell(self):
        # A search by name would look in the current folder first.
        planted = lambda name: ".\\powershell.exe"
        argv, _ = notify.notify_argv("hi", "Windows", False, planted, ROOT)
        self.assertEqual(argv[0], WIN_PS)
        self.assertEqual(notify.chime_argv("Windows", False, planted,
                                           lambda p: p == WIN_PS)[0], WIN_PS)

    def test_windows_without_system_powershell_sends_nothing(self):
        self.assertIsNone(notify.chime_argv("Windows", False, which_all, lambda p: False))
        with mock.patch.object(notify.os.path, "exists", lambda p: False):
            self.assertIsNone(notify.notify_argv("hi", "Windows", False, which_all, ROOT))
        for env in ({}, {"SystemRoot": ""}, {"SystemRoot": "Windows"}):
            os.environ.pop("SystemRoot", None)
            os.environ.update(env)
            with mock.patch.object(notify.os.path, "exists", lambda p: True):
                self.assertIsNone(
                    notify.notify_argv("hi", "Windows", False, which_all, env), env)
            self.assertIsNone(
                notify.chime_argv("Windows", False, which_all, lambda p: True), env)

    def test_wsl_ignores_a_relative_powershell(self):
        found = "/mnt/d/Windows/powershell.exe"
        argv, _ = notify.notify_argv("hi", "Linux", True, lambda n: found, {})
        self.assertEqual(argv[0], found)
        for relative in ("powershell.exe", "./powershell.exe", "bin/powershell.exe"):
            has = lambda n: relative
            with mock.patch.object(notify.os.path, "exists", lambda p: p == WSL_PS):
                argv, _ = notify.notify_argv("hi", "Linux", True, has, {})
            self.assertEqual(argv[0], WSL_PS, relative)
            self.assertIsNone(
                notify.chime_argv("Linux", True, has, lambda p: False), relative)

    def test_linux_prefers_notify_send_with_end_of_options(self):
        argv, _ = notify.notify_argv("-x", "Linux", False, which_all, BUS)
        self.assertEqual(argv, ["notify-send", "--app-name=brain-fog-horn", "--",
                                "brain-fog-horn", "-x"])

    def test_linux_falls_back_to_gdbus_with_escaped_string(self):
        argv, _ = notify.notify_argv("it's \\ ok", "Linux", False, only("gdbus"), BUS)
        self.assertEqual(argv, [
            "gdbus", "call", "--session", "--dest", "org.freedesktop.Notifications",
            "--object-path", "/org/freedesktop/Notifications",
            "--method", "org.freedesktop.Notifications.Notify",
            "brain-fog-horn", "0", "", "brain-fog-horn", "'it\\'s \\\\ ok'",
            "[]", "{}", "10000"])

    def test_no_way_means_none(self):
        self.assertIsNone(notify.notify_argv("x", "Linux", False, lambda n: None, {}))
        self.assertIsNone(notify.notify_argv("x", "Linux", False, which_all, {}))
        self.assertIsNone(notify.notify_argv("x", "Linux", False, only(), BUS))
        self.assertIsNone(notify.notify_argv("x", "Darwin", False, only(), {}))
        self.assertIsNone(notify.notify_argv("x", "Windows", False, which_all, {}))

    def test_chime_never_uses_the_terminal_bell(self):
        self.assertEqual(notify.chime_argv("Darwin", False, which_all, lambda p: True),
                         ["afplay", "/System/Library/Sounds/Glass.aiff"])
        self.assertNotIn("\a", "".join(
            notify.chime_argv("Windows", False, which_all, lambda p: True)))
        self.assertIsNone(notify.chime_argv("Linux", False, lambda n: None, lambda p: False))

    def test_chime_commands_on_windows_and_linux(self):
        self.assertEqual(
            notify.chime_argv("Windows", False, which_all, lambda p: p == WIN_PS),
            [WIN_PS, "-NoProfile", "-NonInteractive", "-Command",
             r"(New-Object Media.SoundPlayer 'C:\Windows\Media\chimes.wav').PlaySync()"])
        self.assertEqual(notify.chime_argv("Linux", False, which_all, lambda p: True),
                         ["canberra-gtk-play", "--id=complete"])
        sound = "/usr/share/sounds/freedesktop/stereo/complete.oga"
        self.assertEqual(notify.chime_argv("Linux", False, only("paplay"), lambda p: True),
                         ["paplay", sound])
        self.assertIsNone(notify.chime_argv("Linux", False, only("paplay"), lambda p: False))


class Running(NoLaunch):
    def setUp(self):
        super().setUp()
        for target, name, value in ((notify.platform, "system", lambda: "Darwin"),
                                    (notify.shutil, "which", which_all),
                                    (notify, "is_wsl", lambda: False)):
            patch = mock.patch.object(target, name, value)
            patch.start()
            self.addCleanup(patch.stop)

    def run_with(self, **kwargs):
        patch = mock.patch.object(notify.subprocess, "run", mock.Mock(**kwargs))
        self.addCleanup(patch.stop)
        return patch.start()

    def test_true_only_on_exit_code_0(self):
        run = self.run_with(return_value=mock.Mock(returncode=0))
        self.assertTrue(notify.notify("hi"))
        self.assertTrue(notify.chime())
        run.return_value.returncode = 1
        self.assertFalse(notify.notify("hi"))
        self.assertFalse(notify.chime())

    def test_a_chime_is_three_short_plays(self):
        run = self.run_with(return_value=mock.Mock(returncode=0))
        self.assertTrue(notify.chime())
        self.assertEqual(run.call_count, 3)
        self.assertEqual(len({str(call.args) for call in run.call_args_list}), 1)

    def test_run_is_quiet_with_a_time_out_and_the_environment(self):
        run = self.run_with(return_value=mock.Mock(returncode=0))
        os.environ.update(ROOT)
        with mock.patch.object(notify.platform, "system", lambda: "Windows"), \
                mock.patch.object(notify.os.path, "exists", lambda p: p == WIN_PS):
            notify.notify("hi")
        kwargs = run.call_args.kwargs
        self.assertEqual(kwargs["env"], dict(os.environ, BFH_NOTE="hi"))
        for stream in ("stdin", "stdout", "stderr"):
            self.assertEqual(kwargs[stream], subprocess.DEVNULL)
        self.assertEqual(kwargs["timeout"], 10)
        self.assertNotIn("shell", kwargs)

    def test_any_error_means_false(self):
        for error in (OSError("gone"), subprocess.TimeoutExpired("x", 10), ValueError("bad")):
            self.run_with(side_effect=error)
            self.assertFalse(notify.notify("hi"))
            self.assertFalse(notify.chime())

    def test_no_way_starts_nothing(self):
        # NoLaunch fails the test if a program is started.
        with mock.patch.object(notify.shutil, "which", lambda n: None):
            self.assertFalse(notify.can_notify())
            self.assertFalse(notify.can_chime())
            self.assertFalse(notify.notify("hi"))
            self.assertFalse(notify.chime())
        self.assertTrue(notify.can_notify())
        self.assertTrue(notify.can_chime())


class Wsl(NoLaunch):
    def test_is_wsl_by_variable_or_kernel_name(self):
        os.environ.pop("WSL_DISTRO_NAME", None)
        with mock.patch.object(notify.platform, "release", lambda: "6.8.0-generic"):
            self.assertFalse(notify.is_wsl())
            os.environ["WSL_DISTRO_NAME"] = "Ubuntu"
            self.assertTrue(notify.is_wsl())
        del os.environ["WSL_DISTRO_NAME"]
        with mock.patch.object(notify.platform, "release",
                               lambda: "5.15.0-Microsoft-standard-WSL2"):
            self.assertTrue(notify.is_wsl())


class Front(NoLaunch):
    """How the pane's window is brought forward. Nothing is started here."""

    def way(self, env, system="Darwin"):
        return notify.front_way(env, system, lambda name: name)

    def test_the_ways(self):
        self.assertEqual(self.way({"TERM_PROGRAM": "Apple_Terminal"}),
                         ("\x1b[1t\x1b[5t", [["open", "-a", "Terminal"]]))
        self.assertEqual(self.way({"TERM_PROGRAM": "iTerm.app"}),
                         ("\x1b]1337;StealFocus\x07", []))
        tmux = {"TMUX": "x", "TMUX_PANE": "%3", "TERM_PROGRAM": "Apple_Terminal"}
        self.assertEqual(self.way(tmux, "Linux"), ("", [
            ["tmux", "select-window", "-t", "%3"],
            ["tmux", "select-pane", "-t", "%3"]]))
        self.assertEqual(
            self.way({"KITTY_LISTEN_ON": "unix:/k", "KITTY_WINDOW_ID": "7"}, "Linux"),
            ("", [["kitty", "@", "--to", "unix:/k", "focus-window",
                   "--match", "id:7"]]))
        self.assertEqual(self.way({"WEZTERM_PANE": "2"}, "Linux"),
                         ("", [["wezterm", "cli", "activate-pane", "--pane-id", "2"]]))

    def test_everywhere_else_the_window_is_left_alone(self):
        for env, system in (({}, "Darwin"), ({}, "Linux"),
                            ({"WT_SESSION": "1"}, "Windows"),
                            ({"WEZTERM_PANE": "2"}, "Windows"),
                            ({"TMUX": "x"}, "Linux"),
                            ({"TERM_PROGRAM": "Apple_Terminal",
                              "SSH_TTY": "/dev/t"}, "Darwin")):
            self.assertIsNone(self.way(env, system), (env, system))

    def test_front_says_if_it_tried_and_never_raises(self):
        written = []
        run = mock.Mock(return_value=mock.Mock(returncode=0))
        way = ("\x1b[5t", [["open", "-a", "Terminal"]])
        with mock.patch.object(notify, "front_way", lambda *a: way), \
                mock.patch.object(notify.subprocess, "run", run):
            self.assertTrue(notify.front(written.append))
            # A failed command may still have moved the window.
            run.return_value.returncode = 1
            self.assertTrue(notify.front(written.append))
            run.side_effect = OSError("gone")
            self.assertTrue(notify.front(written.append))
        self.assertEqual(written[0], "\x1b[5t")
        with mock.patch.object(notify, "front_way", lambda *a: None):
            self.assertFalse(notify.front(written.append))
        with mock.patch.object(notify, "front_way", side_effect=ValueError):
            self.assertFalse(notify.front(written.append))


if __name__ == "__main__":
    unittest.main()
