"""A block of reasons that opens with a disposition heading instead of a judge list: "REASONS OF THE COURT",
"JUDGMENT OF THE COURT ON COSTS", or a bare "REASONS"."""
from __future__ import annotations

import re

from ..layout import Line
from .headings import JUDGMENT_HEADING
from .judge_list_line import split_judge_list_line
from .judges import split_judges
from .model import Metadata
from .reasons_header import HeaderRead

_DELIVERED_BY_TAIL = re.compile(r"\bDELIVERED\s+BY\b\s*(.*)$", re.I)
_DELIVERED_BY_LINE = re.compile(r"^DELIVERED\s+BY\s+(.+)$", re.I)
_BOX_SLACK = 0.5  # pt


def boxed_heading_keys(md: Metadata) -> set[tuple[int, tuple]]:
    """(page, box) of every line `given_by` and `disposition_heading` already box."""
    return {(box["page"], tuple(box["bbox"]))
            for name in ("given_by", "disposition_heading") if name in md.fields
            for box in md.fields[name].boxes}


def _inside_disposition_heading(line: Line, md: Metadata) -> bool:
    """A line lying inside the box of the disposition heading, which can be two lines (heading and subtitle)."""
    field = md.fields.get("disposition_heading")
    return field is not None and any(
        box["page"] == line.page and line.bbox[0] >= box["bbox"][0] - _BOX_SLACK
        and line.bbox[1] >= box["bbox"][1] - _BOX_SLACK and line.bbox[2] <= box["bbox"][2] + _BOX_SLACK
        and line.bbox[3] <= box["bbox"][3] + _BOX_SLACK
        for box in field.boxes)


def read_disposition_header(page_lines: list[Line], index: int, md: Metadata) -> HeaderRead | None:
    """Read `page_lines[index]` as a capitals disposition heading that opens a block of reasons. None when it is
    not one, or is the heading `given_by` and `disposition_heading` already box. `judges` can be empty: a bare
    heading that names no one."""
    line = page_lines[index]
    if not (line.text.isupper() and JUDGMENT_HEADING.match(line.text)):
        return None
    if (line.page, tuple(line.bbox)) in boxed_heading_keys(md) or _inside_disposition_heading(line, md):
        return None
    clause = (JUDGMENT_HEADING.match(line.text).group(1) or "").strip()
    if clause.upper().startswith("THE COURT"):
        inline_given_by, wrap_line = _read_court_writer(page_lines, index)
        return HeaderRead(["the Court"], None, inline_given_by, wrap_line)
    if clause:
        return HeaderRead(split_judges(clause))
    return HeaderRead(_judges_of_bare_heading(md))


def _read_court_writer(page_lines: list[Line], index: int) -> tuple[list[str], Line | None]:
    """The writer a "THE COURT" heading names after DELIVERED BY: on the heading line, ending it with the names on
    the next line, or wholly on the next line."""
    line = page_lines[index]
    following = page_lines[index + 1] if index + 1 < len(page_lines) else None
    tail = _DELIVERED_BY_TAIL.search(line.text)
    line_below = _DELIVERED_BY_LINE.match(following.text) if following else None
    if not tail:
        if line_below and split_judge_list_line(line_below.group(1).strip()):
            return split_judges(line_below.group(1).strip()), following
        return [], None
    writer = tail.group(1).strip()
    wrap_line = None
    if not writer and following is not None and split_judge_list_line(following.text):
        writer, wrap_line = following.text, following
    return (split_judges(writer) if writer else []), wrap_line


def _judges_of_bare_heading(md: Metadata) -> list[str]:
    """Who a bare "REASONS" heading belongs to. With a summary of reasons the block is unsigned, so no one. After
    an individual's own heading, that individual. Otherwise the court's panel, or the one who gave the judgment."""
    summary = md.fields.get("summary_of_reasons_heading")
    if summary is not None and summary.value:
        return []
    judgment_type = md.fields.get("judgment_type")
    given_by = md.fields["given_by"].value if "given_by" in md.fields else None
    if judgment_type is not None and judgment_type.value == "individual" and given_by:
        return split_judges(given_by)
    coram = md.fields["coram"].value if "coram" in md.fields else None
    return coram or ([given_by] if given_by else [])
