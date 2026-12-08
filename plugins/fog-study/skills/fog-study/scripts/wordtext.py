"""The text of a Word file, for reading. None of it is saved.

The file is untrusted: what is unpacked from it is limited, and a document
type, which is where entities are defined, is refused.
"""

from __future__ import annotations

import re
import unicodedata
import zipfile
from pathlib import Path
from xml.etree import ElementTree

import outline
import store

PART_CHARS = 20000
XML_MAX = 50 * 1024 * 1024
MEMBER = "word/document.xml"

_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_FALLBACK = ("{http://schemas.openxmlformats.org/markup-compatibility/2006}"
             "Fallback")
# A second copy of text that is also somewhere else in the document.
_COPIES = {_FALLBACK, _W + "moveFrom"}
_SPACES = {_W + "br": " ", _W + "cr": " ", _W + "tab": "\t"}
_HEADING = re.compile(r"Heading([1-9])")


class NotWord(Exception):
    """Not a Word file that can be read safely."""


def _xml(path: Path) -> bytes:
    with zipfile.ZipFile(path) as archive:
        member = archive.getinfo(MEMBER)
        # Only these two unpack no more than is asked for.
        if (member.file_size > XML_MAX or member.compress_type
                not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)):
            raise NotWord
        with archive.open(member) as source:
            content = source.read(XML_MAX + 1)
    # A NUL means UTF-16 or UTF-32, which would hide a DOCTYPE from this test.
    if len(content) > XML_MAX or b"\0" in content or b"<!DOCTYPE" in content:
        raise NotWord
    return content


def _hidden(element: ElementTree.Element) -> bool:
    """A run formatted as Hidden."""
    if element.tag != _W + "r":
        return False
    mark = element.find(f"{_W}rPr/{_W}vanish")
    return mark is not None and mark.get(_W + "val") not in ("0", "false", "off")


def _walk(top: ElementTree.Element, skip: set[str]):
    """The elements under `top` in document order, leaving out whole subtrees."""
    waiting = list(reversed(top))
    while waiting:
        element = waiting.pop()
        if element.tag in skip or _hidden(element):
            continue
        yield element
        waiting.extend(reversed(element))


def _plain(text: str) -> str:
    """No invisible or control characters but tabs, and no line breaks."""
    text = " ".join(text.splitlines())
    return "".join(
        char for char in text
        if char == "\t" or not (outline.invisible(char)
                                or unicodedata.category(char) in ("Cc", "Cs")))


def _paragraph(element: ElementTree.Element) -> str:
    found = []
    # A paragraph inside this one, as in a text box, is listed by itself.
    # The properties hold tab stops, which are not tabs in the text.
    for child in _walk(element, _COPIES | {_W + "p", _W + "pPr"}):
        if child.tag == _W + "t":
            found.append(child.text or "")
        else:
            found.append(_SPACES.get(child.tag, ""))
    text = _plain("".join(found))
    if not text.strip():
        return ""
    style = element.find(f"{_W}pPr/{_W}pStyle")
    name = "" if style is None else style.get(_W + "val", "")
    if name == "Title":
        return f"# {text}"
    heading = _HEADING.fullmatch(name)
    return f"{'#' * int(heading[1])} {text}" if heading else text


def paragraphs(path: Path) -> list[str]:
    store.need_file(path)
    try:
        body = ElementTree.fromstring(_xml(path)).find(_W + "body")
    except OSError:
        raise
    except Exception:  # a damaged file can raise almost anything
        raise NotWord from None
    if body is None:
        raise NotWord
    found = (_paragraph(element) for element in _walk(body, _COPIES)
             if element.tag == _W + "p")
    return [text for text in found if text]


def parts(paras: list[str]) -> list[list[str]]:
    """Whole paragraphs, in runs of at most PART_CHARS characters."""
    found: list[list[str]] = []
    size = 0
    for text in paras:
        if not found or size + len(text) > PART_CHARS:
            found.append([])
            size = 0
        found[-1].append(text)
        size += len(text)
    return found
