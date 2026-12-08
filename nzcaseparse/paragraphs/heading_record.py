"""The record of a section heading, built from the printed lines it was read from."""
from __future__ import annotations

import re
from typing import Protocol, Sequence

from ..elements import BBox, Element, bbox_union
from ..style_runs import bold_runs_json, italic_runs_json


class HeadingPart(Protocol):
    """A printed line, or a paragraph's member line: anything with a page, a box, text and spans."""
    page: int
    text: str
    elements: list[Element]

    @property
    def bbox(self) -> BBox: ...


def heading_record(parts: Sequence[HeadingPart], before_paragraph: str | None) -> dict:
    """The heading's `text` (the lines joined, whitespace collapsed), `page` and `bbox` (the first line's page, a
    box over every line), `before_paragraph` (the number of the paragraph that follows, once known) and its
    italic and bold runs."""
    text = re.sub(r"\s+", " ", " ".join(part.text for part in parts)).strip()
    elements = [element for part in parts for element in part.elements]
    return {
        "text": text,
        "page": parts[0].page,
        "bbox": bbox_union([part.bbox for part in parts]),
        "before_paragraph": before_paragraph,
        "italic_runs": italic_runs_json(elements, text),
        "bold_runs": bold_runs_json(elements, text),
    }
