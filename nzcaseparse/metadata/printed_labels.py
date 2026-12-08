"""The label each of the four front-page fields was printed under, kept as printed."""
from __future__ import annotations

from .label_blocks import LabelScan
from .model import Metadata

FIELD_BY_BLOCK = {"hearing": "hearing_date", "court": "coram", "counsel": "counsel", "judgment": "judgment_date"}


def set_printed_labels(md: Metadata, scan: LabelScan) -> None:
    """Set `labels`: for each of `hearing_date`, `coram`, `counsel` and `judgment_date` that has a value, the label
    its block opened under ("Court", "Bench", "Effective date of judgment"). A field printed with no label of its
    own gets no entry. With no entries the field is left out and is not in `unverified`."""
    labels = {FIELD_BY_BLOCK[key]: block.label for key, block in scan.blocks.items()
              if block.label and FIELD_BY_BLOCK.get(key) in md.fields}
    if labels:
        md.set("labels", {name: labels[name] for name in FIELD_BY_BLOCK.values() if name in labels})
