"""The bare "JUDGMENT OF THE COURT" heading that opens a judgment's order, found on a page and given its own field."""
from __future__ import annotations

from dataclasses import dataclass

from ..layout import Line
from .headings import DISPOSITION_HEADING
from .model import Metadata

_WRAP_GAP_RATIO = 0.5  # a wrapped heading's own lines touch; the order sits about two line heights below


@dataclass
class FoundHeading:
    line: Line  # the heading, both lines of it if it wrapped
    next_index: int  # index in the page's lines of the first line after it


def find_disposition_heading(page_lines: list[Line]) -> FoundHeading | None:
    """The first line that is a disposition heading, joined with the line below it when the heading wrapped."""
    for index, line in enumerate(page_lines):
        if DISPOSITION_HEADING.match(line.text):
            following = page_lines[index + 1] if index + 1 < len(page_lines) else None
            if following is not None and _is_wrapped_part(line, following):
                return FoundHeading(Line(page=line.page, elements=line.elements + following.elements), index + 2)
            return FoundHeading(line, index + 1)
    return None


def _is_wrapped_part(heading: Line, following: Line) -> bool:
    """True when `following` sits touching the heading and is set in the same weight."""
    gap = following.bbox[1] - heading.bbox[3]
    height = heading.bbox[3] - heading.bbox[1]
    return gap <= height * _WRAP_GAP_RATIO and following.is_bold == heading.is_bold


def set_disposition_heading(md: Metadata, heading: Line | None) -> None:
    """Set `disposition_heading`, or mark it unverified when there is no heading.

    A heading already boxed as `given_by` keeps its value and gets no box of its own."""
    if heading is None:
        md.set("disposition_heading", None)
        return
    given_by = md.fields.get("given_by")
    is_duplicate = given_by is not None and any(
        box["page"] == heading.page and tuple(box["bbox"]) == tuple(heading.bbox) for box in given_by.boxes)
    md.set("disposition_heading", heading.text, None if is_duplicate else [heading])
