"""Footnote definitions: after the paragraph that cites them, or in a closing section."""
from __future__ import annotations

from .inline import styled


def footnote_text(footnote: dict) -> str:
    return styled(footnote["text"], footnote)


def render_definitions(lines: list[str], marker_points: list[tuple[int, int]],
                       footnotes_by_number: dict[int, dict], placed: set[int]) -> None:
    """Definitions of the footnotes cited in a paragraph, in text order, once each."""
    for _, number in sorted(marker_points):
        footnote = footnotes_by_number.get(number)
        if footnote is None or id(footnote) in placed:
            continue
        placed.add(id(footnote))
        lines.append(f"[^{number}]: {footnote_text(footnote)}")
        lines.append("")


def render_unplaced_footnotes(lines: list[str], footnotes: list[dict], placed: set[int],
                              cited_in: dict[int, str]) -> None:
    """Footnotes no paragraph cites, as plain labelled lines (a `[^n]:` nothing cites is dropped
    by viewers), with the citing paragraph where it is known."""
    unplaced = sorted((f for f in footnotes if id(f) not in placed), key=lambda f: f["number"])
    if not unplaced:
        return
    lines.append("---")
    lines.append("")
    lines.append("## Footnotes not placed in the text")
    lines.append("")
    for footnote in unplaced:
        number = footnote["number"]
        if number in cited_in:
            label = f"**Footnote {number}** (paragraph [{cited_in[number]}]):"
        else:
            label = f"**Footnote {number}:**"
        lines.append(f"{label} {footnote_text(footnote)}")
        lines.append("")
