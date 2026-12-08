"""Builds the other_labels field from the secondary labels the label scan found, such as "Reissued:" or "Further submissions:"."""
from __future__ import annotations

from ..elements import bbox_union
from ..layout import Line
from .label_blocks import LabelScan
from .model import Metadata


def set_other_labels(md: Metadata, scan: LabelScan) -> None:
    """Set `other_labels` to one entry per secondary label, in printed order. With none, the field is left out.

    The field's own box covers the lines of every entry on the first page they appear on."""
    if not scan.secondary:
        return
    entries = []
    all_lines: list[Line] = []
    for entry in scan.secondary:
        entries.append({
            "label": entry.label,
            "value": " ".join(entry.values).strip(),
            "page": entry.lines[0].page,
            "bbox": tuple(round(v, 2) for v in bbox_union([line.bbox for line in entry.lines])),
        })
        all_lines.extend(entry.lines)
    first_page = all_lines[0].page
    md.set("other_labels", entries, [line for line in all_lines if line.page == first_page])
