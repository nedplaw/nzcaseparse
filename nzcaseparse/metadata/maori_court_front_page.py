"""Page 1 of a Maori Land Court or Maori Appellate Court judgment: the district line, the Under / In the matter of
clauses and the "(Heard at ...)" line.

The courts print each label twice, te reo above English, and the row grouping puts the te reo label and its value on
one line with the English label on the next: "WAHANGA Section 289, Te Ture Whenua Maori Act 1993" then "Under"."""
from __future__ import annotations

import re

from ..elements import Document
from ..layout import group_lines
from .model import Metadata

_DISTRICT = re.compile(r"^[A-ZĀĒĪŌŪ][\w'’\- ]+ District$")
_CLAUSE_VALUE = re.compile(r"^(?:WĀHANGA|MŌ TE TAKE)\s+(?P<text>\S.*)$")
_ENGLISH_LABEL = re.compile(r"^(?P<label>Under|In the matter of)$", re.I)
_HEARD_AT = re.compile(r"\(Heard at [^)]+\)", re.I)


def set_maori_court_front_page(doc: Document, md: Metadata) -> None:
    """Set `registry` (the "<Name> District" line), `intituling_heading` (the Under and In the matter of clauses) and
    `hearing_place` (the "(Heard at ...)" text), each left out when page 1 has none. Only a Maori court is read."""
    court = md.fields.get("court")
    if court is None or not re.search(r"M[AĀ]ORI", str(court.value), re.I):
        return
    lines = group_lines(doc.page_elements(1))
    district = next((line for line in lines if _DISTRICT.match(line.text.strip())), None)
    if district is not None and "registry" not in md.fields:
        md.set("registry", district.text.strip(), [district])
    heard = next((line for line in lines if _HEARD_AT.search(line.text)), None)
    if heard is not None:
        md.set("hearing_place", _HEARD_AT.search(heard.text).group(0), [heard])
    clauses, used = [], []
    for line, following in zip(lines, lines[1:]):
        value, label = _CLAUSE_VALUE.match(line.text.strip()), _ENGLISH_LABEL.match(following.text.strip())
        if value and label:
            clauses.append({"label": label.group("label"), "text": re.sub(r"\s+", " ", value.group("text")).strip()})
            used += [line, following]
    if clauses:
        md.set("intituling_heading", clauses, used)
