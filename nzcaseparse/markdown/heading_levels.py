"""A heading's level, read from the style it was printed in."""
from __future__ import annotations

from .inline import apply_inline_markup

TOP_LEVEL = 2
SUB_LEVEL = 3


def _covers_text(text: str, runs: list[dict]) -> bool:
    """True when the runs together cover every non-space character of `text`.
    A run with no position (not found in the text) covers nothing."""
    covered = [False] * len(text)
    for run in runs:
        if "start" in run and "end" in run:
            covered[run["start"]:run["end"]] = [True] * (run["end"] - run["start"])
    return any(text) and all(c or ch.isspace() for c, ch in zip(covered, text))


def heading_style(record: dict) -> str:
    """"bold" or "italic" when one style covers the whole heading, else "plain". Bold is tried
    first, so a bold-italic heading is bold, as the parser reads fonts."""
    text = record["text"]
    if _covers_text(text, record.get("bold_runs") or []):
        return "bold"
    if _covers_text(text, record.get("italic_runs") or []):
        return "italic"
    return "plain"


def heading_level(record: dict, headings: list[dict]) -> int:
    """Bold and plain headings are the top level. An italic heading sits one level under them,
    unless the judgment has no bold or plain heading to sit under."""
    if heading_style(record) != "italic":
        return TOP_LEVEL
    if any(heading_style(other) != "italic" for other in headings):
        return SUB_LEVEL
    return TOP_LEVEL


def heading_text(record: dict) -> str:
    """The heading's text with its runs applied, leaving out the whole-heading style the level
    already says. A bold heading keeps its italic runs; an italic one keeps its bold runs."""
    style = heading_style(record)
    italic = [] if style == "italic" else record.get("italic_runs") or []
    bold = [] if style == "bold" else record.get("bold_runs") or []
    return apply_inline_markup(record["text"], 0, italic, [], bold)
