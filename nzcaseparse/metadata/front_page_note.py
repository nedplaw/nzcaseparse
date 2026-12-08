"""Builds the coram_note field from a starred note low on page 1."""
from __future__ import annotations

import re

from ..elements import Document
from ..layout import group_lines
from .model import Metadata

_NOTE_AREA_TOP = 0.6  # the note sits below this fraction of the page's height
_NOTE_OPENER = re.compile(r"^\*\s*[A-Z]")
_LINE_GAP_RATIO = 0.9  # a gap over this fraction of the previous line's height ends the note
_FOOTER_DATE_LINE = re.compile(r"\[\d{1,2}\s+\w+\s+\d{4}\]$")


def set_front_page_note(doc: Document, md: Metadata) -> None:
    """Set `coram_note` to the starred note under the panel ("* Chambers J died before this judgment was
    delivered ..."), with the lines that wrap under it. Does nothing when page 1 has no such note.

    Read from the page itself, since the front-matter scan drops the page foot."""
    lines = group_lines(doc.page_elements(1))
    note_top = doc.page(1).height * _NOTE_AREA_TOP
    start = next((i for i, line in enumerate(lines) if line.top > note_top and _NOTE_OPENER.match(line.text)), None)
    if start is None:
        return
    taken = [lines[start]]
    for previous, line in zip(lines[start:], lines[start + 1:]):
        previous_bottom = previous.bbox[3]
        if line.top - previous_bottom > max(previous_bottom - previous.top, 1.0) * _LINE_GAP_RATIO:
            break
        if _FOOTER_DATE_LINE.search(line.text):
            break
        taken.append(line)
    text = re.sub(r"\s+", " ", " ".join(line.text for line in taken)).strip()
    md.set("coram_note", text, taken)
