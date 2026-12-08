"""Builds the matter field: the "IN THE MATTER OF ..." clause of a Supreme Court application the party parser did not take."""
from __future__ import annotations

import re

from ..layout import Line
from .labels import LABEL
from .model import Metadata
from .parties import MATTER_CLAUSE
from .roles import ROLE

_KEYWORD_LINE = re.compile(r"(?:AND|BETWEEN)", re.I)
_MAX_GAP_RATIO = 0.9  # a gap of more than this fraction of the previous line's height is a blank line


def set_matter(md: Metadata, lines: list[Line], party_lines: list[Line]) -> None:
    """Set `matter` to the text of an "IN THE MATTER OF ..." clause that the party parser left out.

    Only the Supreme Court is read: the High Court keeps this clause elsewhere. The clause runs from its
    opening line down to the next label, role, lone AND or BETWEEN line, a line the party parser took, a page
    break or a blank line. It is left out when the parties already hold its text as a party's name."""
    court = md.fields.get("court")
    if court is None or "SUPREME COURT" not in str(court.value).upper():
        return
    owned = {id(line) for line in party_lines}
    start = next((i for i, line in enumerate(lines) if id(line) not in owned and MATTER_CLAUSE.match(line.text)), None)
    if start is None:
        return
    taken = _clause_lines(lines, start, owned)
    text = re.sub(r"\s+", " ", " ".join(line.text for line in taken)).strip()
    if not _held_as_party_name(md, text):
        md.set("matter", text, taken)


def _clause_lines(lines: list[Line], start: int, owned: set[int]) -> list[Line]:
    taken = [lines[start]]
    for previous, line in zip(lines[start:], lines[start + 1:]):
        if id(line) in owned or _ends_clause(previous, line):
            break
        taken.append(line)
    return taken


def _ends_clause(previous: Line, line: Line) -> bool:
    previous_bottom = previous.bbox[3]
    height = max(previous_bottom - previous.top, 1.0)
    return (line.page != previous.page or line.top - previous_bottom > height * _MAX_GAP_RATIO
            or bool(LABEL.match(line.text)) or bool(ROLE.match(line.text)) or bool(_KEYWORD_LINE.fullmatch(line.text)))


def _held_as_party_name(md: Metadata, text: str) -> bool:
    """Whether the text after "IN THE MATTER OF" is inside a party's name, as when the parser read the clause as the party."""
    body_text = MATTER_CLAUSE.match(text).group("rest").lower()
    parties = md.fields["parties"].value if "parties" in md.fields else []
    return bool(body_text) and any(body_text in (party.get("name") or "").lower() for party in parties)
