"""The High Court's r 11.5 delivery notice, the sentence near the end of a judgment that closes with the Registrar."""
from __future__ import annotations

import re

from ..layout import Line
from .model import Metadata
from .order_banner import DELIVERY_NOTICE

_RULE = re.compile(r"11\.5|540\(4\)")  # the delivery rule: r 11.5 since 2008, r 540(4) before
_REGISTRAR = re.compile(r"Registrar", re.I)
_NO_WORDS = re.compile(r"^[\W_]*$")
_DATE_LINE = re.compile(
    r"^(?:Date\b|\d{1,2}\s+(?:January|February|March|April|May|June|July|August|September|October|November"
    r"|December)\s+\d{4}$)")
_NOTICE_MAX_LINES = 6
_NOTICE_MAX_GAP = 60.0  # pt between the notice's own lines
_REGISTRAR_MAX_GAP = 120.0  # pt: the Registrar line can sit well below the notice
_NEXT_PAGE_REGISTRAR_TOP = 150.0  # pt: the Registrar line first on the next page must sit above this


def set_delivery_notice(pages: dict[int, list[Line]], md: Metadata) -> None:
    """Set `delivery_notice` from the first line of the document that opens one: the lead, the lines after it and the
    Registrar line, boxed on them all. With no such line the field is left out."""
    for number in sorted(pages):
        lines = pages[number]
        for index, line in enumerate(lines):
            if not DELIVERY_NOTICE.match(line.text):
                continue
            block = _notice_block(lines, index)
            if not any(_REGISTRAR.search(member.text) for member in block):
                block = block + _registrar_line_on_next_page(pages.get(number + 1, []))
            text = " ".join(member.text for member in block if not _NO_WORDS.match(member.text))
            md.set("delivery_notice", text, block)
            return


def _registrar_line_on_next_page(next_page: list[Line]) -> list[Line]:
    """The next page's first line, when a notice that ended its page left the Registrar line there."""
    first = [line for line in next_page if line.text.strip()][:1]
    if first and _REGISTRAR.search(first[0].text) and first[0].top < _NEXT_PAGE_REGISTRAR_TOP:
        return first
    return []


def wrap_limit(line: Line) -> float:
    """The gap under `line` that still reads as a wrap of its sentence: one and a half line heights, at least 6pt."""
    return max((line.bbox[3] - line.bbox[1]) * 1.5, 6.0)


def _notice_block(lines: list[Line], start: int) -> list[Line]:
    """From the lead line through the Registrar line and a date line under it; with no Registrar line, through the
    line that names r 11.5 and the wrap of its sentence."""
    block = [lines[start]]
    saw_rule = _RULE.search(lines[start].text) is not None
    index = start + 1
    found_registrar = False
    while (index < len(lines) and len(block) < 3 * _NOTICE_MAX_LINES
           and sum(1 for member in block if not _NO_WORDS.match(member.text)) < _NOTICE_MAX_LINES):
        line = lines[index]
        gap = line.top - block[-1].bbox[3]
        if _REGISTRAR.search(line.text) and gap <= _REGISTRAR_MAX_GAP:
            block.append(line)
            index += 1
            found_registrar = True
            break
        if gap > _NOTICE_MAX_GAP:
            break
        if saw_rule and not _NO_WORDS.match(line.text) and gap > wrap_limit(block[-1]):
            break
        block.append(line)
        saw_rule = saw_rule or _RULE.search(line.text) is not None
        index += 1
    if found_registrar:
        block.extend(_date_under_registrar(lines, index))
    return block


def _date_under_registrar(lines: list[Line], start: int) -> list[Line]:
    """A date line under the Registrar line (`lines[start]` onward), with any row of dots between them."""
    end = start
    while (end < len(lines) and _NO_WORDS.match(lines[end].text)
           and lines[end].top - lines[end - 1].bbox[3] <= _NOTICE_MAX_GAP):
        end += 1
    if (end < len(lines) and _DATE_LINE.match(lines[end].text)
            and lines[end].top - lines[end - 1].bbox[3] <= _NOTICE_MAX_GAP):
        return lines[start:end + 1]
    return []
