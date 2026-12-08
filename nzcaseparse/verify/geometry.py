"""Shared geometry and tokenising for the verification checks."""
from __future__ import annotations

import re
import unicodedata
from typing import Iterable, Sequence

from ..elements import Document, Element

TOLERANCE = 1.5  # points; a span belongs to a box when its centre is inside the box give or take this much
_TOKEN = re.compile(r"[^\W_]+")


def tokens(text: str) -> list[str]:
    """The runs of letters and digits in `text`, folded to NFKC and lower case. Punctuation, hyphens and whitespace
    never count, so "air-\nconditioning" and "air-conditioning" compare equal and "ﬁ" reads as "fi"."""
    return [token.lower() for token in _TOKEN.findall(unicodedata.normalize("NFKC", text))]


def centre_in(element: Element, page: int, bbox: Sequence[float], tolerance: float = TOLERANCE) -> bool:
    """True when the element is on `page` and its centre lies inside `bbox`, give or take `tolerance`."""
    if element.page != page:
        return False
    centre_x = (element.bbox[0] + element.bbox[2]) / 2
    centre_y = (element.bbox[1] + element.bbox[3]) / 2
    return (bbox[0] - tolerance <= centre_x <= bbox[2] + tolerance
            and bbox[1] - tolerance <= centre_y <= bbox[3] + tolerance)


def spans_in(doc: Document, boxes: Iterable[tuple[int, Sequence[float]]]) -> list[Element]:
    """The document's spans whose centre is inside any of the (page, box) pairs, in the document's order."""
    boxes = list(boxes)
    return [element for element in doc.elements if any(centre_in(element, page, box) for page, box in boxes)]


def provenance_boxes(entry: dict) -> list[tuple[int, list[float]]]:
    """The (page, box) pairs of a provenance entry: its `boxes` when it has any, else its own `page` and `bbox`."""
    if entry.get("boxes"):
        return [(box["page"], list(box["bbox"])) for box in entry["boxes"]]
    return [(entry["page"], list(entry["bbox"]))]


def has_text_layer(doc: Document) -> bool:
    """True when at least one span holds a letter or digit; a scanned PDF has none."""
    return any(tokens(element.text) for element in doc.elements)
