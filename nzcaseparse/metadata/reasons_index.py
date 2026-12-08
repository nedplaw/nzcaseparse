"""The reasons index: the table a multi-judgment judgment prints under "REASONS", one row per set of reasons."""
from __future__ import annotations

import re

from ..elements import Document
from ..layout import Line, group_lines, merge_split_pinpoint_rows
from .model import Metadata
from .reasons_index_entry import match_reasons_index_entry

_BARE_NAME_ROW = re.compile(r"^(.*?)\s*\[(\d{1,4})\]$")
_NAME_SEPARATOR = re.compile(r",|\s+and\s+", re.I)
_JUDGE_SUFFIX = re.compile(r"\s+(?:C?J+)$", re.I)
_BOX_DECIMALS = 2
_HEADING_LINE = re.compile(r"^(?:REASONS|Para\s+No\.?)$", re.I)


def match_bare_name_index_entry(text: str, coram: list[str] | None) -> tuple[list[str], str] | None:
    """A row that names panel members with no judge suffix ("William Young [110]"). Returns (the names, the
    paragraph), or None.

    Every name on the row must be on the panel, so a contents row ("Introduction [1]") never matches."""
    match = _BARE_NAME_ROW.match(text.strip())
    if not match or not coram:
        return None
    panel = {_JUDGE_SUFFIX.sub("", member.strip()).lower() for member in coram}
    names = [name.strip() for name in _NAME_SEPARATOR.split(match.group(1)) if name.strip()]
    if names and all(name.lower() in panel for name in names):
        return names, match.group(2)
    return None


def _entries_on_page(lines: list[Line], coram: list[str] | None) -> tuple[list[dict], list[Line]]:
    """The run of index rows on one page, as entries and the lines they came from. Rows before the first one are
    passed over; the first line after it that is not a row ends the run."""
    entries: list[dict] = []
    row_lines: list[Line] = []
    running = False
    for position, line in enumerate(lines):
        row = match_reasons_index_entry(line.text)
        if row is None and running:
            row = match_bare_name_index_entry(line.text, coram)
        if row is None:
            if running:
                break
            continue
        judges, paragraph = row
        entries.append({"judges": judges, "start_paragraph": paragraph, "page": line.page,
                        "bbox": tuple(round(v, _BOX_DECIMALS) for v in line.bbox), "text": line.text})
        row_lines.append(line)
        running = True
    if entries:
        heading = _printed_heading(lines, lines.index(row_lines[0]))
        if heading:
            entries[0]["heading"] = heading
    return entries, row_lines


def _printed_heading(lines: list[Line], first_row: int) -> list[str]:
    """The "REASONS" and "Para No" lines printed straight above the first row, as printed, in page order."""
    above = lines[max(0, first_row - 2):first_row]
    return [line.text for line in above if _HEADING_LINE.match(line.text.strip())]


def set_reasons_index(doc: Document, md: Metadata, max_pages: int = 5) -> None:
    """Set `reasons_index`: who wrote each set of reasons and the paragraph it starts at, from the first of the first
    `max_pages` pages that has an index row. The run stops at the end of that page. With no row it is unverified."""
    coram = md.fields["coram"].value if "coram" in md.fields else None
    entries: list[dict] = []
    row_lines: list[Line] = []
    for page in doc.pages[:max_pages]:
        lines = merge_split_pinpoint_rows([line for line in group_lines(doc.page_elements(page.number)) if line.text])
        entries, row_lines = _entries_on_page(lines, coram)
        if entries:
            break
    md.set("reasons_index", entries, row_lines)
