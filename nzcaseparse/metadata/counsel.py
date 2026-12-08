"""Builds the counsel field from the label scan: one entry per appearance, with a wrapped entry's printed lines rejoined."""
from __future__ import annotations

import re

from ..layout import Line
from .label_blocks import LabelScan
from .model import Metadata
from .patterns import BARE_DATE
from .roles import ORDINAL_WORD

_SPACE_BEFORE_WORD = 3.0  # points between a line's end and the next word
_RIGHT_EDGE_SLACK = 1.0

# An entry that ends on one of these words has more to come on the next line.
_DANGLING_WORD = re.compile(
    r"\b(for|and|as|of|on|in|to|by|with|the|a|behalf|interested|" + ORDINAL_WORD.pattern + r")\.?$", re.I)
_ENDS_MID_WORD = re.compile(r"\w-$")  # "Irwin-" / "Easthope"
# A reference to the file a barrister appeared in, wrapped onto a line of its own. No entry starts like this.
_FILE_REFERENCE = re.compile(r"^in\s+(?:SC|CA)\s?\d+/\d{4}\b")
_BRACKETED_FILE_NUMBER = re.compile(r"^\((?:CIV|CRI)[- ]\d{4}-\d{2,3}-\d+\)$")
_STARTS_WITH_FOR = re.compile(r"^for\s")
# Initials then a surname ("G A Muir as Interested Party") start a new entry whatever the width says.
_INITIALS_AND_SURNAME = re.compile(r"^(?:[A-Z](?:-[A-Z])?\s+){1,4}[A-Z][\w'’-]+")
# A value with one of these is an entry in its own right, not the tail of a wrapped party name.
_OWN_ENTRY_WORDS = re.compile(
    r"\bfor\b|in person|\bappear|amicus|assist|not represented|\bas\b|^No\s|^Solicitor|^Counsel", re.I)
# An entry that names its own party and has no initials: never the tail of a wrapped line.
_STANDALONE_ENTRY = re.compile(
    r"^(?:Counsel|Solicitors?|No\s|(?:(?:First|Second|Third|Fourth|Fifth|Sixth)\s+)?"
    r"(?:Appellants?|Respondents?|Applicants?|Crown)\b)", re.I)


def set_counsel(md: Metadata, scan: LabelScan, lines: list[Line]) -> None:
    """Set `counsel` from the scan's counsel block, or mark it unverified.

    `lines` are all the front-matter lines; the right-most end of any of them is the edge a wrapped line runs to."""
    block = scan.blocks.get("counsel")
    if block is None:
        md.unverified.append("counsel")
        return
    right_edge = max((line.bbox[2] for line in lines), default=0.0)
    filled_the_line = counsel_wrap_geometry(block.values, block.lines, right_edge)
    kept = [(value, flag) for value, flag in zip(block.values, filled_the_line) if value]
    md.set("counsel", merge_wrapped_counsel_lines([v for v, _ in kept], [f for _, f in kept]), block.lines)


def counsel_wrap_geometry(values: list[str], lines: list[Line], right_edge: float) -> list[bool]:
    """For each value, whether the line above ran so far right that this value's first word could not have fitted on it.

    Needs one line per value, and claims nothing otherwise. The first value is always False."""
    if len(values) != len(lines):
        return [False] * len(values)
    flags = [False]
    for index in range(1, len(values)):
        previous, line = lines[index - 1], lines[index]
        spans = [span for span in line.elements if span.text.strip()]
        words = values[index].split()
        if not spans or not words:
            flags.append(False)
            continue
        first_span = spans[0]
        span_text = first_span.text.strip()
        first_word_width = ((first_span.bbox[2] - first_span.bbox[0]) * min(len(words[0]), len(span_text))
                            / max(1, len(span_text)))
        flags.append(previous.bbox[2] + _SPACE_BEFORE_WORD + first_word_width > right_edge + _RIGHT_EDGE_SLACK)
    return flags


def merge_wrapped_counsel_lines(values: list[str], filled_the_line: list[bool] | None = None) -> list[str]:
    """Rejoin the printed lines of one counsel entry, only where the text or the width makes the wrap unambiguous.

    `filled_the_line[i]` says the line above value `i` ran to the column's right edge."""
    merged: list[str] = []
    for index, value in enumerate(values):
        if not merged:
            merged.append(value)
            continue
        previous = merged[-1]
        if _ENDS_MID_WORD.search(previous):
            merged[-1] = f"{previous}{value}".strip()
        elif (_is_tail_of_wrapped_entry(previous, value, bool(filled_the_line and filled_the_line[index]))
              or _DANGLING_WORD.search(previous) or _has_open_bracket(previous)
              or _FILE_REFERENCE.match(value) or _BRACKETED_FILE_NUMBER.match(value)):
            merged[-1] = f"{previous} {value}".strip()
        else:
            merged.append(value)
    return merged


def _is_tail_of_wrapped_entry(previous: str, value: str, filled_the_line: bool) -> bool:
    """True when `value` carries on the entry above: the line above ran to the edge, it is a party name's tail, or it opens "for"."""
    if _STARTS_WITH_FOR.match(value):
        return True
    if _INITIALS_AND_SURNAME.match(value):
        return False
    if filled_the_line and not _STANDALONE_ENTRY.match(value):
        return True
    return (re.search(r"\bfor\b", previous) is not None and not _OWN_ENTRY_WORDS.search(value)
            and not BARE_DATE.match(value))


def _has_open_bracket(text: str) -> bool:
    """True for an entry wrapped inside its own bracket. A line that itself opens with "(" is not one ("(13 November" / "2019)")."""
    return text.count("(") > text.count(")") and not text.lstrip().startswith("(")
