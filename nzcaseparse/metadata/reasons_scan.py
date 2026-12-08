"""Finds the header of every block of separate reasons in a judgment, with who it names and who it says wrote it."""
from __future__ import annotations

from dataclasses import dataclass

from ..elements import BBox, Document, bbox_union
from ..layout import Line, group_lines, merge_split_pinpoint_rows
from ..patterns import PARA_MARKER
from .headings import BRACKETED_ASIDE, GIVEN_BY
from .judges import split_judges
from .line_after import line_after
from .model import Metadata
from .reasons_disposition_header import read_disposition_header
from .reasons_header import INDENT_TOLERANCE, HeaderRead, read_named_header


@dataclass
class HeaderBlock:
    """One block's header: who it names, who wrote it, where it is, and where to start looking for its first paragraph."""
    judges: list[str]
    given_by: list[str]
    given_by_page: int | None
    given_by_bbox: BBox | None
    page: int
    bbox: BBox
    annotation: str | None
    search_page: int
    search_index: int
    heading: str = ""


def reasons_page_lines(doc: Document) -> dict[int, list[Line]]:
    """Each page's non-blank lines with split "[n]" pinpoint rows merged back, so a table of contents' stray "[n]"
    is never read as a paragraph marker."""
    return {page.number: merge_split_pinpoint_rows([line for line in group_lines(doc.page_elements(page.number))
                                                    if line.text])
            for page in doc.pages}


def _body_left(doc: Document) -> float | None:
    """The left edge of the leftmost line that opens with a paragraph marker, or None."""
    return min((line.x0 for page in doc.pages for line in group_lines(doc.page_elements(page.number))
                if PARA_MARKER.match(line.text)), default=None)


def scan_reasons_headers(doc: Document, md: Metadata, pages: dict[int, list[Line]]) -> list[HeaderBlock]:
    """Every block header in the document, in reading order. A judge-list header must sit at the body's left margin;
    a disposition heading is centred and skips that test."""
    body_left = _body_left(doc)
    blocks: list[HeaderBlock] = []
    for page in doc.pages:
        page_lines = pages[page.number]
        taken_as_wrap: set[int] = set()
        for index, line in enumerate(page_lines):
            if id(line) in taken_as_wrap:
                continue
            header = read_named_header(page_lines, index)
            if header is not None:
                if body_left is not None and abs(line.x0 - body_left) > INDENT_TOLERANCE:
                    continue
            else:
                header = read_disposition_header(page_lines, index, md)
                if header is None:
                    continue
            if header.wrap_line is not None:
                taken_as_wrap.add(id(header.wrap_line))
            blocks.append(_build_block(doc, page_lines, index, page.number, header))
    return blocks


def _build_block(doc: Document, page_lines: list[Line], index: int, page_number: int,
                 header: HeaderRead) -> HeaderBlock:
    line = page_lines[index]
    header_lines = [line] + ([header.wrap_line] if header.wrap_line is not None else [])
    after = index + (1 if header.wrap_line is not None else 0)
    attribution = _find_attribution(doc, page_lines, after, page_number, header_lines)
    heading = " ".join(member.text for member in header_lines)
    given_by_page = given_by_bbox = None
    if attribution is not None:
        given_by = split_judges(GIVEN_BY.match(attribution.text).group(1))
        header_lines.append(attribution)
        given_by_page, given_by_bbox = attribution.page, tuple(round(v, 2) for v in attribution.bbox)
    else:
        given_by = header.inline_given_by or list(header.judges)
    return HeaderBlock(header.judges, given_by, given_by_page, given_by_bbox, line.page,
                       tuple(round(v, 2) for v in bbox_union([member.bbox for member in header_lines])),
                       header.annotation, page_number, index, heading)


def _find_attribution(doc: Document, page_lines: list[Line], after: int, page_number: int,
                      header_lines: list[Line]) -> Line | None:
    """The "(Given by X)" line under a header, past the running footer and over a page break. A bracketed sub-heading
    between them ("(Costs)") is taken into `header_lines` and the line after it is tried."""
    candidate = line_after(doc, page_lines, after, page_number)
    if candidate is not None and GIVEN_BY.match(candidate.text):
        return candidate
    if candidate is None or not BRACKETED_ASIDE.match(candidate.text):
        return None
    beyond = page_lines[after + 2] if after + 2 < len(page_lines) else None
    if beyond is not None and GIVEN_BY.match(beyond.text):
        header_lines.append(candidate)
        return beyond
    return None
