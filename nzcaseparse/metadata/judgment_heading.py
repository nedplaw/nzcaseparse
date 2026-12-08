"""Builds the judgment_type and given_by fields from the judgment's headings ("JUDGMENT OF THE COURT", "REASONS ... (Given by X)")."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from ..elements import Document
from ..judge_title import TITLE_START
from ..layout import Line, group_lines
from .headings import BRACKETED_ASIDE, GIVEN_BY, GIVEN_BY_INLINE, JUDGMENT_HEADING, looks_all_caps
from .line_after import line_after
from .model import Metadata

_MAX_PAGES = 5  # the headings are looked for on the first pages only

_NON_LETTER_OR_SPACE = re.compile(r"[^A-Z\s]")
_JUDGE_SUFFIX_WORD = re.compile(r"\b(?:CJ|JJ|J)\b")
_DESCRIPTIVE_TAIL_OPENER = re.compile(
    r"\s+(?:ON|IN|FOR|RE|AS|UPON|TO|OF|AT|ABOUT|CONCERNING"
    r"|RECALLING|GRANTING|DECLINING|DISMISSING|ALLOWING|REFUSING)\b", re.IGNORECASE)
_DELIVERED_BY_TAIL = re.compile(r"\s+DELIVERED\s+BY\s+(.+?)\s*$")
_DELIVERED_BY_END = re.compile(r"\s+DELIVERED\s+BY\s*$")
_DELIVERED_BY_LINE = re.compile(r"^DELIVERED\s+BY\s+(.+?)\s*$")
_REGISTRAR_REVIEW = re.compile(r"^REVIEW\s+OF\s+(?:THE\s+)?REGISTRAR")
_BY_JUDGE_LINE = re.compile(r"^BY\s+(.+?)\s*$")


@dataclass
class _Candidate:
    """One heading line (or two, when the title wraps) and what was read from it."""
    lines: list[Line]
    clause: str  # the text after OF / BY / FOR THE COURT, as printed; empty when there is none
    inline_given_by: str | None
    delivered_by: str | None
    delivered_lines: list[Line]


@dataclass
class _Scan:
    """What the headings have given so far. The first value found for each field wins."""
    judgment_type: str | None = None
    given_by: str | None = None
    given_lines: list[Line] = field(default_factory=list)
    fallback_clause: str | None = None  # the first heading's clause, used when no attribution is ever found
    fallback_lines: list[Line] = field(default_factory=list)


def set_judgment_heading(doc: Document, md: Metadata) -> None:
    """Set `judgment_type` ("court" or "individual") and `given_by` from the headings on the first pages.

    A bare "JUDGMENT OF THE COURT" and a later "REASONS OF THE COURT (Given by X)" can both appear. The first
    heading that says court or individual sets the type, and the first one with an attribution sets the judge.
    Both fields share one box, the attribution's lines when there is one."""
    scan = _Scan()
    for page in doc.pages[:_MAX_PAGES]:
        page_lines = group_lines(doc.page_elements(page.number))
        for index, line in enumerate(page_lines):
            _read_line(doc, scan, page_lines, index, page.number)
    if scan.given_by is None and scan.fallback_clause is not None:
        clause = scan.fallback_clause
        scan.given_by = "the Court" if _is_the_court_clause(clause.upper()) else _trim_descriptive_suffix(clause)
        scan.given_lines = scan.fallback_lines
    md.set("judgment_type", scan.judgment_type, scan.given_lines or None)
    md.set("given_by", scan.given_by, scan.given_lines or None)


def _read_line(doc: Document, scan: _Scan, page_lines: list[Line], index: int, page_number: int) -> None:
    line = page_lines[index]
    next_line = page_lines[index + 1] if index + 1 < len(page_lines) else None
    next_text = next_line.text if next_line is not None else ""
    heading_text = GIVEN_BY_INLINE.sub("", line.text).strip()
    delivered_by, delivered_lines, heading_text = _delivered_by_on_the_heading(line, next_line, heading_text)
    review = _BY_JUDGE_LINE.match(next_text)
    if (scan.judgment_type is None and _REGISTRAR_REVIEW.match(heading_text)
            and review and _is_judge_name(review.group(1))):
        scan.judgment_type = "individual"
        if scan.given_by is None:
            scan.given_by, scan.given_lines = review.group(1), [line, next_line]
        return
    if heading_text[:1].islower():
        return  # a heading never opens in lower case; prose that quotes one does
    title_lines = [line]
    if _title_wraps(next_line, heading_text):
        heading_text, title_lines = f"{heading_text} {next_text}", [line, next_line]
    match = JUDGMENT_HEADING.match(heading_text)
    if not match:
        return
    if delivered_by is None and looks_all_caps(heading_text):
        own_line = _DELIVERED_BY_LINE.match(next_text)
        if own_line and _is_judge_name(own_line.group(1)):
            delivered_by, delivered_lines = own_line.group(1), [line, next_line]
    inline = GIVEN_BY_INLINE.search(line.text)
    _record(doc, scan, page_lines, index, page_number, _Candidate(
        title_lines, (match.group(1) or "").strip(), inline.group(1) if inline else None, delivered_by, delivered_lines))


def _delivered_by_on_the_heading(line: Line, next_line: Line | None, heading_text: str) -> tuple[str | None, list[Line], str]:
    """The judge of a pre-2005 "JUDGMENT OF THE COURT DELIVERED BY TIPPING J", taken off the heading text.

    The name is on the heading line, or wrapped onto the next line after "... DELIVERED BY"."""
    next_text = next_line.text if next_line is not None else ""
    tail = _DELIVERED_BY_TAIL.search(heading_text)
    if tail and looks_all_caps(heading_text) and _is_judge_name(tail.group(1)):
        return tail.group(1), [line], heading_text[:tail.start()].strip()
    if _DELIVERED_BY_END.search(heading_text) and looks_all_caps(heading_text) and _is_judge_name(next_text):
        return next_text, [line, next_line], _DELIVERED_BY_END.sub("", heading_text).strip()
    return None, [], heading_text


def _title_wraps(next_line: Line | None, heading_text: str) -> bool:
    """True when the heading is cut at the line end ("JUDGMENT OF" over "ASSOCIATE JUDGE CHRISTIANSEN"), so
    that the next line should be joined on. Whether the joined text is a heading is decided by the caller."""
    if next_line is None or JUDGMENT_HEADING.match(heading_text):
        return False
    return bool(TITLE_START.match(heading_text) or next_line.text.upper().startswith(("OF ", "BY ")))


def _record(doc: Document, scan: _Scan, page_lines: list[Line], index: int, page_number: int,
            candidate: _Candidate) -> None:
    """Fold one heading into the scan: its type, its fallback clause, and its attribution if it has one."""
    heading_type = ("court" if _is_the_court_clause(candidate.clause.upper())
                    else "individual" if candidate.clause else None)
    if scan.judgment_type is None:
        scan.judgment_type = heading_type
    if candidate.clause and scan.fallback_clause is None:
        scan.fallback_clause, scan.fallback_lines = candidate.clause, candidate.lines
    if scan.given_by is not None:
        return
    if candidate.inline_given_by:
        scan.given_by, scan.given_lines = candidate.inline_given_by, candidate.lines
    elif candidate.delivered_by:
        scan.given_by, scan.given_lines = candidate.delivered_by, candidate.delivered_lines
    else:
        attribution = _attribution_below(doc, page_lines, index, page_number)
        if attribution is not None:
            scan.given_by, scan.given_lines = attribution[0], [page_lines[index]] + attribution[1]


def _attribution_below(doc: Document, page_lines: list[Line], index: int,
                       page_number: int) -> tuple[str, list[Line]] | None:
    """The judge of a "(Given by X)" line under the heading, and the lines it took after the heading.

    It can open the next page when the heading ends this one, and can follow a bracketed line of its own."""
    below = line_after(doc, page_lines, index, page_number)
    if below is None:
        return None
    given = GIVEN_BY.match(below.text)
    if given:
        return given.group(1), [below]
    if BRACKETED_ASIDE.match(below.text) and index + 2 < len(page_lines):
        after_aside = page_lines[index + 2]
        given = GIVEN_BY.match(after_aside.text)
        if given:
            return given.group(1), [below, after_aside]
    return None


def _is_judge_name(text: str) -> bool:
    words = text.split()
    return bool(words) and looks_all_caps(text) and words[-1] in ("J", "JJ", "CJ", "P")


def _is_the_court_clause(clause_upper: str) -> bool:
    """True when the clause begins "THE COURT", ignoring a stray mark inside the words ("TH`E COURT")."""
    return _NON_LETTER_OR_SPACE.sub("", clause_upper).startswith("THE COURT")


def _trim_descriptive_suffix(clause: str) -> str:
    """Cut a tail that says what was decided after the last judge suffix: "McGRATH J ON BAIL APPLICATION"
    gives "McGRATH J". More name words after a "J" ("P J ANDREW") are part of the name and stay."""
    last = None
    for last in _JUDGE_SUFFIX_WORD.finditer(clause):
        pass
    if last is not None and _DESCRIPTIVE_TAIL_OPENER.match(clause[last.end():]):
        return clause[:last.end()]
    return clause
