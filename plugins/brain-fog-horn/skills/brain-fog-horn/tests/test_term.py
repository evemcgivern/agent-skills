"""Drawing and input in the pane. No test opens or touches a real terminal."""

import io
import os
import unittest
from types import SimpleNamespace as Fake
from unittest import mock

import pane_base

import term
from term import Key, Mouse

BANNED = ("\x1b[7m", "\x1b[5m", "\x1b[3", "\x1b[4", "\a", "\x1b[?5h")


def key_record(code, char="\x00", down=True):
    return Fake(EventType=1, KeyEvent=Fake(
        bKeyDown=down, wVirtualKeyCode=code, uChar=Fake(UnicodeChar=char)))


def mouse_record(x, y, buttons, flags):
    return Fake(EventType=2, MouseEvent=Fake(
        dwMousePosition=Fake(X=x, Y=y), dwButtonState=buttons, dwEventFlags=flags))


class Decode(pane_base.NoLaunch):
    def test_arrows_space_enter_and_letters(self):
        events, rest = term.decode("\x1b[A\x1b[B\x1b[C\x1b[D \rq1")
        self.assertEqual(events, [Key("up"), Key("down"), Key("right"), Key("left"),
                                  Key("space"), Key("enter"), Key("q"), Key("1")])
        self.assertEqual(rest, "")

    def test_application_cursor_arrows_and_newline_as_enter(self):
        self.assertEqual(term.decode("\x1bOA\n"), ([Key("up"), Key("enter")], ""))

    def test_lone_escape_waits_as_a_tail(self):
        self.assertEqual(term.decode("\x1b"), ([], "\x1b"))

    def test_escape_followed_by_a_key_is_both(self):
        self.assertEqual(term.decode("\x1bq"), ([Key("esc"), Key("q")], ""))

    def test_unknown_sequences_and_control_characters_are_ignored(self):
        self.assertEqual(term.decode("\x1b[3~\x1b[1;5A\x01\x7fg"), ([Key("g")], ""))

    def test_sgr_mouse_press_drag_release(self):
        events, _ = term.decode("\x1b[<0;10;5M\x1b[<32;11;5M\x1b[<0;11;5m")
        self.assertEqual(events, [Mouse("press", 9, 4), Mouse("drag", 10, 4),
                                  Mouse("release", 10, 4)])

    def test_wheel_and_other_buttons_are_ignored(self):
        self.assertEqual(term.decode("\x1b[<64;1;1M\x1b[<2;1;1M\x1b[<2;1;1m"), ([], ""))

    def test_split_sequence_is_kept_for_the_next_read(self):
        self.assertEqual(term.decode("\x1b[<0;10"), ([], "\x1b[<0;10"))


class WindowsRecords(pane_base.NoLaunch):
    def test_windows_records(self):
        records = [key_record(0x26), key_record(0x51, "q"),
                   mouse_record(9, 4, 1, 0), mouse_record(10, 4, 1, 1),
                   mouse_record(10, 4, 0, 0)]
        self.assertEqual([term.translate_win(r) for r in records],
                         [Key("up"), Key("q"), Mouse("press", 9, 4),
                          Mouse("drag", 10, 4), Mouse("release", 10, 4)])

    def test_named_keys(self):
        codes = [0x25, 0x27, 0x28, 0x1B, 0x20, 0x0D]
        self.assertEqual([term.translate_win(key_record(c)).name for c in codes],
                         ["left", "right", "down", "esc", "space", "enter"])

    def test_ignored_records(self):
        for record in (key_record(0x51, "q", down=False), key_record(0x10),
                       mouse_record(1, 1, 0, 1), mouse_record(1, 1, 2, 0),
                       mouse_record(1, 1, 0, 4), Fake(EventType=4)):
            self.assertIsNone(term.translate_win(record))


class Drawing(pane_base.NoLaunch):
    def setUp(self):
        super().setUp()
        self.out = []
        self.screen = term.Screen(self.out.append)

    def test_screen_writes_only_changed_rows_and_no_colour_or_flash_codes(self):
        self.screen.draw(["a", "b"], 10, 2)
        self.out.clear()
        self.screen.draw(["a", "c"], 10, 2)
        self.assertEqual(len(self.out), 1)
        self.assertIn("\x1b[2;1H", self.out[0])
        self.assertNotIn("a", self.out[0])
        for banned in BANNED:
            self.assertNotIn(banned, "".join(self.out))

    def test_nothing_changed_writes_nothing(self):
        self.screen.draw(["a"], 10, 2)
        self.out.clear()
        self.screen.draw(["a"], 10, 2)
        self.assertEqual(self.out, [])

    def test_size_change_redraws_everything(self):
        self.screen.draw(["a", "b"], 10, 2)
        self.out.clear()
        self.screen.draw(["a", "b"], 12, 2)
        for part in ("\x1b[2J", "a", "b"):
            self.assertIn(part, self.out[0])

    def test_a_removed_line_is_cleared(self):
        self.screen.draw(["a", "b"], 10, 2)
        self.out.clear()
        self.screen.draw(["a"], 10, 2)
        self.assertEqual(self.out, ["\x1b[2;1H\x1b[2K"])

    def test_long_lines_are_cut_and_extra_rows_dropped(self):
        self.screen.draw(["abcdefgh", "two", "three"], 5, 2)
        self.assertIn("abcde", self.out[0])
        self.assertNotIn("abcdef", self.out[0])
        self.assertNotIn("three", self.out[0])

    def test_wide_characters_count_as_two_columns(self):
        self.screen.draw(["日本語"], 5, 1)
        self.assertIn("日本", self.out[0])
        self.assertNotIn("語", self.out[0])

    def test_control_characters_in_text_never_reach_the_terminal(self):
        self.screen.draw(["a\x1b[31mred\a\r\n\x9bz\tend"], 40, 1)
        for banned in BANNED + ("\r", "\n", "\t", "\x9b"):
            self.assertNotIn(banned, self.out[0])
        self.assertIn("end", self.out[0])

    def test_bold_is_the_only_style(self):
        self.screen.draw(["a", "b"], 10, 2, bold={1})
        self.assertIn("\x1b[1mb\x1b[22m", self.out[0])
        self.assertNotIn("\x1b[1ma", self.out[0])
        self.out.clear()
        self.screen.draw(["a", "b"], 10, 2)
        self.assertEqual(self.out, ["\x1b[2;1H\x1b[2Kb"])


@unittest.skipIf(os.name == "nt", "needs termios")
class PosixTerminal(pane_base.NoLaunch):
    def setUp(self):
        super().setUp()
        reader, self.keys = os.pipe()
        self.addCleanup(os.close, reader)
        self.addCleanup(os.close, self.keys)
        self.out = io.StringIO()
        self.calls = []
        for target, value in (
                ("term.WINDOWS", False),
                ("sys.stdin", Fake(fileno=lambda: reader)),
                ("sys.stdout", self.out),
                ("termios.tcgetattr", lambda fd: "saved"),
                ("termios.tcsetattr", lambda fd, when, mode: self.calls.append(mode)),
                ("tty.setcbreak", lambda fd: self.calls.append("cbreak"))):
            patch = mock.patch(target, value)
            patch.start()
            self.addCleanup(patch.stop)

    def test_enter_and_leave_put_the_mode_back(self):
        with term.Terminal():
            self.assertEqual((self.calls, self.out.getvalue()), (["cbreak"], term.ENTER))
        self.assertEqual(self.calls, ["cbreak", "saved"])
        self.assertEqual(self.out.getvalue(), term.ENTER + term.LEAVE)

    def test_mode_is_put_back_after_an_exception(self):
        with self.assertRaises(KeyboardInterrupt):
            with term.Terminal():
                raise KeyboardInterrupt
        self.assertEqual(self.calls[-1], "saved")
        self.assertTrue(self.out.getvalue().endswith(term.LEAVE))

    def test_mode_is_put_back_when_the_window_is_gone(self):
        with term.Terminal():
            self.out.close()
        self.assertEqual(self.calls[-1], "saved")

    def test_read_returns_events_and_keeps_a_split_sequence(self):
        with term.Terminal() as pane:
            self.assertEqual(pane.read(0), [])
            os.write(self.keys, b"q\x1b[<0;10")
            self.assertEqual(pane.read(1), [Key("q")])
            os.write(self.keys, b";5M")
            self.assertEqual(pane.read(1), [Mouse("press", 9, 4)])

    def test_read_keeps_a_split_utf8_character(self):
        with term.Terminal() as pane:
            os.write(self.keys, b"\xc3")
            self.assertEqual(pane.read(1), [])
            os.write(self.keys, b"\xa9")
            self.assertEqual(pane.read(1), [Key("é")])

    def test_lone_escape_becomes_the_escape_key(self):
        with term.Terminal() as pane:
            os.write(self.keys, b"\x1b")
            self.assertEqual(pane.read(1), [Key("esc")])
            self.assertEqual(pane.read(0), [])

    def test_a_closed_input_waits_instead_of_spinning(self):
        with term.Terminal() as pane, mock.patch("os.read", return_value=b""), \
                mock.patch("time.sleep") as sleep:
            os.write(self.keys, b"x")
            self.assertEqual(pane.read(0.5), [])
        sleep.assert_called_once_with(0.5)

    def test_size_and_write(self):
        self.out.fileno = lambda: 1
        with mock.patch("os.get_terminal_size", return_value=os.terminal_size((48, 20))):
            with term.Terminal() as pane:
                self.assertEqual(pane.size(), (48, 20))
                pane.write("hello")
        self.assertIn("hello", self.out.getvalue())


class FakeKernel32:
    """The five console calls, over made-up modes and input records."""

    def __init__(self):
        self.modes = {-10: 0x0047, -11: 0x0003}  # quick edit, line, echo on input
        self.records = []

    def GetStdHandle(self, which):
        return which

    def GetConsoleMode(self, handle, mode):
        mode._obj.value = self.modes[handle]
        return 1

    def SetConsoleMode(self, handle, mode):
        self.modes[handle] = mode
        return 1

    def GetNumberOfConsoleInputEvents(self, handle, count):
        count._obj.value = len(self.records)
        return 1

    def ReadConsoleInputW(self, handle, buffer, length, read):
        taken, self.records = self.records[:length], self.records[length:]
        for index, fill in enumerate(taken):
            fill(buffer[index])
        read._obj.value = len(taken)
        return 1


def press_q(record):
    record.EventType = 1
    record.KeyEvent.bKeyDown = 1
    record.KeyEvent.wVirtualKeyCode = 0x51
    record.KeyEvent.uChar.UnicodeChar = "q"


def click(record):
    record.EventType = 2
    record.MouseEvent.dwMousePosition.X = 3
    record.MouseEvent.dwMousePosition.Y = 2
    record.MouseEvent.dwButtonState = 1


class WindowsTerminal(pane_base.NoLaunch):
    def setUp(self):
        super().setUp()
        self.kernel32 = FakeKernel32()
        self.out = io.StringIO()
        for target, value in (("term.WINDOWS", True),
                              ("term._kernel32", lambda: self.kernel32),
                              ("sys.stdout", self.out)):
            patch = mock.patch(target, value)
            patch.start()
            self.addCleanup(patch.stop)

    def test_modes_are_set_and_put_back(self):
        with self.assertRaises(KeyboardInterrupt):
            with term.Terminal():
                # quick edit, line and echo off; mouse and extended flags on
                self.assertEqual(self.kernel32.modes, {-10: 0x0091, -11: 0x0007})
                raise KeyboardInterrupt
        # extended flags must be sent, or Windows leaves quick edit off
        self.assertEqual(self.kernel32.modes, {-10: 0x00C7, -11: 0x0003})
        self.assertEqual(self.out.getvalue(), term.ENTER + term.LEAVE)

    def test_read_translates_console_records(self):
        with term.Terminal() as pane:
            self.assertEqual(pane.read(0), [])
            self.kernel32.records = [press_q, click]
            self.assertEqual(pane.read(1), [Key("q"), Mouse("press", 3, 2)])


if __name__ == "__main__":
    unittest.main()
