"""Builds the coram, hearing date and judgment date fields from the blocks of the label scan."""
from __future__ import annotations

import re

from .judges import join_court_lines, split_judges
from .label_blocks import LabelBlock, LabelScan
from .model import Metadata
from .patterns import BARE_DATE

_NUMBERED_JUDGMENT_LABEL = re.compile(r"^Judgment\s*(?:\(No\.?\s*\d+\)|No\.?\s*\(?\d+\)?)$", re.I)
_JUDGMENT_DATE_STAND_IN_LABELS = frozenset({"effective date of judgment", "sentence", "date", "judgment result"})
_HIGH_COURT_STAND_IN_LABELS = frozenset({
    "reasons", "minute", "judgment (results)", "judgment(results)", "sentencing notes", "sentenced", "ruling",
})
_DATE_FIELDS = (("hearing", "hearing_date"), ("judgment", "judgment_date"))


def set_court_and_date_fields(md: Metadata, scan: LabelScan) -> None:
    """Set `coram`, `hearing_date` and `judgment_date` from the scan's blocks, or mark them unverified.

    Two kinds of judgment date are found without a "Judgment:" label, and both change `scan` (the label
    is removed from the secondary labels, or the date is taken off the counsel block) before the fields are set."""
    court_block = scan.blocks.get("court")
    if court_block is not None:
        md.set("coram", split_judges(join_court_lines(court_block.values)), court_block.lines)
    else:
        md.unverified.append("coram")
    if "judgment" not in scan.blocks:
        _judgment_from_stand_in_label(md, scan)
    if "counsel" in scan.blocks and "judgment" not in scan.blocks:
        _judgment_from_date_under_counsel(scan)
    for key, field_name in _DATE_FIELDS:
        block = scan.blocks.get(key)
        md.set(field_name, " ".join(block.values).strip() if block else None, block.lines if block else None)


def _judgment_from_stand_in_label(md: Metadata, scan: LabelScan) -> None:
    """Take the first secondary label that gives the judgment date when there is no "Judgment:" label (such as "Effective date of judgment:")."""
    court = md.fields.get("court")
    stand_ins = _JUDGMENT_DATE_STAND_IN_LABELS
    if court is not None and "HIGH COURT" in str(court.value).upper():
        stand_ins = stand_ins | _HIGH_COURT_STAND_IN_LABELS
    for index, entry in enumerate(scan.secondary):
        label = re.sub(r"\s+", " ", entry.label.strip().lower())
        if label in stand_ins or _NUMBERED_JUDGMENT_LABEL.match(entry.label.strip()):
            del scan.secondary[index]
            scan.blocks["judgment"] = LabelBlock(values=entry.values, lines=entry.lines, label=entry.label.strip())
            return


def _judgment_from_date_under_counsel(scan: LabelScan) -> None:
    """Move a bare date printed as the last line of the counsel block into the judgment block."""
    counsel = scan.blocks["counsel"]
    if len(counsel.values) > 1 and len(counsel.values) == len(counsel.lines) and BARE_DATE.match(counsel.values[-1]):
        scan.blocks["counsel"] = LabelBlock(values=counsel.values[:-1], lines=counsel.lines[:-1], label=counsel.label)
        scan.blocks["judgment"] = LabelBlock(values=[counsel.values[-1]], lines=[counsel.lines[-1]])
