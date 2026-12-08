"""The stage records written as the JSON dicts of the output: boxes rounded to two places, empty optional fields left out."""
from __future__ import annotations

from typing import Sequence

from .footnote_blocks import Footnote
from .footnote_markers import Marker
from .paragraphs.records import Paragraph


def box(bbox: Sequence[float] | None) -> list[float] | None:
    """A box as a list rounded to two places, or None."""
    return [round(value, 2) for value in bbox] if bbox else None


def _page_boxes(boxes: list[dict]) -> list[dict]:
    return [{"page": entry["page"], "bbox": box(entry["bbox"])} for entry in boxes]


def _with_style_runs(out: dict, italic_runs: list[dict] | None, bold_runs: list[dict] | None) -> dict:
    if italic_runs:
        out["italic_runs"] = italic_runs
    if bold_runs:
        out["bold_runs"] = bold_runs
    return out


def quote_json(quote: dict) -> dict:
    out = {"text": quote["text"], "boxes": _page_boxes(quote["boxes"])}
    return _with_style_runs(out, quote.get("italic_runs"), quote.get("bold_runs"))


def paragraph_json(paragraph: Paragraph) -> dict:
    out = {
        "number": paragraph.number,
        "pages": paragraph.pages,
        "boxes": _page_boxes(paragraph.boxes),
        "text": paragraph.text,
        "marker_ids": paragraph.marker_ids,
        "quotes": [quote_json(quote) for quote in paragraph.quotes],
    }
    _with_style_runs(out, paragraph.italic_runs, paragraph.bold_runs)
    if paragraph.synthetic:
        out["synthetic"] = True
    if paragraph.printed_number is not None:
        out["printed_number"] = paragraph.printed_number
    return out


def heading_json(heading: dict) -> dict:
    out = {
        "text": heading["text"],
        "page": heading["page"],
        "bbox": box(heading["bbox"]),
        "before_paragraph": heading["before_paragraph"],
    }
    return _with_style_runs(out, heading.get("italic_runs"), heading.get("bold_runs"))


def marker_json(marker: Marker) -> dict:
    return {
        "id": marker.id,
        "number": marker.number,
        "page": marker.page,
        "marker_bbox": box(marker.marker_bbox),
        "anchor_bbox": box(marker.anchor_bbox),
        "anchor_text": marker.anchor_text,
        "paragraph": marker.paragraph,
        "char_offset": marker.char_offset,
    }


def footnote_json(footnote: Footnote) -> dict:
    out = {
        "number": footnote.number,
        "page": footnote.page,
        "bbox": box(footnote.bbox),
        "line_boxes": [box(line_box) for line_box in footnote.line_boxes],
        "text": footnote.text,
        "spans_pages": footnote.spans_pages,
        "referenced_by": footnote.referenced_by,
        "boxes": _page_boxes(footnote.boxes),
    }
    return _with_style_runs(out, footnote.italic_runs, footnote.bold_runs)
