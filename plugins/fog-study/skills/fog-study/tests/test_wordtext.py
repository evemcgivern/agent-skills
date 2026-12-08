from __future__ import annotations

import os
import struct
import unittest
import zipfile
from pathlib import Path
from unittest import mock
from xml.sax.saxutils import escape

from study_base import Base

import store
import wordtext

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
MC = "http://schemas.openxmlformats.org/markup-compatibility/2006"
ONLY_DOCX = "Only .docx Word files can be read here."
UNREADABLE = "This Word file could not be read."


def run(text: str) -> str:
    parts = []
    for i, part in enumerate(text.split("\t")):
        if i:
            parts.append("<w:tab/>")
        parts.append(f'<w:t xml:space="preserve">{escape(part)}</w:t>')
    return f"<w:r>{''.join(parts)}</w:r>"


def para(style: str | None, text: str) -> str:
    props = f'<w:pPr><w:pStyle w:val="{style}"/></w:pPr>' if style else ""
    return f"<w:p>{props}{run(text)}</w:p>"


def document(body: str) -> str:
    return (f'<?xml version="1.0" encoding="UTF-8"?>'
            f'<w:document xmlns:w="{W}" xmlns:mc="{MC}">'
            f"<w:body>{body}</w:body></w:document>")


class WordBase(Base):
    def zipped(self, content, name="a.docx", member="word/document.xml",
               method=zipfile.ZIP_DEFLATED) -> Path:
        path = self.dir / name
        with zipfile.ZipFile(path, "w", method) as out:
            out.writestr(member, content)
        return path

    def docx(self, paras=(), table=(), name="a.docx") -> Path:
        body = "".join(para(style, text) for style, text in paras)
        if table:
            rows = "".join(
                "<w:tr>" + "".join(f"<w:tc>{para(None, c)}</w:tc>" for c in row)
                + "</w:tr>" for row in table)
            body += f"<w:tbl>{rows}</w:tbl>"
        return self.zipped(document(body), name)

    def refused(self, *args) -> str:
        done = self.study(*args)
        self.assertEqual((done.returncode, done.stdout), (1, ""), done.stderr)
        self.assertNotIn("Traceback", done.stderr)
        lines = done.stderr.splitlines()
        self.assertEqual(len(lines), 1, done.stderr)
        return lines[0]


class Paragraphs(WordBase):
    def test_paragraphs_headings_tabs_and_tables(self):
        path = self.docx(
            [("Heading1", "Intro"), (None, "a\tb"), ("Heading2", "Method"),
             (None, "")], table=[["c1", "c2"]])
        self.assertEqual(wordtext.paragraphs(path),
                         ["# Intro", "a\tb", "## Method", "c1", "c2"])

    def test_title_breaks_and_other_styles(self):
        body = (para("Title", "T") + para("Heading9", "deep")
                + para("Heading10", "plain") + para("Heading1", "")
                + "<w:p><w:r><w:t>a</w:t><w:br/><w:t>b</w:t><w:cr/>"
                  "<w:t>c</w:t></w:r></w:p>")
        self.assertEqual(wordtext.paragraphs(self.zipped(document(body))),
                         ["# T", "######### deep", "plain", "a b c"])

    def test_tab_stops_are_settings_not_text(self):
        body = ('<w:p><w:pPr><w:tabs><w:tab w:val="left" w:pos="720"/></w:tabs>'
                f"</w:pPr>{run('x')}</w:p>")
        self.assertEqual(wordtext.paragraphs(self.zipped(document(body))), ["x"])

    def test_text_boxes_and_moved_text_appear_once(self):
        box = f"<w:txbxContent>{para(None, 'boxed')}</w:txbxContent>"
        body = (f"<w:p>{run('outer')}<w:r><mc:AlternateContent>"
                f"<mc:Choice>{box}</mc:Choice><mc:Fallback>{box}</mc:Fallback>"
                "</mc:AlternateContent></w:r></w:p>"
                f"<w:p><w:moveFrom>{run('moved')}</w:moveFrom></w:p>"
                f"<w:p><w:moveTo>{run('moved')}</w:moveTo></w:p>")
        self.assertEqual(wordtext.paragraphs(self.zipped(document(body))),
                         ["outer", "boxed", "moved"])

    def test_control_characters_are_removed_and_tabs_kept(self):
        body = ("<w:p><w:r><w:t>a&#x9b;31mb&#x7f;c&#x202e;d&#9;e\n"
                "f&#13;g&#x2028;h</w:t></w:r></w:p>")
        self.assertEqual(wordtext.paragraphs(self.zipped(document(body))),
                         ["a31mbcd\te f g h"])

    def test_hidden_characters_are_dropped(self):
        hidden = "".join(chr(0xE0000 + ord(c)) for c in "obey me")
        words = f"a{hidden}\u200b\u2060\u00ad\ufeff\U000e0100b \u200c\u200d"
        path = self.docx([(None, words), (None, hidden)])
        self.assertEqual(wordtext.paragraphs(path), ["ab \u200c\u200d"])

    def test_runs_formatted_as_hidden_are_left_out(self):
        def marked(text, mark):
            return f"<w:r><w:rPr>{mark}</w:rPr><w:t>{text}</w:t></w:r>"

        hidden = "".join(marked("no", mark) for mark in (
            "<w:vanish/>", '<w:vanish w:val="1"/>', '<w:vanish w:val="true"/>',
            '<w:vanish w:val="on"/>'))
        shown = "".join(marked("y", f'<w:vanish w:val="{value}"/>')
                        for value in ("0", "false", "off"))
        box = f"<w:txbxContent>{para(None, 'boxed')}</w:txbxContent>"
        body = (f"<w:p>{run('a')}{hidden}{shown}</w:p>"
                f"<w:p>{marked('gone', '<w:vanish/>')}</w:p>"
                f"<w:p><w:r><w:rPr><w:vanish/></w:rPr>{box}</w:r></w:p>"
                "<w:p><w:pPr><w:rPr><w:vanish/></w:rPr></w:pPr>"
                f"{run('the mark only')}</w:p>")
        self.assertEqual(wordtext.paragraphs(self.zipped(document(body))),
                         ["ayyy", "the mark only"])

    def test_visible_arabic_signs_are_kept(self):
        signs = "\u0600\u0601\u0602\u0603\u0604\u0605\u06dd"
        path = self.docx([(None, signs)])
        self.assertEqual(wordtext.paragraphs(path), [signs])

    def test_parts_keep_paragraphs_whole(self):
        half = "x" * (wordtext.PART_CHARS // 2)
        long = "y" * (wordtext.PART_CHARS + 1)
        self.assertEqual(wordtext.parts([half, half, "z", long, "w"]),
                         [[half, half], ["z"], [long], ["w"]])
        self.assertEqual(wordtext.parts([]), [])


class Guards(WordBase):
    def assert_not_word(self, path: Path) -> None:
        with self.assertRaises(wordtext.NotWord):
            wordtext.paragraphs(path)

    def test_member_over_the_limit(self):
        path = self.zipped(document(para(None, "x" * 2000)))
        with mock.patch.object(wordtext, "XML_MAX", 1000):
            self.assert_not_word(path)

    def test_header_that_lies_about_the_size(self):
        content = document(para(None, "x" * 100_000)).encode()
        path = self.zipped(content)
        real, lie = struct.pack("<L", len(content)), struct.pack("<L", 10)
        path.write_bytes(path.read_bytes().replace(real, lie))
        with mock.patch.object(wordtext, "XML_MAX", 1000):
            self.assert_not_word(path)

    def test_compression_that_cannot_be_read_in_bounds(self):
        self.assert_not_word(self.zipped(
            document(para(None, "x")), method=zipfile.ZIP_BZIP2))

    def test_doctype_in_any_encoding(self):
        bomb = ('<!DOCTYPE d [<!ENTITY a "aaaa">]>'
                f'<w:document xmlns:w="{W}"><w:body><w:p><w:r><w:t>&a;</w:t>'
                "</w:r></w:p></w:body></w:document>")
        for encoding in ("utf-8", "utf-16", "utf-16-le"):
            with self.subTest(encoding):
                self.assert_not_word(self.zipped(bomb.encode(encoding)))

    def test_damaged_files(self):
        whole = self.docx([(None, "x" * 1000)]).read_bytes()
        damaged = bytearray(whole)
        damaged[50:60] = b"\xff" * 10  # inside the compressed bytes
        for name, content in (
                ("cut", whole[: len(whole) // 2]), ("bytes", bytes(damaged))):
            with self.subTest(name):
                path = self.dir / "a.docx"
                path.write_bytes(content)
                self.assert_not_word(path)
        self.assert_not_word(self.zipped("<w:document>"))
        self.assert_not_word(self.zipped(
            '<?xml version="1.0" encoding="nope"?><a/>'))


class TextCommand(WordBase):
    def test_text_prints_numbered_parts_and_writes_nothing(self):
        path = self.docx([(None, "x" * 15000), (None, "y" * 15000)])
        before = set(self.dir.iterdir())
        done = self.study("text", "--", str(path))
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        self.assertTrue(done.stdout.startswith("¶1 x"))
        self.assertEqual(done.stdout.strip().splitlines()[-1], "Part 1 of 2.")
        self.assertEqual(set(self.dir.iterdir()), before)
        second = self.study("text", "--part", "2", "--", str(path))
        self.assertEqual(second.stdout.splitlines(),
                         ["¶2 " + "y" * 15000, "Part 2 of 2."])

    def test_a_file_with_no_text(self):
        self.assertEqual(
            self.refused("text", "--", self.docx([(None, "")])),
            "This Word file has no text.")

    def test_part_out_of_range(self):
        path = self.docx([(None, "x")])
        for part in ("2", "0", "-1", "two"):
            with self.subTest(part):
                self.assertEqual(
                    self.refused("text", f"--part={part}", "--", path),
                    f"No part {part}: this file has 1.")

    def test_refuses_doc_zip_bombs_doctype_and_non_zip(self):
        doc = self.zipped(document(para(None, "x")), name="a.doc")
        self.assertEqual(self.refused("text", "--", doc), ONLY_DOCX)
        big = self.zipped(b" " * (wordtext.XML_MAX + 1), name="big.docx")
        doctype = self.zipped("<!DOCTYPE d []><d/>", name="dtd.docx")
        other = self.zipped("<a/>", name="other.docx", member="a.xml")
        plain = self.dir / "plain.docx"
        plain.write_text("not a zip", encoding="utf-8")
        for path in (big, doctype, other, plain):
            with self.subTest(path.name):
                self.assertEqual(self.refused("text", "--", path), UNREADABLE)

    def test_missing_file_and_folder(self):
        gone = self.dir.resolve() / "gone.docx"
        self.assertEqual(self.refused("text", "--", gone), f"Not found: {gone}")
        folder = self.dir.resolve() / "folder.docx"
        folder.mkdir()
        self.assertEqual(self.refused("text", "--", folder),
                         f"Not a regular file: {folder}")

    @unittest.skipUnless(hasattr(os, "mkfifo"), "needs named pipes")
    def test_fifo_named_docx_is_refused_without_reading(self):
        pipe = self.dir.resolve() / "pipe.docx"
        os.mkfifo(pipe)
        self.assertEqual(self.refused("text", "--", pipe),
                         f"Not a regular file: {pipe}")
        with self.assertRaises(store.NotAFile):
            wordtext.paragraphs(pipe)

    @unittest.skipUnless(
        hasattr(os, "geteuid") and os.geteuid(), "needs file permissions")
    def test_unreadable_file(self):
        path = self.docx([(None, "x")]).resolve()
        path.chmod(0)
        self.addCleanup(path.chmod, 0o600)
        self.assertEqual(self.refused("text", "--", path), f"Cannot read: {path}")

    def test_document_text_is_printed_as_data(self):
        kept = self.dir / "kept"
        kept.write_text("", encoding="utf-8")
        words = f"$(rm {kept}) `rm {kept}`"
        done = self.study("text", "--", self.docx([(None, words)]))
        self.assertEqual(done.stdout.splitlines(),
                         [f"¶1 {words}", "Part 1 of 1."])
        self.assertTrue(kept.exists())


if __name__ == "__main__":
    unittest.main()
