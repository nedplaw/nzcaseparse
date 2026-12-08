"""Markdown reading copy of a judgment, built from the pipeline's own JSON result."""
from __future__ import annotations

import re

from .body import render_body
from .contents import contents_by_block
from .end_matter import render_appendices, render_end_matter, render_notes, render_sign_off
from .footnotes import render_unplaced_footnotes
from .front_matter import render_front_matter
from .unplaced_text import render_unplaced_text


def render_markdown(doc: dict) -> str:
    """The JSON-shaped dict `parse_pdf` returns, as Markdown. Reads only that dict."""
    metadata = doc.get("metadata") or {}
    lines: list[str] = []

    contents = contents_by_block(doc)
    render_front_matter(lines, metadata, contents_in_body=contents is not None)
    placed, cited_in = render_body(lines, doc, metadata, contents or {})
    render_sign_off(lines, metadata)
    render_unplaced_footnotes(lines, doc.get("footnotes") or [], placed, cited_in)
    render_end_matter(lines, metadata)
    render_appendices(lines, doc.get("appendices") or [])
    render_unplaced_text(lines, doc)
    render_notes(lines, doc)

    text = "\n".join(lines).strip() + "\n"
    text = re.sub(r"\n{3,}", "\n\n", text)
    return re.sub(r"(?m)^---\n\n(?=---$)", "", text)
