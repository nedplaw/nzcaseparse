"""The names a High Court judgment closes with: "Copy to:" and "Counsel:" lists after the signature."""
from __future__ import annotations

import re

from ..footer_lines import match_footer_run
from ..layout import Line
from ..solicitor_trailer import CONTACT_LINE
from .hc_delivery_notice import wrap_limit
from .model import Metadata
from .order_banner import DELIVERY_NOTICE

_SOLICITORS_LABEL = re.compile(r"^\s*Solicitors?\b", re.I)
_CLOSING_LABEL = re.compile(
    r"^\s*(?P<label>Copy(?:\s+(?:to|for))?(?:\s+counsel)?|Counsel\s*/\s*Solicitors|Counsel|To)\s*:\s*(?P<rest>.*)$",
    re.I)
_BARRISTER = re.compile(r"\bBarristers?\b|\b[QK]C\b")
_ANY_LABEL = re.compile(r"^\s*[A-Z][A-Za-z /]{1,30}:")
_NUMBERED_LINE = re.compile(r"^\d+\s")
_HANGING_INDENT = 5.0  # pt right of the label's left edge: a line at or inside it is the next entry


def set_closing_counsel(pages: dict[int, list[Line]], md: Metadata, page_heights: dict[int, float] | None = None) -> None:
    """Set `closing_counsel`, the names listed under every closing label in the document in reading order, boxed on
    the label and name lines. With no names the field is left out. A "Counsel:" or "To:" label counts before any
    solicitors label when it sits in the bottom fifth of its page (`page_heights` says where that is)."""
    names: list[str] = []
    used: list[Line] = []
    after_solicitors = False
    for number in sorted(pages):
        lines = pages[number]
        footer = match_footer_run([line for line in lines if line.text.strip()])
        footer_ids = {id(line) for line in footer[0]} if footer else set()
        index = 0
        while index < len(lines):
            line = lines[index]
            if _SOLICITORS_LABEL.match(line.text) or DELIVERY_NOTICE.match(line.text):
                after_solicitors = True
            match = _CLOSING_LABEL.match(line.text)
            label = re.sub(r"\s+", "", match.group("label")).lower() if match else ""
            index += 1
            low_on_page = bool(page_heights) and line.top > 0.8 * page_heights.get(number, float("inf"))
            if not match or (label in ("counsel", "to") and not after_solicitors and not low_on_page):
                continue
            block, block_lines = _read_block(lines, index, line, match.group("rest").strip(), footer_ids)
            index += len(block_lines) - 1
            used += block_lines
            names += [name for name in block if _BARRISTER.search(name)] if label == "counsel/solicitors" else block
    if names:
        md.set("closing_counsel", names, used)


def _read_block(lines: list[Line], start: int, label_line: Line, inline: str,
                footer_ids: set[int]) -> tuple[list[str], list[Line]]:
    """The names of the entry whose label is `label_line` and the lines read: the label, then the lines from
    `lines[start]` down until a gap, another label, a footnote, the running footer or, after an inline name, a line
    at the label's own edge."""
    names = [inline] if inline else []
    taken = [label_line]
    previous = label_line
    for line in lines[start:]:
        contact = bool(CONTACT_LINE.match(line.text))
        if (id(line) in footer_ids or (_ANY_LABEL.match(line.text) and not contact) or _NUMBERED_LINE.match(line.text)
                or line.top - previous.bbox[3] > wrap_limit(previous)
                or (inline and line.x0 <= label_line.x0 + _HANGING_INDENT)):
            break
        if contact and names:
            names[-1] = f"{names[-1]} {line.text.strip()}"  # a fax or e-mail line belongs to the name above it
        else:
            names.append(line.text.strip())
        taken.append(line)
        previous = line
    return names, taken
