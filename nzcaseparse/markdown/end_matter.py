"""What follows the last paragraph: sign-off, solicitors, delivery notice, appendices, notes."""
from __future__ import annotations

from .inline import escape


def render_sign_off(lines: list[str], metadata: dict) -> None:
    """The judge's name under the last paragraph."""
    if metadata.get("judge_sign_off"):
        lines.append(escape(metadata["judge_sign_off"]))
        lines.append("")


def render_end_matter(lines: list[str], metadata: dict) -> None:
    """Solicitors, closing counsel and a High Court r 11.5 delivery notice, in that order, after a rule."""
    solicitors = metadata.get("solicitors") or []
    closing_counsel = metadata.get("closing_counsel") or []
    delivery_notice = metadata.get("delivery_notice")
    if not solicitors and not closing_counsel and not delivery_notice:
        return
    lines.append("---")
    lines.append("")
    for solicitor in solicitors:
        name = solicitor.get("firm or name") or solicitor.get("firm") or solicitor.get("name")
        client = solicitor.get("for")
        if name:
            lines.append(f"**Solicitors:** {escape(name)}" + (f" for {escape(client)}" if client else ""))
            lines.append("")
    for name in closing_counsel:
        lines.append(f"**Counsel:** {escape(name)}")
        lines.append("")
    if delivery_notice:
        lines.append(f"*{escape(delivery_notice)}*")
        lines.append("")


def render_appendices(lines: list[str], appendices: list[dict]) -> None:
    """Split-off appendix text. A numbered appendix (empty text) is skipped: its title and
    paragraphs are in the body. An unnumbered one with no text still prints its title."""
    for appendix in appendices:
        if not appendix.get("text") and appendix.get("numbered", True):
            continue
        lines.append(f"## {escape(appendix.get('title') or '')}")
        lines.append("")
        if appendix.get("text"):
            lines.append(escape(appendix["text"]))
            lines.append("")


def parser_warning_messages(doc: dict) -> list[str]:
    reasons = doc.get("verification", {}).get("reasons", [])
    return [r["message"] for r in reasons if r["check"] == "parser_warnings"]


def render_notes(lines: list[str], doc: dict) -> None:
    """The parser's own cross-check warnings, if any, one line each."""
    warnings = parser_warning_messages(doc)
    if not warnings:
        return
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("## Notes")
    lines.append("")
    for warning in warnings:
        lines.append(f"*Warning: {escape(warning)}*")
