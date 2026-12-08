"""The "SUMMARY OF REASONS" heading a multi-judgment judgment prints ahead of its first paragraph."""
from __future__ import annotations

import re

from ..elements import Document
from ..layout import group_lines
from .headings import GIVEN_BY
from .model import Metadata

SUMMARY_OF_REASONS_HEADING = re.compile(r"^SUMMARY\s+OF\s+(?:REASONS|RESULT)\b")


def set_summary_of_reasons_heading(doc: Document, md: Metadata, max_pages: int = 5) -> None:
    """Set `summary_of_reasons_heading` ({"heading", "given_by"}) from the first heading found in the first
    `max_pages` pages, boxed on the heading and on its "(Given by X)" line when that is the next line.
    With no heading the field is not set."""
    for page in doc.pages[:max_pages]:
        lines = [line for line in group_lines(doc.page_elements(page.number)) if line.text]
        for index, line in enumerate(lines):
            if not SUMMARY_OF_REASONS_HEADING.match(line.text):
                continue
            boxed = [line]
            given_by = None
            following = lines[index + 1] if index + 1 < len(lines) else None
            attribution = GIVEN_BY.match(following.text) if following else None
            if attribution:
                boxed.append(following)
                given_by = attribution.group(1)
            md.set("summary_of_reasons_heading", {"heading": line.text, "given_by": given_by}, boxed)
            return
