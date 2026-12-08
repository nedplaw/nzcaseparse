"""Paragraph numbers that the PDF draws as pictures. Hard-coded for [2021] NZSC 110, 
the only known judgment whose paragraph numbers are pictures."""
from __future__ import annotations

from .elements import Element

#  The positions and sizes below, in points, were measured on [2021] NZSC 110.
_IMAGE_X0_RANGE = (105.0, 125.0)
_IMAGE_HEIGHT_RANGE = (9.0, 13.0)
_MIN_IMAGES = 10
_WIDTH_BY_DIGITS = (13.2, 19.2, 25.2)  # one, two, three digits plus brackets
_WIDTH_TOLERANCE = 2.0
_TEXT_MARKER_X0_LIMIT = 135.0
_BODY_SIZE_MIN = 10.0
_DEFAULT_SIZE = 12.0


def number_image_paragraphs(images: dict[int, list[tuple]], elements: list[Element]) -> bool:
    """Add "[n]" elements for margin pictures numbered 1, 2, 3... in reading order.

    `images` maps page number to image boxes. Returns True if elements were
    added, and then `elements` is re-sorted into reading order. Does nothing
    if the text layer has its own "[n]" markers, if there are too few
    pictures, or if any picture's width differs from the width its number
    needs."""
    if _has_text_markers(elements):
        return False
    candidates = _candidate_images(images)
    if len(candidates) < _MIN_IMAGES:
        return False
    if not all(_width_fits(number, box) for number, (_, box) in enumerate(candidates, start=1)):
        return False
    body_sizes = _first_body_size_per_page(elements)
    for number, (page, box) in enumerate(candidates, start=1):
        elements.append(Element(page=page, bbox=tuple(box), text=f"[{number}]",
                                size=body_sizes.get(page, _DEFAULT_SIZE), font="image"))
    elements.sort(key=lambda e: (e.page, e.bbox[1], e.bbox[0]))
    return True


def _has_text_markers(elements: list[Element]) -> bool:
    return any(
        e.x0 < _TEXT_MARKER_X0_LIMIT and e.text.startswith("[") and e.text.endswith("]") and e.text[1:-1].isdigit()
        for e in elements
    )


def _candidate_images(images: dict[int, list[tuple]]) -> list[tuple[int, tuple]]:
    return [
        (page, box)
        for page in sorted(images)
        for box in sorted(images[page], key=lambda b: b[1])
        if _IMAGE_X0_RANGE[0] <= box[0] <= _IMAGE_X0_RANGE[1]
        and _IMAGE_HEIGHT_RANGE[0] <= box[3] - box[1] <= _IMAGE_HEIGHT_RANGE[1]
    ]


def _width_fits(number: int, box: tuple) -> bool:
    expected = _WIDTH_BY_DIGITS[min(len(str(number)), 3) - 1]
    return abs((box[2] - box[0]) - expected) <= _WIDTH_TOLERANCE


def _first_body_size_per_page(elements: list[Element]) -> dict[int, float]:
    sizes: dict[int, float] = {}
    for e in elements:
        if (e.size or 0) >= _BODY_SIZE_MIN:
            sizes.setdefault(e.page, e.size)
    return sizes
