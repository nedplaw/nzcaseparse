"""Reorders and rejoins front-matter lines so that each label sits in front of its own value."""
from __future__ import annotations

import re

from ..elements import Element
from ..layout import Line, continues
from .labels import BARE_DATE_LABEL, LABEL, LABEL_FRAGMENT

_REASONS_FOR = re.compile(r"^Reasons\s+for$", re.I)
_LABEL_TAIL = re.compile(r"^[a-z][a-z ]{0,20}:$")  # the end of a label that wrapped: "filed:"
_VALUE_MAX_POINTS_ABOVE = 8.0  # a line pitch in the value column is 13 to 15
_VALUE_MIN_INDENT_POINTS = 30.0  # how far right of the label column the value column starts
_LEFT_EDGE_TOLERANCE_POINTS = 2.0


def prepare_label_lines(lines: list[Line]) -> list[Line]:
    """The front-matter lines with every label in front of its value, ready for the label scan."""
    return label_before_value(merge_label_split_over_lines(merge_reasons_for_judgment(lines)))


def merge_reasons_for_judgment(lines: list[Line]) -> list[Line]:
    """Join a "Reasons for" line to the "Judgment:" line under it, so the pair reads as one label.

    Left apart, the second "Judgment:" would reopen the primary judgment block and the first date would be lost."""
    out = list(lines)
    i = 0
    while i < len(out) - 1:
        first, second = out[i], out[i + 1]
        label = LABEL.match(second.text)
        if _REASONS_FOR.match(first.text) and first.page == second.page and label and label.group(1).strip().lower() == "judgment":
            out[i:i + 2] = [Line(page=first.page, elements=first.elements + second.elements)]
        else:
            i += 1
    return out


def merge_label_split_over_lines(lines: list[Line]) -> list[Line]:
    """Rebuild a label that wraps with its value on the first line: "Further memoranda   10 May 2021" over "filed:"
    becomes "Further memoranda filed: 10 May 2021".

    The tail must be lower case with a colon, at the same left edge and one line pitch below. A wrapped hearing
    label with its date ("Hearing 14 May 2015" over "application:") is not rebuilt: BARE_DATE_LABEL reads it."""
    out = list(lines)
    i = 0
    while i < len(out) - 1:
        first, second = out[i], out[i + 1]
        split = _split_label_from_value(first)
        if (split and _LABEL_TAIL.match(second.text) and continues(first, second)
                and abs(second.x0 - first.x0) <= _LEFT_EDGE_TOLERANCE_POINTS
                and ":" not in first.text and not BARE_DATE_LABEL.match(first.text)):
            label_spans, value_spans = split
            out[i:i + 2] = [Line(page=first.page, elements=label_spans + second.elements + value_spans)]
        i += 1
    return out


def _split_label_from_value(line: Line) -> tuple[list[Element], list[Element]] | None:
    """The spans of a label fragment and the spans of the value after it, or None.

    Splits after the longest run of leading spans that still reads as a fragment. It does not split on the visual
    gap, because the label span's box runs on over its trailing tab and leaves only 2pt before the value."""
    spans = sorted(line.elements, key=lambda span: span.x0)
    for count in range(len(spans) - 1, 0, -1):
        if LABEL_FRAGMENT.match(" ".join(span.text.strip() for span in spans[:count])):
            return spans[:count], spans[count:]
    return None


def label_before_value(lines: list[Line]) -> list[Line]:
    """Swap a value line that line grouping put just above its label to just after it.

    The 2015 template prints values in a right-hand column a few points off the label's baseline, so the first
    counsel line can sit 4pt above "Counsel:". Only a value in the value column, within a few points above a
    label with no value of its own, moves. The last line of the block before is a full line pitch above."""
    out = list(lines)
    i = 0
    while i < len(out) - 1:
        above, label_line = out[i], out[i + 1]
        label = LABEL.match(label_line.text)
        if (label and not label.group(2).strip() and not LABEL.match(above.text)
                and above.page == label_line.page and above.x0 - label_line.x0 >= _VALUE_MIN_INDENT_POINTS
                and 0 < label_line.bbox[1] - above.bbox[1] <= _VALUE_MAX_POINTS_ABOVE):
            out[i], out[i + 1] = label_line, above
            i += 2
        else:
            i += 1
    return out
