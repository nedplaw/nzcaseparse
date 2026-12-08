"""Tie each footnote marker to the paragraph and printed line it sits on, and to a character offset in the text."""
from __future__ import annotations

from ..footnote_markers import Marker
from .paragraph_text import normalize_join
from .records import MemberLine, Paragraph

_LINE_TOLERANCE = 6.0  # pt: a marker sits within about a line's height of its body line


def associate_markers(paragraphs: list[Paragraph], markers: list[Marker]) -> None:
    """Set `paragraph` and `char_offset` on each marker whose line is found, and list its id on that paragraph."""
    for marker in markers:
        paragraph, member = _locate(paragraphs, marker)
        if paragraph is None:
            continue
        paragraph.marker_ids.append(marker.id)
        marker.paragraph = paragraph.number
        marker.char_offset = _char_offset(paragraph, member, marker)


def _locate(paragraphs: list[Paragraph], marker: Marker) -> tuple[Paragraph | None, MemberLine | None]:
    """The paragraph and member line on the marker's page whose top is nearest the marker's, if within a line."""
    best: tuple[Paragraph | None, MemberLine | None] = (None, None)
    best_distance = float("inf")
    for paragraph in paragraphs:
        for member in paragraph.members:
            if member.page != marker.page:
                continue
            distance = abs(member.bbox[1] - marker.marker_bbox[1])
            if distance < best_distance:
                best_distance = distance
                best = (paragraph, member)
    return best if best[1] is not None and best_distance <= _LINE_TOLERANCE else (None, None)


def _char_offset(paragraph: Paragraph, member: MemberLine, marker: Marker) -> int:
    """Where the marker falls in `paragraph.text`: after its anchor text on its line, else at the line's end."""
    if marker.anchor_text:
        index = member.text.rfind(marker.anchor_text)
        if index >= 0:
            return _final_offset(paragraph, member.char_start + index + len(marker.anchor_text))
    return _final_offset(paragraph, member.char_start + len(member.text))


def _final_offset(paragraph: Paragraph, raw_offset: int) -> int:
    """Translate an offset in the raw member text to one in the finished text, which dehyphenating and collapsing
    whitespace have shortened: normalise the same prefix the text was built from."""
    return len(normalize_join(paragraph.raw_text()[:raw_offset]).lstrip())
