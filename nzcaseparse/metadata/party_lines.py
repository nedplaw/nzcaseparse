"""Builds lines for the text of a party's name and tells where one printed name ends and the next begins."""
from __future__ import annotations

from ..elements import Element, bbox_union
from ..layout import Line, continues


def synthetic_line(source: Line, text: str) -> Line:
    """A line carrying `text` with the source line's box and font size.

    The size is kept because `continues` measures the next line's gap against it."""
    size = max((e.size or 0.0) for e in source.elements) if source.elements else None
    font = next((e.font for e in source.elements if e.font), None)
    element = Element(page=source.page, bbox=source.bbox, text=text, size=size or None, font=font)
    return Line(page=source.page, elements=[element])


def synthetic_span(lines: list[Line], text: str) -> Line:
    """One line carrying `text`, boxed over those of `lines` on the first line's page."""
    first_page = [line for line in lines if line.page == lines[0].page]
    box = bbox_union([line.bbox for line in first_page])
    size = max((e.size or 0.0) for line in first_page for e in line.elements) or None
    return Line(page=lines[0].page, elements=[Element(page=lines[0].page, bbox=box, text=text, size=size)])


def push_name_line(name_groups: list[list[Line]], line: Line) -> None:
    """Add `line` to the last group of name lines, or start a new group if it does not continue that group."""
    if name_groups and continues(name_groups[-1][-1], line):
        name_groups[-1].append(line)
    else:
        name_groups.append([line])
