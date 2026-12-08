"""The line that follows a given line on a page, past the running footer and over a page break."""
from __future__ import annotations

from ..elements import Document
from ..footer_lines import FOOTER_SIGNATURE, match_footer_run
from ..layout import Line, group_lines


def line_after(doc: Document, page_lines: list[Line], index: int, page_number: int) -> Line | None:
    """The line after `page_lines[index]` that is not the page's running footer.

    When only the footer is left, the first line of the next page; None at the end of the document."""
    footer = match_footer_run(page_lines)
    footer_ids = {id(line) for line in footer[0]} if footer else set()
    for line in page_lines[index + 1:]:
        if id(line) not in footer_ids and not FOOTER_SIGNATURE.search(line.text):
            return line
    next_page = [line for line in group_lines(doc.page_elements(page_number + 1)) if line.text]
    return next_page[0] if next_page else None
