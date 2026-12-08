"""The ledger's owners: every output item that claims a region of a page, and the rule that picks one owner per span."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Sequence

from .geometry import provenance_boxes

PageBox = tuple[int, Sequence[float]]
EQUAL_AREA_SLACK = 1e-6


@dataclass
class Item:
    key: str
    kind: str  # "marker", "body" or "metadata"
    boxes: list[PageBox]
    text: Optional[str] = None
    leading_token: Optional[str] = None  # the printed number the item's text leaves out


def round_box(bbox: Sequence[float]) -> list[float]:
    return [round(v, 2) for v in bbox]


def box_area(bbox: Sequence[float]) -> float:
    return max(bbox[2] - bbox[0], 0.0) * max(bbox[3] - bbox[1], 0.0)


def _paragraph_leading_token(paragraph: dict) -> Optional[str]:
    if paragraph.get("synthetic"):
        return None
    return (paragraph.get("printed_number") or paragraph["number"]).lower()


def _page_boxes(boxes: list[dict]) -> list[PageBox]:
    return [(box["page"], box["bbox"]) for box in boxes]


def _body_items(result: dict) -> list[Item]:
    items = [Item(f"paragraph [{p['number']}]", "body", _page_boxes(p["boxes"]), p["text"], _paragraph_leading_token(p))
             for p in result["paragraphs"]]
    items += [Item(f"preamble {i}", "body", _page_boxes(block["boxes"]), block["text"])
              for i, block in enumerate(result.get("preamble") or [], 1)]
    items += [Item(f"heading on page {h['page']}", "body", [(h["page"], h["bbox"])], h["text"])
              for h in result["headings"]]
    items += [Item(f"footnote {f['number']}", "body", _page_boxes(f["boxes"]), f["text"], str(f["number"]))
              for f in result["footnotes"]]
    # A numbered appendix's one box is a title line that a heading already owns.
    # An unnumbered appendix boxes its title line but keeps the title out of `text`.
    items += [Item(f"appendix {i}", "body", _page_boxes(a["boxes"]), f"{a['title']} {a['text']}")
              for i, a in enumerate(result["appendices"], 1) if not a["numbered"]]
    return items


def value_boxes(value: object) -> list[PageBox]:
    """Every (page, box) inside a metadata value. `reasons`, the table of contents and similar fields box each
    entry in the value itself and have no provenance entry."""
    found: list[PageBox] = []
    if isinstance(value, dict):
        bbox = value.get("bbox")
        if isinstance(value.get("page"), int) and isinstance(bbox, (list, tuple)) and len(bbox) == 4:
            found.append((value["page"], list(bbox)))
        for inner in value.values():
            found += value_boxes(inner)
    elif isinstance(value, list):
        for inner in value:
            found += value_boxes(inner)
    return found


def _metadata_items(metadata: dict) -> list[Item]:
    provenance = metadata.get("provenance", {})
    keys = [k for k in metadata if k not in ("provenance", "unverified")] + [k for k in provenance if k not in metadata]
    items = []
    for key in keys:
        boxes = (provenance_boxes(provenance[key]) if key in provenance else []) + value_boxes(metadata.get(key))
        if boxes:
            items.append(Item(f"metadata {key}", "metadata", boxes))
    return items


def collect_items(result: dict) -> list[Item]:
    """Every marker, body item and metadata field of the result that claims part of a page."""
    markers = [Item(f"marker {m['id']}", "marker", [(m["page"], m["marker_bbox"])])
               for m in result["footnote_markers"] if m.get("marker_bbox")]
    return markers + _body_items(result) + _metadata_items(result["metadata"])


def resolve_owner(hits: dict[int, float], items: list[Item]) -> tuple[Optional[int], bool]:
    """(owner, claimed_twice) from {item index: area of its smallest box holding the span}.

    A marker wins. Otherwise the tightest box owns the span, and two items with equally tight boxes claim it twice
    unless both are metadata fields (views of the same front-page text)."""
    if not hits:
        return None, False
    markers = [j for j in hits if items[j].kind == "marker"]
    if markers:
        return min(markers), False
    tightest = min(hits.values())
    tied = sorted(j for j, area in hits.items() if area <= tightest + EQUAL_AREA_SLACK)
    tied.sort(key=lambda j: items[j].kind != "body")
    twice = len(tied) > 1 and any(items[j].kind == "body" for j in tied)
    return tied[0], twice
