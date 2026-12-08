"""Per-document font-size thresholds."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from .elements import Document

FOOTNOTE_SIZE_RATIO = 0.92  # at or below this share of body size is footnote apparatus
SUPERSCRIPT_SIZE_RATIO = 0.75  # at or below this share of body size is a candidate in-text marker
_SUBSTANTIAL_SHARE = 0.3  # a size counts as body only if it has this share of the commonest size's spans


@dataclass
class Thresholds:
    body_size: float
    apparatus_ceiling: float
    superscript_ceiling: float

    def is_marker_size(self, size: float | None) -> bool:
        return size is not None and size <= self.superscript_ceiling


def calibrate(doc: Document) -> Thresholds:
    body = modal_body_size([e.size for e in doc.elements if e.size])
    return Thresholds(
        body_size=body,
        apparatus_ceiling=body * FOOTNOTE_SIZE_RATIO,
        superscript_ceiling=body * SUPERSCRIPT_SIZE_RATIO,
    )


def modal_body_size(sizes: list[float]) -> float:
    """The largest size, rounded to 0.1pt, that has at least 30% as many spans
    as the commonest size. Zero if there are no sizes."""
    counts = Counter(round(s, 1) for s in sizes if s)
    if not counts:
        return 0.0
    commonest = max(counts.values())
    return max(size for size, count in counts.items() if count >= commonest * _SUBSTANTIAL_SHARE)
