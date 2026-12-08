"""Defines the structure of fields read from a judgment's front matter, each with the page and box it came from."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from ..elements import BBox, bbox_union
from ..layout import Line


@dataclass
class Field:
    value: object
    page: Optional[int] = None  # page of the first box
    bbox: Optional[BBox] = None  # the first box
    boxes: list[dict] = field(default_factory=list)  # one {"page", "bbox"} per page the source lines touch
    italic_runs: list[dict] = field(default_factory=list)
    bold_runs: list[dict] = field(default_factory=list)


@dataclass
class Metadata:
    fields: dict[str, Field] = field(default_factory=dict)
    unverified: list[str] = field(default_factory=list)  # names of fields the rules could not find

    def set(self, name: str, value, lines: list[Line] | None = None,
            italic_runs: list[dict] | None = None, bold_runs: list[dict] | None = None) -> None:
        """Set a field, boxed by the union of `lines` on each page. An empty value
        marks the field unverified, unless the field already has a value."""
        if value in (None, "", []):
            if name not in self.unverified and name not in self.fields:
                self.unverified.append(name)
            return
        boxes = _boxes_by_page(lines or [])
        self.fields[name] = Field(
            value=value,
            page=boxes[0]["page"] if boxes else None,
            bbox=boxes[0]["bbox"] if boxes else None,
            boxes=boxes,
            italic_runs=italic_runs or [],
            bold_runs=bold_runs or [],
        )

    def to_dict(self) -> dict:
        """Field values, then `provenance` (page and box per boxed field) and `unverified`."""
        out = {name: f.value for name, f in self.fields.items()}
        out["provenance"] = {name: _provenance(f) for name, f in self.fields.items() if f.bbox}
        out["unverified"] = self.unverified
        return out


def _boxes_by_page(lines: list[Line]) -> list[dict]:
    """One union box per page, so a field that runs over a page break never gets a box spanning both pages."""
    by_page: dict[int, list[BBox]] = {}
    for ln in lines:
        by_page.setdefault(ln.page, []).append(ln.bbox)
    return [{"page": page, "bbox": bbox_union(by_page[page])} for page in sorted(by_page)]


def _provenance(f: Field) -> dict:
    entry = {"page": f.page, "bbox": f.bbox}
    if len(f.boxes) > 1:
        entry["boxes"] = f.boxes
    if f.italic_runs:
        entry["italic_runs"] = f.italic_runs
    if f.bold_runs:
        entry["bold_runs"] = f.bold_runs
    return entry
