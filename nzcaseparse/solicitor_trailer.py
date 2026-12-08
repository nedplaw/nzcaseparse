"""The "Solicitors:" and "Copy to:" lists that close a judgment, read from lines set in footnote-sized type."""
from __future__ import annotations

import re
from typing import Protocol

from .elements import BBox, Document, Element
from .footer_lines import strip_footer_lines
from .layout import Line, group_lines
from .patterns import PARA_MARKER, SOLICITORS_LABEL

TRAILER_STOP = re.compile(
    r"^\s*(?:(?:Counsel|To)\s*:|Copy(?:\s+(?:to|for))?(?:\s+counsel)?\s*(?::|$))", re.I)
COPY_TO = re.compile(r"^\s*Copy to\s*:\s*(.*)$", re.I)
# A telephone, fax or e-mail line under a firm belongs to that firm's record, not to a record of its own.
CONTACT_LINE = re.compile(r"^\s*(?:Fax|Facsimile|E-?mail|Phone|Ph|Tel|Telephone|Mobile|DX)\b\s*[:.(]", re.I)
_FOR_PARTY = re.compile(r"\bfor\s+(.+)$", re.I)
_FOR_WORD = re.compile(r"\bfor\b")
_FILE_REFERENCE_START = re.compile(r"^(?:SC|CA)\s?\d+/\d{2,4}\b")
_TEXT_CONTINUES = re.compile(r",\s*$|\s(?:and|in|of|the)\s*$")  # a comma or a dangling word never ends a record
_ENTRY_START = re.compile(r"^[A-Z][^,]*,[^,]+?,?\s+for\s+[A-Z]")  # "Gibson Sheat, Wellington for Second Respondents"
_GAP_RATIO = 1.8  # a trailer's lines sit within this many line heights of each other
_WRAP_GAP = 95.0  # pt from the right edge: a line ending nearer than this wrapped onto the next
_RIGHT_MARGIN_SHARE = 526.0 / 595.2  # the text column's right edge as a share of the page width
_SPACE_WIDTH = 3.0  # pt


class PrintedLine(Protocol):
    """What the record readers need of a line: a `Line`, or a paragraph's member line."""
    page: int
    elements: list[Element]

    @property
    def text(self) -> str: ...

    @property
    def bbox(self) -> BBox: ...


def _is_label(text: str) -> bool:
    """A "Solicitors:" or "Copy to:" line, which opens a trailer."""
    return bool(SOLICITORS_LABEL.match(text) or COPY_TO.match(text))


def _is_tight(previous: PrintedLine, line: PrintedLine) -> bool:
    """True when `line` follows `previous` closely enough to be in the same run: another page always breaks a run
    (the caller decides), and a gap over `_GAP_RATIO` line heights ends one."""
    pitch = previous.bbox[3] - previous.bbox[1]
    return pitch > 0 and line.bbox[1] - previous.bbox[3] <= pitch * _GAP_RATIO


def _next_word_would_not_fit(line: PrintedLine, following: PrintedLine, right_margin: float) -> bool:
    """True when the first word of `following`, set after `line` with a space, would have run past the margin: the
    printer broke the line there. The word's width is taken proportionally from the span it opens."""
    spans = [element for element in following.elements if element.text.strip()]
    if not spans:
        return False
    first_span = spans[0]
    first_word = first_span.text.strip().split()[0]
    word_width = (first_span.x1 - first_span.x0) * len(first_word) / max(1, len(first_span.text.strip()))
    return line.bbox[2] + _SPACE_WIDTH + word_width > right_margin


def _starts_new_record(current: list[PrintedLine], line: PrintedLine) -> bool:
    """A record that already has its "for <party>", followed by a line that itself reads "Firm, City for Party", is
    two records however full the first line is. Prose that merely contains "for" is not split."""
    return (bool(current) and not CONTACT_LINE.match(line.text) and not _TEXT_CONTINUES.search(current[-1].text)
            and bool(_FOR_PARTY.search(" ".join(member.text for member in current)))
            and bool(_ENTRY_START.match(line.text)))


def _record_continues(current: list[PrintedLine], line: PrintedLine, following: PrintedLine | None,
                      right_margin: float) -> bool:
    """True when the record being built goes on onto `following`."""
    if _TEXT_CONTINUES.search(line.text):
        return True
    if following is None:
        return False
    if CONTACT_LINE.match(following.text):
        return True
    joined = " ".join(member.text for member in current)
    if (_FOR_PARTY.search(joined) and "," not in following.text and not _FOR_WORD.search(following.text)
            and not _ENTRY_START.match(following.text)):
        return True  # a party name's tail: "... Kiwis Against Seabed" / "Mining Inc"
    if _FILE_REFERENCE_START.match(following.text):
        return True  # "... Second Respondent" / "SC 107/2016"
    return _next_word_would_not_fit(line, following, right_margin)


def group_wrapped_lines(lines: list[PrintedLine], page_width: float) -> list[list[PrintedLine]]:
    """Group consecutive trailer lines into the records they are: a "<firm>[, <city>] for <party>" line can word-wrap
    onto further lines in either half. A line ends a record when nothing says it goes on and it stops more than
    `_WRAP_GAP` short of the right edge."""
    groups: list[list[Line]] = []
    current: list[Line] = []
    right_margin = page_width * _RIGHT_MARGIN_SHARE
    for index, line in enumerate(lines):
        if _starts_new_record(current, line):
            groups.append(current)
            current = []
        current.append(line)
        following = lines[index + 1] if index + 1 < len(lines) else None
        if not _record_continues(current, line, following, right_margin) and page_width - line.bbox[2] > _WRAP_GAP:
            groups.append(current)
            current = []
    if current:
        groups.append(current)
    return groups


def _trailer_run_end(lines: list[Line], start: int) -> int:
    """The index (exclusive) where the tight run of lines opened by the label at `start` ends: at a page change or a
    gap over `_GAP_RATIO` line heights."""
    for index in range(start + 1, len(lines)):
        if lines[index].page != lines[index - 1].page or not _is_tight(lines[index - 1], lines[index]):
            return index
    return len(lines)


def trailer_continuation_records(lines: list[Line], page_width: float) -> tuple[list[dict], int]:
    """Read a trailer's continuation on a later page: bare "<firm> for <party>" lines with no label of their own.
    Returns the records and the index (exclusive) up to which `lines` were read: the run stops at a fresh label or a
    gap over `_GAP_RATIO` line heights."""
    party_lines: list[Line] = []
    index = 0
    while index < len(lines):
        if _is_label(lines[index].text):
            break
        if index > 0 and lines[index].page == lines[index - 1].page and not _is_tight(lines[index - 1], lines[index]):
            break
        party_lines.append(lines[index])
        index += 1
    records = [solicitor_record(" ".join(member.text for member in group), group)
               for group in group_wrapped_lines(party_lines, page_width)]
    return records, index


def extract_trailer(lines: list[Line], page_width: float) -> tuple[list[Line], list[dict], list[Line]]:
    """Split a footnote-region candidate into (lines before any trailer, solicitor records, lines after it). A
    trailer can sit in the middle of an open footnote's own continuation. With no label the lines come back
    unchanged."""
    label_index = next((index for index, line in enumerate(lines) if _is_label(line.text)), None)
    if label_index is None:
        return lines, [], []
    block_end = _trailer_run_end(lines, label_index)
    return lines[:label_index], split_solicitors(lines[label_index:block_end], page_width), lines[block_end:]


def split_solicitors(lines: list[Line], page_width: float) -> list[dict]:
    """One record per firm in a "Solicitors:" trailer, and one per recipient under "Copy to:" (kind "copy_to"). A
    repeated label, or a "Copy to:", ends the current run of lines."""
    records: list[dict] = []
    index = 0
    while index < len(lines):
        copy_match = COPY_TO.match(lines[index].text)
        if copy_match:
            index = _read_copy_to(lines, index, copy_match, page_width, records)
            continue
        label_match = SOLICITORS_LABEL.match(lines[index].text)
        if label_match is None:
            index += 1
            continue
        index = _read_solicitors(lines, index, label_match, page_width, records)
    return records


def _read_copy_to(lines: list[Line], index: int, match: re.Match, page_width: float, records: list[dict]) -> int:
    """Read a "Copy to:" block opening at `lines[index]`, add its records and return the index after it."""
    label_line = lines[index]
    index += 1
    copy_lines: list[Line] = []
    while index < len(lines) and not (_is_label(lines[index].text) or TRAILER_STOP.match(lines[index].text)):
        copy_lines.append(lines[index])
        index += 1
    inline = match.group(1).strip()
    if inline:
        records.append({**solicitor_record(inline, [label_line]), "kind": "copy_to"})
    for group in group_wrapped_lines(copy_lines, page_width):
        records.append({**solicitor_record(" ".join(member.text for member in group), group), "kind": "copy_to"})
    return index


def _read_solicitors(lines: list[Line], index: int, match: re.Match, page_width: float, records: list[dict]) -> int:
    """Read a "Solicitors:" block opening at `lines[index]`, add its records and return the index after it. A line
    that is another label ends it, and a stop label ("Counsel:") drops the lines up to the next "Solicitors:"."""
    inline = match.group(1).strip()
    if not re.search(r"\w", inline):
        inline = ""  # a stray mark after the label
    label_line = lines[index]
    index += 1
    if inline:
        records.append(solicitor_record(inline, [label_line]))
    party_lines: list[Line] = []
    while index < len(lines):
        text = lines[index].text
        if _is_label(text):
            break
        if TRAILER_STOP.match(text):
            index += 1
            while index < len(lines) and not SOLICITORS_LABEL.match(lines[index].text):
                index += 1
            break
        party_lines.append(lines[index])
        index += 1
    for group in group_wrapped_lines(party_lines, page_width):
        records.append(solicitor_record(" ".join(member.text for member in group), group))
    return index


def cover_page_solicitors(doc: Document) -> list[dict]:
    """A High Court cover page's "Solicitors:" block. Only on a page 1 with no numbered paragraph; the running footer
    is dropped first."""
    if not doc.pages:
        return []
    first_page = doc.pages[0]
    lines = [line for line in group_lines(doc.page_elements(first_page.number)) if line.text]
    if any(PARA_MARKER.match(line.text) for line in lines):
        return []
    label_index = next((index for index, line in enumerate(lines) if SOLICITORS_LABEL.match(line.text)), None)
    if label_index is None:
        return []
    return split_solicitors(strip_footer_lines(lines[label_index:]), first_page.width)


def solicitor_record(text: str, lines: list[PrintedLine]) -> dict:
    """"<firm>[, <city>] for <party>" as {"firm or name", "for"}, with the page and boxes it came from. "for <party>"
    is optional (None when absent). A bracketed "(for Plaintiff)" belongs to neither half."""
    match = _FOR_PARTY.search(text)
    if match:
        firm = text[:match.start()].strip().rstrip(",").strip()
        party = match.group(1).strip() or None
        if firm.endswith("(") and party and party.endswith(")"):
            firm = firm[:-1].strip().rstrip(",").strip()
            party = party[:-1].strip() or None
    else:
        firm = text.strip().rstrip(",").strip()
        party = None
    return {"firm or name": firm, "for": party, "_page": lines[0].page, "_boxes": [line.bbox for line in lines]}
