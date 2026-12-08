"""Splits the judgment date into date, time and the on-the-papers flag for the Court of Appeal and the High Court."""
from __future__ import annotations

import re
from dataclasses import replace

from ..layout import Line
from .label_blocks import LabelScan
from .model import Field, Metadata
from .patterns import PAPERS_NOTE

_JUDGMENT_VALUE_WITH_TIME_OR_NOTE = re.compile(
    r"""^(?P<date>\d{1,2}\s+[A-Z][a-z]+\s+\d{4})                        # 18 February 2016
        (?:\s+at\s+(?P<time>\d{1,2}(?:[.:]\d{2})?\s*[ap]\.?m\.?))?      # at 3.00 pm
        (?:\s*\((?P<papers>On\ the\ papers)\):?)?$                      # (On the papers)
    """,
    re.I | re.X)
_PAPERS_IN_BRACKETS = re.compile(r"\(On the papers\)", re.I)
_COURTS_SPLIT = ("COURT OF APPEAL", "HIGH COURT")


def split_judgment_date(md: Metadata, scan: LabelScan, lines: list[Line]) -> None:
    """Split `judgment_date` into the bare date, `judgment_time` and `on_the_papers`, and set the flag from any other sign of a decision on the papers.

    Only the Court of Appeal and the High Court are touched. A decision on the papers has no hearing, so a
    missing `hearing_date` is taken off `unverified` and a hearing value that is only the note becomes the flag."""
    court = md.fields.get("court")
    if court is None or not any(name in str(court.value).upper() for name in _COURTS_SPLIT):
        return
    _split_date_time_and_note(md)
    _flag_from_judgment_label(md, scan)
    _flag_from_other_labels(md)
    _flag_from_hearing_value(md)
    _flag_from_note_line(md, lines)
    if "on_the_papers" in md.fields and "hearing_date" not in md.fields:
        if "hearing_date" in md.unverified:
            md.unverified.remove("hearing_date")


def _split_date_time_and_note(md: Metadata) -> None:
    judgment = md.fields.get("judgment_date")
    if judgment is None:
        return
    match = _JUDGMENT_VALUE_WITH_TIME_OR_NOTE.match(str(judgment.value).strip())
    if not match or not (match.group("time") or match.group("papers")):
        return
    md.fields["judgment_date"] = replace(judgment, value=match.group("date"))
    if match.group("time"):
        md.fields["judgment_time"] = replace(judgment, value=match.group("time"))
    if match.group("papers"):
        md.fields["on_the_papers"] = replace(judgment, value=True)


def _flag_from_judgment_label(md: Metadata, scan: LabelScan) -> None:
    if "on_the_papers" not in md.fields and scan.papers_in_judgment_label and "judgment_date" in md.fields:
        md.fields["on_the_papers"] = replace(md.fields["judgment_date"], value=True)


def _flag_from_other_labels(md: Metadata) -> None:
    """The note can sit under its own label: "Judgment: 16 August 2024" over "Reasons: (On the papers) 26 August 2024"."""
    if "on_the_papers" in md.fields or "other_labels" not in md.fields:
        return
    for entry in md.fields["other_labels"].value:
        if _PAPERS_IN_BRACKETS.search(entry["value"]):
            box = {"page": entry["page"], "bbox": entry["bbox"]}
            md.fields["on_the_papers"] = Field(value=True, page=entry["page"], bbox=entry["bbox"], boxes=[box])
            return


def _flag_from_hearing_value(md: Metadata) -> None:
    hearing = md.fields.get("hearing_date")
    if hearing is None or not PAPERS_NOTE.match(str(hearing.value)):
        return
    del md.fields["hearing_date"]
    if "on_the_papers" not in md.fields:
        md.fields["on_the_papers"] = replace(hearing, value=True)


def _flag_from_note_line(md: Metadata, lines: list[Line]) -> None:
    """A line that is only the note, with no label ("On the papers" under the parties)."""
    if "on_the_papers" in md.fields:
        return
    note = next((line for line in lines if PAPERS_NOTE.match(line.text)), None)
    if note is not None:
        md.set("on_the_papers", True, [note])
