"""Solicitor records from the footnote and paragraph stages, merged into the metadata dict as `solicitors` and `copy_to`."""
from __future__ import annotations

from .elements import bbox_union

PUBLIC_KEYS = ("firm or name", "for")


def above_appendix(solicitors: list[dict], appendices: list[dict]) -> list[dict]:
    """The records above the first appendix title. When every record is below it, all are kept."""
    if not appendices:
        return solicitors
    title = appendices[0]["boxes"][0]
    title_position = (title["page"], title["bbox"][1])

    def position(record: dict) -> tuple[int, float]:
        return record["_page"], min(box[1] for box in record["_boxes"]) if record["_boxes"] else 0.0

    above = [record for record in solicitors if position(record) < title_position]
    return above or solicitors


def boxes_provenance(records: list[dict]) -> dict:
    """`page` and `bbox` of the first page the records touch, and `boxes` (one per page) only when they cross a page."""
    per_page: dict[int, list] = {}
    for record in records:
        per_page.setdefault(record["_page"], []).extend(record["_boxes"])
    boxes = [{"page": page, "bbox": bbox_union(per_page[page])} for page in sorted(per_page)]
    provenance = {"page": boxes[0]["page"], "bbox": boxes[0]["bbox"]}
    if len(boxes) > 1:
        provenance["boxes"] = boxes
    return provenance


def _public(record: dict) -> dict:
    return {key: record[key] for key in PUBLIC_KEYS}


def add_solicitors(metadata: dict, records: list[dict]) -> None:
    """Set `solicitors` (de-duplicated on firm and party) and `copy_to` on the metadata dict, each with a provenance
    entry. With no records of a kind the field is left out."""
    copy_to = [record for record in records if record.get("kind") == "copy_to"]
    solicitors = [record for record in records if record.get("kind") != "copy_to"]
    if copy_to:
        metadata["copy_to"] = [_public(record) for record in copy_to]
        metadata.setdefault("provenance", {})["copy_to"] = boxes_provenance(copy_to)
    if not solicitors:
        return
    seen: set[tuple] = set()
    public: list[dict] = []
    for record in solicitors:
        key = tuple(record[name] for name in PUBLIC_KEYS)
        if key not in seen:
            seen.add(key)
            public.append(_public(record))
    metadata["solicitors"] = public
    metadata.setdefault("provenance", {})["solicitors"] = boxes_provenance(solicitors)
