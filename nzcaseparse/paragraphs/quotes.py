"""Block quotes inside a paragraph: runs of member lines set at footnote size."""
from __future__ import annotations

from ..calibrate import Thresholds
from ..style_runs import bold_runs_json, italic_runs_json
from .paragraph_text import members_boxes, members_text
from .records import MemberLine


def detect_quotes(members: list[MemberLine], thresholds: Thresholds) -> list[dict]:
    """One record (text, boxes, italic and bold runs) per run of consecutive member lines that are quote lines: set
    at or under the apparatus ceiling, or a quoted provision's sub-heading. The text stays in the paragraph too."""
    quotes: list[dict] = []
    run: list[MemberLine] = []
    for member in members:
        if member.quote_heading or (member.size is not None and member.size <= thresholds.apparatus_ceiling):
            run.append(member)
            continue
        if run:
            quotes.append(_quote_record(run))
        run = []
    if run:
        quotes.append(_quote_record(run))
    return quotes


def _quote_record(run: list[MemberLine]) -> dict:
    text = members_text(run)
    spans = [element for member in run for element in member.elements]
    return {"text": text, "boxes": members_boxes(run),
            "italic_runs": italic_runs_json(spans, text), "bold_runs": bold_runs_json(spans, text)}
