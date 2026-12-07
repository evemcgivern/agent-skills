"""Tiny steps: one "good enough" line and one step, in their own file.
Synthetic data only."""

import json
import unittest

import pane_base

import runs
import tiny

OPEN = {"good_enough": "one page, no polish", "step": "open the doc"}


class Tiny(pane_base.NoLaunch):
    def start(self):
        return self.fog("tiny", "--good-enough", OPEN["good_enough"], "--", OPEN["step"])

    def held(self):
        return json.loads((self.dir / "tiny.json").read_text(encoding="utf-8"))

    def printed(self, done):
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        return done.stdout.splitlines()

    def test_start_next_end_and_the_file_holds_only_two_lines(self):
        self.assertEqual(self.printed(self.start()),
                         ["Good enough: one page, no polish", "Step: open the doc"])
        self.assertEqual(self.held(), OPEN)
        done = self.fog("tiny", "--next", "--", "write the first line")
        self.assertEqual(self.printed(done), ["Good enough: one page, no polish",
                                              "Step: write the first line"])
        self.assertEqual(self.held(), dict(OPEN, step="write the first line"))
        done = self.fog("tiny", "--end")
        self.assertEqual(done.stdout.strip(), "Tiny steps ended.")
        self.assertFalse((self.dir / "tiny.json").exists())

    def test_show(self):
        self.assertEqual(self.printed(self.fog("tiny")), ["No tiny steps are open."])
        self.assertFalse(self.dir.exists())
        self.assertFalse(tiny.exists())
        self.assertIsNone(tiny.read())
        self.start()
        self.assertEqual(self.printed(self.fog("tiny")),
                         ["Good enough: one page, no polish", "Step: open the doc"])
        self.assertTrue(tiny.exists())
        self.assertEqual(tiny.read(), OPEN)

    def test_start_while_open_asks_and_replace_replaces(self):
        self.start()
        done = self.fog("tiny", "--good-enough", "a rough list", "--", "get a pen")
        self.assertEqual(self.printed(done), [
            "Tiny steps are open for: one page, no polish. Replace them, or keep them?"])
        self.assertEqual(self.held(), OPEN)
        done = self.fog("tiny", "--replace", "--good-enough", "a rough list",
                        "--", "get a pen")
        self.assertEqual(self.printed(done),
                         ["Good enough: a rough list", "Step: get a pen"])
        self.assertEqual(self.held(), {"good_enough": "a rough list", "step": "get a pen"})

    def test_next_with_none_open_is_refused(self):
        done = self.fog("tiny", "--next", "--", "write the first line")
        self.assertEqual((done.returncode, done.stdout), (1, ""))
        self.assertEqual(done.stderr.strip(),
                         "Not saved: no tiny steps are open: write the first line")
        self.assertFalse((self.dir / "tiny.json").exists())

    def test_end_with_none_open(self):
        self.assertEqual(self.printed(self.fog("tiny", "--end")),
                         ["No tiny steps are open."])

    def test_tiny_opens_no_pane_and_ignores_focus_runs(self):
        self.start()
        self.fog("tiny", "--next", "--", "write the first line")
        self.assertEqual(list(self.dir.glob("pane-*")), [])
        pane = runs.create("focus", minutes=5, then="the report")
        runs.remove(pane.id)
        self.assertEqual(self.held()["step"], "write the first line")
        self.assertFalse((self.dir / "focus.json").exists())

    def test_text_is_one_line(self):
        self.fog("tiny", "--good-enough", "one page\nno polish", "--", "open\r\nthe doc")
        self.assertEqual(self.held(), {"good_enough": "one page no polish",
                                       "step": "open the doc"})
        self.fog("tiny", "--next", "--", "write\na line")
        self.assertEqual(self.held()["step"], "write a line")

    def test_empty_text_and_bad_usage_save_nothing(self):
        for args, code in ((("--good-enough", " ", "--", "a step"), 1),
                           (("--good-enough", "done"), 1),
                           (("--", "a step"), 2),
                           (("--next", "--end"), 2),
                           (("--end", "--", "a step"), 2),
                           (("--next", "--replace", "--", "a step"), 2)):
            with self.subTest(args=args):
                done = self.fog("tiny", *args)
                self.assertEqual(done.returncode, code, done.stderr)
                self.assertFalse((self.dir / "tiny.json").exists())

    def test_another_programs_file_is_left_as_it_is(self):
        self.dir.mkdir(parents=True)
        for content in (b'{"model": "x"}\n', b"[1, 2]\n"):
            for args in (("--good-enough", "done", "--", "a step"),
                         ("--replace", "--good-enough", "done", "--", "a step"),
                         ("--next", "--", "a step"), ("--end",)):
                with self.subTest(content=content, args=args):
                    (self.dir / "tiny.json").write_bytes(content)
                    done = self.fog("tiny", *args)
                    self.assertEqual(done.returncode, 1, done.stdout)
                    self.assertIn("tiny.json", done.stderr)
                    self.assertEqual((self.dir / "tiny.json").read_bytes(), content)
        self.assertFalse(tiny.exists())


if __name__ == "__main__":
    unittest.main()
