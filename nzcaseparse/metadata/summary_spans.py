"""Where each "SUMMARY OF REASONS" preamble block sits in the document."""
from __future__ import annotations

from ..elements import Document
from ..layout import group_lines
from ..paragraphs.heading_shape import SummarySpan
from .headings import is_boundary
from .summary_of_reasons_heading import SUMMARY_OF_REASONS_HEADING


def summary_of_reasons_spans(doc: Document) -> list[SummarySpan]:
    """One span (start page, start top, end page, end top) per summary block. A span runs from the heading line to
    the next boundary line (the real reasons' own "Table of Contents", say); a summary with no boundary after it
    runs to the end of the document."""
    spans: list[SummarySpan] = []
    start: tuple[int, float] | None = None
    for page in doc.pages:
        for line in group_lines(doc.page_elements(page.number)):
            if start is None:
                if SUMMARY_OF_REASONS_HEADING.match(line.text):
                    start = (page.number, line.top)
            elif is_boundary(line.text):
                spans.append((*start, page.number, line.top))
                start = None
    if start is not None:
        spans.append((*start, doc.pages[-1].number, float("inf")))
    return spans
