"""A data folder may hold another program's files with the same names. They are
never written over. Synthetic data only."""

import os
import time
import unittest

from focus_base import Base

SETTINGS = b'{\n  "permissions": {"allow": []},\n  "model": "x"\n}\n'
OTHERS = (SETTINGS, b"// a comment\n{}\n", b"[1, 2]\n")


class ForeignFiles(Base):
    def put(self, name, content):
        self.dir.mkdir(parents=True, exist_ok=True)
        (self.dir / name).write_bytes(content)

    def refused(self, name, content, *command):
        self.put(name, content)
        done = self.fog(*command)
        self.assertEqual((self.dir / name).read_bytes(), content)
        self.assertEqual(done.returncode, 1, done.stdout)
        [line] = done.stderr.splitlines()
        self.assertTrue(line.startswith("Not saved: "), line)
        self.assertIn(name, line)

    def test_settings(self):
        for content in OTHERS:
            for command in (("top3", "--off"), ("top3", "--on"), ("checkin", "--off"),
                            ("checkin", "--minutes", "45")):
                with self.subTest(content=content[:12], command=command):
                    self.refused("settings.json", content, *command)

    def test_the_tools_own_or_an_empty_settings_file_is_written(self):
        for content in (b"", b"{}", b'{"top3": true, "checkin_minutes": "x"}'):
            with self.subTest(content=content):
                self.put("settings.json", content)
                done = self.fog("top3", "--off")
                self.assertEqual(done.returncode, 0, done.stderr)
                self.assertIn(b'"top3": false', (self.dir / "settings.json").read_bytes())

    def test_focus(self):
        for content in (SETTINGS, b"[1, 2]\n"):
            for command in (("tip",), ("checkin", "--minutes", "45")):
                with self.subTest(content=content[:12], command=command):
                    self.refused("focus.json", content, *command)
        # The setting is not half saved.
        self.assertFalse((self.dir / "settings.json").exists())

    def test_focus_hook_stays_quiet_and_leaves_the_file(self):
        self.session(1, 30)
        self.put("focus.json", SETTINGS)
        self.start()
        self.say("hello")
        self.assertEqual((self.dir / "focus.json").read_bytes(), SETTINGS)

    def test_a_damaged_focus_file_is_kept_aside_and_a_new_one_started(self):
        cut = (b'{"tips": 2, "top', b'{"tips": 3, ', b'\xef\xbb\xbf{"top')
        for content in cut:
            self.put("focus.json", content)
            done = self.fog("tip")
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertIn(b'"tips"', (self.dir / "focus.json").read_bytes())
        kept = ("focus.json.damaged", "focus.json.damaged.2", "focus.json.damaged.3")
        for name, content in zip(kept, cut):
            self.assertEqual((self.dir / name).read_bytes(), content)

    def test_a_file_that_never_was_an_object_is_not_renamed(self):
        for content in (b"tips: 2\n", b"\xff\xfe"):
            self.refused("focus.json", content, "tip")
        self.assertFalse((self.dir / "focus.json.damaged").exists())

    def test_a_damaged_focus_file_stays_in_the_folder_of_claude_or_codex(self):
        home = self.root / "home"
        for name in (".claude", ".codex"):
            with self.subTest(folder=name):
                self.dir = home / name
                self.env.update(HOME=str(home), USERPROFILE=str(home),
                                BRAIN_FOG_HORN_DIR=str(self.dir))
                self.refused("focus.json", b'{"top', "tip")
                self.assertEqual(
                    [n for n in os.listdir(self.dir) if "damaged" in n], [])

    def test_a_damaged_settings_file_is_not_renamed(self):
        self.refused("settings.json", b'{"top', "top3", "--off")
        self.assertFalse((self.dir / "settings.json.damaged").exists())

    def shown(self):
        """A fresh board, so that its one item is number 1."""
        self.session(1, 30)
        for name in ("numbers.json", "hidden.json", "not_today.json"):
            if (self.dir / name).exists():
                (self.dir / name).unlink()
        self.assertEqual(self.fog("board").returncode, 0)

    def test_hidden(self):
        for content in (*OTHERS, b'{"name": "x"}'):
            with self.subTest(content=content[:12]):
                self.shown()
                self.refused("hidden.json", content, "board-done", "--", "1")

    def test_not_today(self):
        for content in (*OTHERS, b'{"name": "x"}'):
            with self.subTest(content=content[:12]):
                self.shown()
                self.refused("not_today.json", content, "not-today", "--", "1")

    def test_numbers(self):
        self.session(1, 30)
        for content in (*OTHERS, b'{"1000": "x"}',
                        b'{"1000": {"name": "x"}, "2000": 5}'):
            with self.subTest(content=content[:12]):
                self.put("numbers.json", content)
                self.assertEqual(self.fog("board").returncode, 0)
                self.assertEqual((self.dir / "numbers.json").read_bytes(), content)

    def test_the_tools_own_files_are_still_written(self):
        self.session(1, 30)
        self.session(2, 60)
        self.assertEqual(self.fog("board").returncode, 0)
        for command in (("not-today", "--", "1"), ("not-today", "--", "2"),
                        ("board-done", "--", "1"), ("board-done", "--", "2"),
                        ("tip",), ("tip",)):
            with self.subTest(command=command):
                time.sleep(0.01)
                done = self.fog(*command)
                self.assertEqual(done.returncode, 0, done.stderr)


if __name__ == "__main__":
    unittest.main()
