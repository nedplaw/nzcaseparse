"""The verbatim text behind each metadata field."""
from __future__ import annotations

from .elements import Document
from .verify.geometry import provenance_boxes, spans_in


def add_raw_text(metadata: dict, doc: Document) -> None:
    """Set `raw` on every provenance entry: the spans inside its boxes, joined with spaces. Field values are
    normalised (a coram line becomes a list of judges), so `raw` is what keeps the words the PDF prints."""
    for entry in metadata["provenance"].values():
        spans = spans_in(doc, provenance_boxes(entry))
        entry["raw"] = " ".join(span.text.strip() for span in spans if span.text.strip())
