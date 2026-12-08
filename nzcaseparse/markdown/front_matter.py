"""Everything above paragraph [1]: notices, title, tables, order, contents and the page-1 footer."""
from __future__ import annotations

import re

from .contents import render_contents
from .front_tables import render_intituling, render_labels, render_parties
from .inline import escape, styled
from .order_banner import render_order_banner
from .title import case_title


def _render_suppression(lines: list[str], metadata: dict) -> None:
    first = metadata.get("suppression_banner")
    if first:
        lines.append(f"**SUPPRESSION ORDER:** {escape(first)}")
        lines.append("")
    for banner in metadata.get("suppression_banners") or []:
        text = banner.get("text") if isinstance(banner, dict) else banner
        if text and text != first:
            lines.append(f"**SUPPRESSION ORDER:** {escape(text)}")
            lines.append("")


def _render_intituling_clauses(lines: list[str], metadata: dict) -> None:
    for clause in metadata.get("intituling_heading") or []:
        if clause.get("text"):
            label = f"**{escape(clause['label'])}** " if clause.get("label") else ""
            lines.append(f"{label}{escape(clause['text'])}")
            lines.append("")


def _render_editorial_note(lines: list[str], metadata: dict) -> None:
    if metadata.get("editorial_note"):
        lines.append(f"**{escape(metadata['editorial_note'])}**")
        lines.append("")


def _render_hearing_place(lines: list[str], metadata: dict) -> None:
    if metadata.get("hearing_place"):
        lines.append(f"*{escape(metadata['hearing_place'])}*")
        lines.append("")


INDEX_ROW = re.compile(r"^(.*?)\s*(\[\d{1,4}\](?:\s*[-–]\s*\[\d{1,4}\])?)$")


def _render_reasons_index(lines: list[str], metadata: dict) -> None:
    """The table a multi-judgment judgment prints under "REASONS": one row per set of reasons, the judges as
    printed on the left and the paragraph it starts at on the right, under the printed "Para No". An entry read
    before its row text was recorded has nothing to print."""
    entries = [e for e in metadata.get("reasons_index") or [] if e.get("text")]
    if not entries:
        return
    printed = entries[0].get("heading") or []
    title = next((h for h in printed if h.strip().upper() == "REASONS"), None)
    column = next((h for h in printed if h.strip().upper() != "REASONS"), "")
    if title:
        lines.append(f"## {escape(title)}")
        lines.append("")
    lines.append(f"| | {escape(column)} |" if column else "| | |")
    lines.append("|---|---|")
    for entry in entries:
        match = INDEX_ROW.match(entry["text"].strip())
        judges, paragraph = (match.group(1), match.group(2)) if match else (entry["text"].strip(), "")
        lines.append(f"| {escape(judges)} | {escape(paragraph)} |".replace("|  |", "| |"))
    lines.append("")


def _render_footer(lines: list[str], metadata: dict) -> None:
    """The page-1 footer as printed, closing the front matter, with a rule under it."""
    if metadata.get("footer"):
        lines.append(escape(str(metadata["footer"])))
        lines.append("")
        lines.append("---")
        lines.append("")


def render_front_matter(lines: list[str], metadata: dict, contents_in_body: bool = False) -> None:
    """In printed order: notices, title, court and parties, labels, disposition heading, order
    banner, contents, footer. `judgment_type` is the parser's own classification and is never shown."""
    _render_suppression(lines, metadata)
    lines.append(f"# {escape(case_title(metadata))}")
    lines.append("")
    render_intituling(lines, metadata)
    render_parties(lines, metadata)
    _render_intituling_clauses(lines, metadata)
    _render_editorial_note(lines, metadata)
    _render_hearing_place(lines, metadata)
    render_labels(lines, metadata)

    if metadata.get("disposition_heading"):
        lines.append(f"**{escape(metadata['disposition_heading'])}**")
        lines.append("")
    if metadata.get("order_banner"):
        render_order_banner(lines, metadata)
    _render_reasons_index(lines, metadata)
    if not contents_in_body:
        render_contents(lines, metadata.get("table_of_contents") or [])
    _render_footer(lines, metadata)
