"""Headings, paragraphs and the footnote definitions that follow them."""
from __future__ import annotations

from .contents import render_contents
from .footnotes import render_definitions
from .heading_levels import heading_level, heading_text
from .inline import escape, render_paragraph_text, styled


def reasons_headings(metadata: dict) -> dict[str, tuple[str, str | None]]:
    """`{start paragraph: (heading, given-by line)}` for each block of reasons whose heading the PDF prints.
    The heading is the printed text ("REASONS", "GLAZEBROOK J", "WINKELMANN CJ, O'REGAN, WILLIAMS AND KOS JJ");
    "(Given by X)" follows it only when the PDF printed that line. A block the parser had to build (no heading of
    its own) and a block read before headings were recorded print nothing: the Markdown never names a panel the
    PDF does not."""
    out = {}
    for block in metadata.get("reasons") or []:
        heading, start = block.get("heading"), block.get("start_paragraph")
        if block.get("synthetic") or not heading or start is None:
            continue
        writer = " and ".join(block.get("given_by") or []) if block.get("given_by_page") is not None else ""
        out[start] = (escape(heading), f"(Given by {escape(writer)})" if writer else None)
    return out


def _render_summary_heading(lines: list[str], metadata: dict) -> None:
    """The "SUMMARY OF RESULT" / "SUMMARY OF REASONS" heading, with its "(Given by X)" line when printed."""
    summary = metadata.get("summary_of_reasons_heading")
    if not summary or not summary.get("heading"):
        return
    lines.append(f"## {escape(summary['heading'])}")
    lines.append("")
    if summary.get("given_by"):
        lines.append(f"*(Given by {escape(str(summary['given_by']))})*")
        lines.append("")


def _page_position(record: dict) -> tuple[int, float]:
    box = record["boxes"][0] if "boxes" in record else record
    return (box["page"], box["bbox"][1])


def _render_headings(lines: list[str], before: list[dict], headings: list[dict]) -> None:
    """A preamble block (it has `boxes`) prints as text; a heading prints at its level."""
    for record in before:
        if "boxes" in record:
            lines.append(styled(record["text"], record))
        else:
            lines.append(f"{'#' * heading_level(record, headings)} {heading_text(record)}")
        lines.append("")


def _marker_points(paragraph: dict, markers_by_id: dict[str, dict],
                   cited_in: dict[int, str]) -> list[tuple[int, int]]:
    points = []
    for marker_id in paragraph.get("marker_ids") or []:
        marker = markers_by_id.get(marker_id)
        if not marker:
            continue
        cited_in.setdefault(marker["number"], paragraph["number"])
        if marker.get("char_offset") is not None:
            points.append((marker["char_offset"], marker["number"]))
    return points


def render_body(lines: list[str], doc: dict, metadata: dict, contents: dict[str, list[dict]] | None = None) -> tuple[set[int], dict[int, str]]:
    """Writes headings and paragraphs, each followed by the footnotes whose marker sits in it.
    Returns the footnotes written (by `id()`) and, per footnote number, the paragraph citing it."""
    markers_by_id = {m["id"]: m for m in doc.get("footnote_markers") or []}
    footnotes_by_number: dict[int, dict] = {}
    for footnote in doc.get("footnotes") or []:
        footnotes_by_number.setdefault(footnote["number"], footnote)
    placed: set[int] = set()
    cited_in: dict[int, str] = {}
    block_headings = reasons_headings(metadata)
    headings = doc.get("headings") or []
    headings_by_paragraph: dict[str, list[dict]] = {}
    for heading in headings:
        headings_by_paragraph.setdefault(heading["before_paragraph"], []).append(heading)

    preamble = list(doc.get("preamble") or [])
    summary_pending = True
    for paragraph in doc.get("paragraphs") or []:
        number = paragraph["number"]
        if summary_pending:
            _render_summary_heading(lines, metadata)
            summary_pending = False
        if number in block_headings:
            heading, given_by = block_headings[number]
            lines.append(f"## {heading}")
            lines.append("")
            if given_by:
                lines.append(f"*{given_by}*")
                lines.append("")
        if contents and number in contents:
            render_contents(lines, contents[number])
        before = headings_by_paragraph.get(number, [])
        if preamble:
            before = sorted(before + preamble, key=_page_position)
            preamble = []
        _render_headings(lines, before, headings)

        points = _marker_points(paragraph, markers_by_id, cited_in)
        body = render_paragraph_text(paragraph["text"], paragraph.get("quotes") or [],
                                     paragraph.get("italic_runs") or [], points,
                                     paragraph.get("bold_runs") or [])
        lines.append(f"[{number}]\t{body}")
        lines.append("")
        render_definitions(lines, points, footnotes_by_number, placed)
    return placed, cited_in
