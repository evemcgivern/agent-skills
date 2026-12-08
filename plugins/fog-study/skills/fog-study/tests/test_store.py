from __future__ import annotations

import os
import time
import unittest
from pathlib import Path
from unittest import mock

from study_base import Base

import store

KEY = "0" * 16


class Names(Base):
    def test_data_folder_follows_brain_fog_horn(self):
        self.assertEqual(store.data_dir(), self.dir)
        del os.environ["BRAIN_FOG_HORN_DIR"]
        self.assertEqual(store.data_dir(create=False), Path.home() / "brain-fog-horn")

    def test_keys_differ_for_path_and_title_and_ignore_title_case(self):
        self.assertRegex(store.doc_key(path=Path("/a")), r"^[0-9a-f]{16}$")
        self.assertEqual(store.doc_key(title="Notes "), store.doc_key(title="notes"))
        self.assertNotEqual(store.doc_key(path=Path("notes")),
                            store.doc_key(title="notes"))

    def test_resolve_is_against_the_current_folder(self):
        before = os.getcwd()
        self.addCleanup(os.chdir, before)
        os.chdir(self.dir)
        self.assertEqual(store.resolve("a.pdf"), self.dir.resolve() / "a.pdf")
        self.assertEqual(store.resolve("~/a.pdf"), (Path.home() / "a.pdf").resolve())


class Fingerprints(Base):
    def test_fingerprint_changes_with_the_bytes(self):
        path = self.dir / "doc.pdf"
        path.write_bytes(b"abc")
        self.assertEqual(
            store.fingerprint(path), "sha256:ba7816bf8f01cfea414140de5dae2223"
            "b00361a396177a9cb410ff61f20015ad")
        first = store.fingerprint(path)
        path.write_bytes(b"abd")
        self.assertNotEqual(store.fingerprint(path), first)

    def test_a_file_longer_than_one_chunk_is_read_to_the_end(self):
        path = self.dir / "doc.pdf"
        path.write_bytes(b"abcdefg")
        whole = store.fingerprint(path)
        with mock.patch.object(store, "CHUNK", 3):
            self.assertEqual(store.fingerprint(path), whole)

    @unittest.skipUnless(hasattr(os, "mkfifo"), "no named pipes here")
    def test_fifo_folder_and_missing_are_refused_without_reading(self):
        fifo = self.dir / "pipe"
        os.mkfifo(fifo)
        with mock.patch("builtins.open", side_effect=AssertionError("opened")):
            for path, error in ((fifo, store.NotAFile), (self.dir, store.NotAFile),
                                (self.dir / "nope.pdf", store.NotFound)):
                with self.assertRaises(error):
                    store.fingerprint(path)


class Files(Base):
    def test_write_then_read_and_only_study_names_are_used(self):
        path = store.doc_file(KEY)
        self.assertEqual(path, self.dir / f"study-{KEY}.json")
        self.assertIsNone(store.read(path))
        store.write(path, {"format": 1, "x": 1})
        self.assertEqual(store.read(path), {"format": 1, "x": 1})
        self.assertEqual(self.doc_json(KEY), {"format": 1, "x": 1})
        self.assertTrue(all(p.name.startswith(("study-", ".study-"))
                            for p in self.dir.iterdir()))
        self.assertEqual([p.name for p in self.dir.iterdir()], [path.name])

    @unittest.skipUnless(hasattr(os, "symlink") and os.name != "nt", "no symlinks")
    def test_a_dangling_link_is_not_a_missing_file(self):
        path = store.doc_file(KEY)
        path.symlink_to(self.dir / "gone")
        with self.assertRaises(store.NotSaved):
            store.read(path)
        with self.assertRaises(store.NotSaved):
            store.write(path, {"format": 1})
        self.assertTrue(path.is_symlink())

    def test_data_without_our_format_is_not_written(self):
        path = store.doc_file(KEY)
        for data in ({}, {"format": 2}, {"format": True}, {"format": "1"}):
            with self.assertRaises(store.NotSaved):
                store.write(path, data)
        self.assertEqual(list(self.dir.iterdir()), [])

    @unittest.skipUnless(hasattr(os, "mkfifo"), "no named pipes here")
    def test_read_refuses_a_pipe_and_a_folder_without_opening_them(self):
        pipe, folder = store.doc_file(KEY), store.doc_file("a" * 16)
        os.mkfifo(pipe)
        folder.mkdir()
        opened = AssertionError("opened")
        with mock.patch("builtins.open", side_effect=opened), \
                mock.patch("io.open", side_effect=opened), \
                mock.patch.object(Path, "read_bytes", side_effect=opened):
            for path in (pipe, folder):
                with self.assertRaises(store.NotSaved):
                    store.read(path)

    def test_write_makes_the_data_folder(self):
        os.environ["BRAIN_FOG_HORN_DIR"] = str(self.dir / "new")
        path = store.doc_file(KEY)
        store.write(path, {"format": 1})
        self.assertEqual(store.read(path), {"format": 1})

    def test_foreign_file_is_never_written_over(self):
        path = store.doc_file(KEY)
        for content in (b"", b"{", b"[1]", b'{"format": 9}', b'{"format": true}',
                        b"\xff"):
            path.write_bytes(content)
            with self.assertRaises(store.NotSaved):
                store.read(path)
            with self.assertRaises(store.NotSaved) as caught:
                store.write(path, {"format": 1})
            self.assertRegex(str(caught.exception),
                             rf"^Not saved \(.+\): study-{KEY}\.json$")
            self.assertEqual(path.read_bytes(), content)
            self.assertEqual([p.name for p in self.dir.iterdir()], [path.name])

    def test_a_failed_replace_leaves_the_file_and_no_temp(self):
        path = store.doc_file(KEY)
        store.write(path, {"format": 1, "x": 1})
        with mock.patch("os.replace", side_effect=PermissionError("no")):
            with self.assertRaises(store.NotSaved):
                store.write(path, {"format": 1, "x": 2})
        self.assertEqual(store.read(path), {"format": 1, "x": 1})
        self.assertEqual([p.name for p in self.dir.iterdir()], [path.name])

    def test_a_stale_lock_is_broken_and_a_fresh_one_waits(self):
        path = store.doc_file(KEY)
        lock = path.with_name(path.name + ".lock")
        lock.write_text("")
        with mock.patch.object(store, "LOCK_WAIT_S", 0.2):
            started = time.monotonic()
            with self.assertRaises(store.NotSaved):
                store.write(path, {"format": 1})
            self.assertGreaterEqual(time.monotonic() - started, 0.2)
        self.assertTrue(lock.exists())
        self.assertFalse(path.exists())
        old = time.time() - store.LOCK_STALE_S - 1
        os.utime(lock, (old, old))
        store.write(path, {"format": 1})
        self.assertEqual(store.read(path), {"format": 1})
        self.assertFalse(lock.exists())

    def test_remove_says_whether_there_was_a_file(self):
        path = store.doc_file(KEY)
        store.write(path, {"format": 1})
        self.assertTrue(store.remove(path))
        self.assertFalse(path.exists())
        self.assertFalse(store.remove(path))

    def test_all_docs_lists_only_readable_document_files(self):
        store.write(store.doc_file("b" * 16), {"format": 1, "n": 2})
        store.write(store.doc_file("a" * 16), {"format": 1, "n": 1})
        store.write(self.dir / store.SITTING, {"format": 1})
        store.doc_file("c" * 16).write_bytes(b"{")
        (self.dir / "ideas.md").write_text("# Ideas\n")
        self.assertEqual(store.all_docs(), [("a" * 16, {"format": 1, "n": 1}),
                                            ("b" * 16, {"format": 1, "n": 2})])

    def test_all_docs_does_not_make_the_data_folder(self):
        os.environ["BRAIN_FOG_HORN_DIR"] = str(self.dir / "new")
        self.assertEqual(store.all_docs(), [])
        self.assertFalse((self.dir / "new").exists())


if __name__ == "__main__":
    unittest.main()
