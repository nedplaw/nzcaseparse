"""The table of contents: each row's heading and the paragraph it points to."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from ..calibrate import Thresholds
from ..elements import Document, Element, Page, bbox_union
from ..layout import Line, continues, group_lines, merge_split_pinpoint_rows
from ..page_regions import split_page_regions
from ..patterns import PARA_MARKER
from ..style_runs import bold_runs_json, italic_runs_json
from .model import Metadata
from .patterns import (
    DOT_LEADER_TAIL, NEUTRAL_CITATION, TOC_COLUMN_HEADER, TOC_COLUMN_HEADER_ROW, TOC_ENTRY_NUMBER,
    TOC_ENTRY_NUMBER_FUSED, TOC_FOOTER_DATE_FRAGMENT)
from .toc_lines import (
    closes_open_bracket, is_part_heading_apart, looks_like_continuation, lone_pinpoint, opens_toc, row_pinpoint)

BARE_NUMBER_LINE = re.compile(r"^\d{1,3}$")  # a page number or margin number on a line of its own
UNNUMBERED_ROW = re.compile(r"^(?:Appendix|Appendices|Annexure|Annex|Schedule)\b", re.I)  # a row that points nowhere
_HIGH_COURT = "HIGH COURT"
_BOX_DECIMALS = 2


@dataclass
class _Row:
    """A line that closes on a pinpoint: the paragraph, the heading text before it and the spans that text came from."""
    paragraph: str
    fragment: str
    elements: list[Element]


@dataclass
class _Held:
    """A line waiting for its pinpoint. `text` and `elements` leave out a pinpoint the line carries."""
    text: str
    line: Line
    elements: list[Element]


@dataclass
class _Scan:
    """The state of the table-of-contents scan across pages."""
    high_court: bool
    entries: list[dict] = field(default_factory=list)
    lines_by_page: dict[int, list[Line]] = field(default_factory=dict)  # the lines each entry is boxed on, by page
    started: bool = False
    body_started: bool = False  # a numbered paragraph has been seen, so no headless table can open
    held: list[_Held] = field(default_factory=list)
    lines: list[Line] = field(default_factory=list)  # the page being read
    index: int = 0
    page_width: float = 0.0

    def read_page(self, lines: list[Line], page_width: float) -> None:
        self.lines, self.index, self.page_width = lines, 0, page_width
        while self.index < len(self.lines):
            self._read_line()

    def _read_line(self) -> None:
        line = self.lines[self.index]
        if BARE_NUMBER_LINE.match(line.text) or (not self.started and not self._opens_with(line)):
            self.index += 1
        elif self._merge_lone_pinpoint(line):
            return
        elif PARA_MARKER.match(line.text):
            self._end_table()
        elif _is_furniture(line.text):
            self.index += 1
        else:
            self._read_row(line)

    def _opens_with(self, line: Line) -> bool:
        """True when a headless table starts with this very line, so it is read as a row. A heading line opens the
        table and is skipped."""
        if PARA_MARKER.match(line.text) and not lone_pinpoint(line, self.page_width):
            self.body_started = True
        opens = opens_toc(self.lines, self.index, self.body_started or not self.high_court, self.page_width)
        if opens:
            self.started = True
        return opens == "row"

    def _merge_lone_pinpoint(self, line: Line) -> bool:
        """Join a pinpoint printed alone on a line to its heading, and read the two as one row. True when it did."""
        if not lone_pinpoint(line, self.page_width):
            return False
        if self.held and self.held[-1].line.page == line.page:
            heading_line = self.held.pop().line  # a wrapped heading's pinpoint, on a row of its own below it
            self.lines[self.index] = Line(page=line.page, elements=list(heading_line.elements) + list(line.elements))
            return True
        if self.index + 1 < len(self.lines) and not row_pinpoint(self.lines[self.index + 1]):
            below = self.lines[self.index + 1]  # the pinpoint printed a line above its heading
            self.lines[self.index + 1] = Line(page=line.page, elements=list(below.elements) + list(line.elements))
            self.index += 1
            return True
        return False

    def _end_table(self) -> None:
        """A numbered paragraph ends the table. Rows still held never got a pinpoint: the closing "Appendix" rows,
        which point at no paragraph, are entries, and any other held line is a body heading right under the table."""
        self.started = False
        self.body_started = True
        if self.entries:
            for held in self.held:
                if UNNUMBERED_ROW.match(held.text):
                    self._add_entry(_make_entry(held.text, None, [held], held.line.page), held.line.page, [held.line])
        self.held = []
        self.index += 1

    def _read_row(self, line: Line) -> None:
        row = _closing_row(line)
        if row is None:
            self.held.append(_Held(line.text, line, list(line.elements)))
            self.index += 1
            return
        if self.held and is_part_heading_apart(self.held[-1].line, row.elements, row.fragment):
            self._add_part_heading(row.paragraph)
        standalone = not self.held
        self.held.append(_Held(row.fragment, line, row.elements))
        self.index += 1
        if standalone:
            self._absorb_continuations(line)
        held, self.held = self.held, []
        heading = _collapse(" ".join(h.text for h in held))
        if heading:
            self._add_entry(_make_entry(heading, row.paragraph, held, line.page), line.page, [line])

    def _add_part_heading(self, paragraph: str) -> None:
        """The held lines are a part heading of their own, pointing at the paragraph the section opens with."""
        held, self.held = self.held, []
        page = held[0].line.page
        self._add_entry(_make_entry(_collapse(" ".join(h.text for h in held)), paragraph, held, page), page,
                        [h.line for h in held])

    def _add_entry(self, entry: dict, page: int, lines: list[Line]) -> None:
        self.entries.append(entry)
        self.lines_by_page.setdefault(page, []).extend(lines)

    def _absorb_continuations(self, tail: Line) -> None:
        """A row that closed on its own first line can have its wrapped lines below the pinpoint. Take the lines that
        read as its continuation and not as the next row."""
        while self.index < len(self.lines):
            candidate = self.lines[self.index]
            if BARE_NUMBER_LINE.match(candidate.text):
                self.index += 1
                continue
            if not self._continues_the_row(tail, candidate):
                break
            self.held.append(_Held(candidate.text, candidate, list(candidate.elements)))
            tail = candidate
            self.index += 1

    def _continues_the_row(self, tail: Line, candidate: Line) -> bool:
        text = candidate.text
        if PARA_MARKER.match(text) or _is_furniture(text) or _ends_in_pinpoint_span(candidate):
            return False
        wrapped = looks_like_continuation(text) or closes_open_bracket(" ".join(h.text for h in self.held), text)
        return wrapped and continues(tail, candidate)

    def field_lines(self) -> list[Line]:
        """The lines of the first page that has an entry, which the field is boxed on."""
        return self.lines_by_page[next(iter(self.lines_by_page))]


def _is_furniture(text: str) -> bool:
    """A column header, the running footer or the date a wrapped footer ends on."""
    return bool(TOC_COLUMN_HEADER.match(text) or TOC_COLUMN_HEADER_ROW.match(text)
                or NEUTRAL_CITATION.search(text) or TOC_FOOTER_DATE_FRAGMENT.match(text))


def _ends_in_pinpoint_span(line: Line) -> bool:
    return len(line.elements) >= 2 and bool(TOC_ENTRY_NUMBER.match(line.elements[-1].text.strip()))


def _closing_row(line: Line) -> _Row | None:
    """The row the line closes, or None when it carries no pinpoint. A pinpoint can be its own span or fused onto
    the end of one span with its dot leader."""
    if _ends_in_pinpoint_span(line):
        paragraph = TOC_ENTRY_NUMBER.match(line.elements[-1].text.strip()).group(1)
        heading_elements = list(line.elements[:-1])
        fragment = DOT_LEADER_TAIL.sub("", " ".join(e.text for e in heading_elements).strip())
        return _Row(paragraph, fragment, heading_elements)
    fused = TOC_ENTRY_NUMBER_FUSED.search(line.text)
    if fused is None:
        return None
    return _Row(fused.group(1), line.text[:fused.start()].strip(), list(line.elements))


def _collapse(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _make_entry(heading: str, paragraph: str | None, held: list[_Held], page: int) -> dict:
    """An entry boxed on the held lines that are on `page`: a heading wrapped over a page break is boxed on the page
    it closes on."""
    elements = [element for h in held for element in h.elements]
    box = bbox_union([h.line.bbox for h in held if h.line.page == page])
    return {
        "heading": heading,
        "paragraph": paragraph,
        "page": page,
        "bbox": tuple(round(v, _BOX_DECIMALS) for v in box),
        "italic_runs": italic_runs_json(elements, heading),
        "bold_runs": bold_runs_json(elements, heading),
    }


def _page_lines(doc: Document, page: Page, thresholds: Thresholds) -> list[Line]:
    """The page's lines without its footnotes. A page with no rule has no footnote apparatus to protect, so when its
    small trailing lines are pinpoint rows (a table set a point under body size) the whole page is read."""
    elements = doc.page_elements(page.number)
    leading, body, trailing = split_page_regions(elements, thresholds.apparatus_ceiling, page.footnote_rule_top)
    lines = [line for line in leading + body if line.text]
    if page.footnote_rule_top is None and any(_ends_in_pinpoint_span(line) for line in trailing):
        lines = [line for line in group_lines(elements) if line.text]
    return merge_split_pinpoint_rows(lines)


def set_table_of_contents(doc: Document, md: Metadata, thresholds: Thresholds) -> None:
    """Set `table_of_contents`: one entry per row, in reading order, from every table in the document.

    A judgment with several sets of reasons can print a table for each, so every page is read. The field is boxed on
    the first page's entries, and unverified when no entry is found."""
    court = md.fields.get("court")
    scan = _Scan(high_court=court is not None and _HIGH_COURT in str(court.value).upper())
    for page in doc.pages:
        scan.read_page(_page_lines(doc, page, thresholds), page.width)
    if scan.entries:
        md.set("table_of_contents", scan.entries, scan.field_lines())
    else:
        md.set("table_of_contents", None)
