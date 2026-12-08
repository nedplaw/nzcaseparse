"""What the paragraph stage needs from the metadata stage: the boxes of everything it must not read as body text."""
from __future__ import annotations

from dataclasses import dataclass

from .metadata.model import Metadata
from .paragraphs.heading_shape import OrderBanner


@dataclass
class TagInputs:
    toc_entries: list[dict]
    toc_headings: list[str]
    order_banner: list[OrderBanner] | None  # the order banner's boxes, then the reasons index's rows
    suppression_banners: list[OrderBanner] | None
    toc_boxes: list[OrderBanner]
    reasons_header_boxes: list[OrderBanner]


def read_tag_inputs(md: Metadata) -> TagInputs:
    """The table of contents, the banners, the reasons headers and the front-page note, as (page, box) pairs."""
    toc_field = md.fields.get("table_of_contents")
    toc_entries = toc_field.value if toc_field else []
    return TagInputs(
        toc_entries=toc_entries,
        toc_headings=[entry["heading"] for entry in toc_entries],
        order_banner=_order_banner_boxes(md),
        suppression_banners=_suppression_boxes(md),
        toc_boxes=[(entry["page"], tuple(entry["bbox"])) for entry in toc_entries if entry.get("bbox")],
        reasons_header_boxes=_reasons_header_boxes(md),
    )


def _order_banner_boxes(md: Metadata) -> list[OrderBanner] | None:
    """One box per page the banner touches (it can wrap across a page break), then each row of the judges' index,
    which is front matter too."""
    banner = md.fields.get("order_banner")
    boxes = [(box["page"], box["bbox"]) for box in banner.boxes] if banner and banner.boxes else None
    index = md.fields.get("reasons_index")
    index_boxes = [(entry["page"], tuple(entry["bbox"])) for entry in (index.value or [])] if index else []
    return (boxes or []) + index_boxes if index_boxes else boxes


def _suppression_boxes(md: Metadata) -> list[OrderBanner] | None:
    field = md.fields.get("suppression_banners")
    return [(banner["page"], banner["bbox"]) for banner in field.value] if field and field.value else None


def _reasons_header_boxes(md: Metadata) -> list[OrderBanner]:
    """The front-page note, each judges'-index row, and each reasons block's header line and "(Given by ...)" line."""
    boxes: list[OrderBanner] = []
    note = md.fields.get("coram_note")
    if note is not None and note.bbox:
        boxes.append((note.page, tuple(note.bbox)))
    index = md.fields.get("reasons_index")
    for entry in index.value if index is not None and index.value else []:
        boxes.append((entry["page"], tuple(entry["bbox"])))
    reasons = md.fields.get("reasons")
    for block in reasons.value if reasons is not None and reasons.value else []:
        for page, bbox in ((block.get("page"), block.get("bbox")), (block.get("given_by_page"), block.get("given_by_bbox"))):
            if page and bbox:
                boxes.append((page, tuple(bbox)))
    return boxes
