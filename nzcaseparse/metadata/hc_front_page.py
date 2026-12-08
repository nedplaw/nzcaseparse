"""High Court page-1 lines no other field keeps: the registry's te reo name and the intituling clauses."""
from __future__ import annotations

import re

from ..elements import Document
from ..layout import Line, group_lines
from .hc_closing_counsel import set_closing_counsel
from .hc_delivery_notice import set_delivery_notice
from .model import Metadata
from .roles import ROLE

_REGISTRY_REO_LINE = re.compile(r"^[A-ZĀĒĪŌŪ][A-ZĀĒĪŌŪ'’\- ]*\bROHE$")
_CLAUSE = re.compile(
    r"^(?:AND\s+)?(?P<label>UNDER(?:\s+THE)?|IN THE (?:MATTER|ESTATE)(?:\s+OF)?)\b\s*(?P<text>.*)$")
_CLAUSE_STOP = re.compile(r"^(?:BETWEEN|AND)\b|^[A-Z][A-Za-z ]{1,30}:")
_FRONT_MATTER_END = re.compile(
    r"^(?:Hearing|Counsel|Appearances?|Representation|Judgment|Court|Date of [Jj]udgment)\s*:|^JUDGMENT\b")
_CONTINUATION_INDENT = 20.0  # pt right of the clause's own left edge


def set_hc_front_page(doc: Document, md: Metadata) -> None:
    """Set the High Court's page-1 fields: `registry_reo` and `intituling_heading`. Each is left out when the page
    has none, and nothing is set for another court."""
    court = md.fields.get("court")
    if court is None or "HIGH COURT" not in str(court.value).upper():
        return
    pages = {page.number: group_lines(doc.page_elements(page.number)) for page in doc.pages}
    page_one = pages.get(1, [])
    _set_registry_reo(page_one, md)
    set_intituling_heading(page_one, md)
    set_delivery_notice(pages, md)
    set_closing_counsel(pages, md, {page.number: page.height for page in doc.pages})


def _set_registry_reo(page_one: list[Line], md: Metadata) -> None:
    """`registry_reo`: the first line ending in ROHE ("TĀMAKI MAKAURAU ROHE"), the registry's te reo name."""
    line = next((line for line in page_one if _REGISTRY_REO_LINE.match(line.text)), None)
    if line is not None:
        md.set("registry_reo", line.text, [line])


def front_lines(page_one: list[Line]) -> list[Line]:
    """The page-1 lines before the labelled block ("Hearing:", "Judgment:") or the judgment heading."""
    lines = []
    for line in page_one:
        if _FRONT_MATTER_END.match(line.text):
            break
        lines.append(line)
    return lines


def _clause_block(lines: list[Line], start: int) -> list[Line]:
    """The lines of the clause that opens at `lines[start]`: that line, then the indented lines under it, up to the
    next clause, a BETWEEN, AND or label line, or a party role."""
    first = lines[start]
    block = [first]
    for line in lines[start + 1:]:
        if (line.x0 <= first.x0 + _CONTINUATION_INDENT or _CLAUSE.match(line.text)
                or _CLAUSE_STOP.match(line.text) or ROLE.match(line.text)):
            break
        block.append(line)
    return block


def set_intituling_heading(page_one: list[Line], md: Metadata) -> None:
    """`intituling_heading`: one {"label", "text"} per "UNDER <Act>" or "IN THE MATTER OF <subject>" clause, boxed on
    the clause lines."""
    lines = front_lines(page_one)
    clauses: list[dict] = []
    used: list[Line] = []
    index = 0
    while index < len(lines):
        match = _CLAUSE.match(lines[index].text)
        if not match:
            index += 1
            continue
        block = _clause_block(lines, index)
        text_lines = ([match.group("text")] if match.group("text") else []) + [line.text for line in block[1:]]
        clauses.append({"label": re.sub(r"\s+", " ", match.group("label")), "text": " ".join(text_lines)})
        used += block
        index += len(block)
    if clauses:
        md.set("intituling_heading", clauses, used)
