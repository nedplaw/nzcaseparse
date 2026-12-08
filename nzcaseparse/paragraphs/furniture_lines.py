"""Lines of a reasons block's own furniture that are never paragraph prose or section headings: a judge-list header
and the table of contents' title and column header."""
from __future__ import annotations

import re

from ..metadata.judge_list_line import split_judge_list_line
from ..metadata.patterns import TOC_COLUMN_HEADER, TOC_COLUMN_HEADER_ROW
from ..metadata.reasons_header import INLINE_WRITER

HEADER_ROW_MIN_X_FRACTION = 0.6  # of the page width: a column header sits in the right-hand pinpoint column

TOC_TITLE_AND_HEADER = re.compile(
    r"^Table\s+of\s+Contents\s+(?:Para(?:graphs?)?(?:\s+(?:Nos?\.?|Numbers?))?)$", re.I)


def is_judge_heading_line(text: str) -> bool:
    """True when the line is a block of separate reasons' header, a judge list with or without a trailing
    "(DELIVERED BY ...)" writer."""
    return split_judge_list_line(INLINE_WRITER.sub("", text)) is not None


def writer_wraps_to_next_line(text: str, next_text: str | None) -> bool:
    """True when the line is a judge-list header whose inline writer bracket stays open and the next line
    closes it ("(DELIVERED BY WILLIAM" over "YOUNG J)"): that next line belongs to the header."""
    writer = INLINE_WRITER.search(text)
    return bool(
        writer and not writer.group(0).rstrip().endswith(")")
        and next_text and next_text.strip().endswith(")")
        and is_judge_heading_line(text))


def is_toc_furniture_line(text: str, x0: float | None = None, page_width: float | None = None) -> bool:
    """True for a "Table of Contents" heading, a "Para No" column header, or both on one line. A lone
    column-header word ("Para", "No") counts only when it starts in the right-hand column, which needs `x0`
    and `page_width`."""
    stripped = text.strip()
    if stripped.lower() == "table of contents" or TOC_COLUMN_HEADER.match(stripped) \
            or TOC_TITLE_AND_HEADER.match(stripped):
        return True
    return bool(
        TOC_COLUMN_HEADER_ROW.match(stripped) and x0 is not None and page_width
        and x0 > page_width * HEADER_ROW_MIN_X_FRACTION)
