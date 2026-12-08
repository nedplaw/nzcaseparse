"""The Table of Contents: where the PDF prints it, under the heading of the reasons it belongs to."""
from __future__ import annotations

from .inline import styled

RUNNING_HEAD = "Table of Contents "


def _without_running_head(entry: dict) -> dict:
    """An entry the page break gave the printed running head ("Table of Contents Similar accounts ..."): the
    head dropped, and the style runs with it, since their offsets counted the head."""
    heading = entry["heading"]
    if not heading.startswith(RUNNING_HEAD) or len(heading) == len(RUNNING_HEAD):
        return entry
    return {**entry, "heading": heading[len(RUNNING_HEAD):], "italic_runs": [], "bold_runs": []}


def render_contents(lines: list[str], entries: list[dict]) -> None:
    if not entries:
        return
    lines.append("## Table of Contents")
    lines.append("")
    for entry in map(_without_running_head, entries):
        lines.append(f"- {styled(entry['heading'], entry)} [{entry['paragraph']}]")
    lines.append("")


def contents_by_block(doc: dict) -> dict[str, list[dict]] | None:
    """`{start paragraph: that block's entries}` when every entry of the Table of Contents falls in the slice of
    a block that starts at a paragraph of this judgment, so printing each slice under its block loses nothing.
    None otherwise (no contents, no blocks, a block starting nowhere, or entries no slice holds): the contents
    then print once, on the front page."""
    metadata = doc.get("metadata") or {}
    entries = metadata.get("table_of_contents") or []
    blocks = metadata.get("reasons") or []
    if not entries or not blocks:
        return None
    numbers = {paragraph["number"] for paragraph in doc.get("paragraphs") or []}
    placed: dict[str, list[dict]] = {}
    for block in blocks:
        start = block.get("start_paragraph")
        if start not in numbers:
            return None
        placed.setdefault(start, []).extend(block.get("table_of_contents") or [])
    if sum(len(slice_) for slice_ in placed.values()) != len(entries):
        return None
    return {start: slice_ for start, slice_ in placed.items() if slice_}
