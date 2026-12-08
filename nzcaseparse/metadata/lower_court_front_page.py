"""Page-1 lines of a lower court (District, Family, Employment, Environment, Youth, Maori Land) that no other
field keeps: the place line and its te reo twin, the IN THE MATTER / UNDER clauses and the editorial note."""
from __future__ import annotations

import re

from ..elements import Document
from ..layout import Line, group_lines
from .hc_front_page import front_lines, set_intituling_heading
from .model import Metadata

SENIOR_COURTS = ("SUPREME COURT", "COURT OF APPEAL", "HIGH COURT")
_PLACE = re.compile(r"^AT\s+[A-ZĀĒĪŌŪ][A-ZĀĒĪŌŪ'’\- ]*$")
_PLACE_REO = re.compile(r"^KI\s+[A-ZĀĒĪŌŪ][A-ZĀĒĪŌŪ'’\- ]*$")
_COURT_REO = re.compile(r"^I TE K[OŌ]TI(?:\s[A-ZĀĒĪŌŪ'’\- ]*)?$")
_BARE_PLACE = re.compile(r"^[A-ZĀĒĪŌŪ][A-ZĀĒĪŌŪ'’\- ]*$")
_EDITORIAL = re.compile(r"^EDITORIAL NOTE\b", re.I)
_GAP_RATIO = 0.9  # a gap over this fraction of the previous line's height ends the note


def set_lower_court_front_page(doc: Document, md: Metadata) -> None:
    """Set `registry` (the "AT <PLACE>" line), `registry_reo` (the "KI <PLACE>" line), `intituling_heading` and
    `editorial_note`, each left out when page 1 has none. Nothing is set for a senior court or with no court."""
    court = md.fields.get("court")
    if court is None or any(name in str(court.value).upper() for name in SENIOR_COURTS):
        return
    page_one = group_lines(doc.page_elements(1))
    front = front_lines(page_one)
    _set_line(md, "registry", _PLACE, front)
    _move_english_place_out_of_court_reo(md, front)
    _set_line(md, "court_reo", _COURT_REO, front)
    _set_line(md, "registry_reo", _PLACE_REO, front)
    _set_bare_reo_place(md, front)
    set_intituling_heading(page_one, md)
    _set_editorial_note(front, md)


def _set_line(md: Metadata, name: str, pattern: re.Pattern, lines: list[Line]) -> None:
    if name in md.fields:
        return
    line = next((line for line in lines if pattern.match(line.text.strip())), None)
    if line is not None:
        md.set(name, line.text.strip(), [line])


def _move_english_place_out_of_court_reo(md: Metadata, lines: list[Line]) -> None:
    """The Employment Court prints its place in English ("AUCKLAND") under the court name, before the te reo court
    name. The court pass reads that bold line as `court_reo`; when the real te reo name is on the page, the
    English place becomes the `registry` and `court_reo` is freed for the te reo name."""
    held = md.fields.get("court_reo")
    reo = next((line for line in lines if _COURT_REO.match(line.text.strip())), None)
    if held is None or reo is None or _COURT_REO.match(str(held.value)):
        return
    if "registry" not in md.fields and held.boxes:
        place = next((line for line in lines if line.text.strip() == str(held.value)), None)
        if place is not None:
            md.set("registry", str(held.value), [place])
    del md.fields["court_reo"]


def _set_bare_reo_place(md: Metadata, lines: list[Line]) -> None:
    """The Employment Court prints its te reo place bare ("TĀMAKI MAKAURAU") on the line under the te reo court
    name. A court with no te reo court line prints it under the "AT <PLACE>" line instead."""
    if "registry_reo" in md.fields:
        return
    anchor = md.fields.get("court_reo") or md.fields.get("registry")
    if anchor is None:
        return
    index = next((i for i, line in enumerate(lines) if line.text.strip() == str(anchor.value)), None)
    if index is None or index + 1 >= len(lines):
        return
    following = lines[index + 1].text.strip()
    if _BARE_PLACE.match(following) and not _PLACE.match(following):
        md.set("registry_reo", following, [lines[index + 1]])


def _set_editorial_note(lines: list[Line], md: Metadata) -> None:
    """`editorial_note`: "EDITORIAL NOTE: CHANGES MADE TO THIS JUDGMENT APPEAR IN [SQUARE BRACKETS]." with the line
    or lines that wrap under it."""
    start = next((i for i, line in enumerate(lines) if _EDITORIAL.match(line.text.strip())), None)
    if start is None:
        return
    taken = [lines[start]]
    for previous, line in zip(lines[start:], lines[start + 1:]):
        if line.top - previous.bbox[3] > max(previous.bbox[3] - previous.top, 1.0) * _GAP_RATIO:
            break
        taken.append(line)
    md.set("editorial_note", re.sub(r"\s+", " ", " ".join(line.text for line in taken)).strip(), taken)
