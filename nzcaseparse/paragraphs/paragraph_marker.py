"""Does a printed line that starts with "[n]" open paragraph n, or is it a cross-reference, a quotation's own
number or a table-of-contents pinpoint."""
from __future__ import annotations

import re

from ..calibrate import Thresholds
from ..layout import Line
from ..patterns import PARA_MARKER
from .records import Paragraph

# An older single-judgment opening prints the delivering judge on the marker's line: "TIPPING J. [1] This appeal".
# Real prose must share the line, or a reasons-index row ("Elias CJ [1]") would open paragraph 1.
JUDGE_LED_PARA_ONE = re.compile(r"^(?:[A-Z][A-Za-z'’\-]*\s+){0,3}(?:CJ|P|J)\.?\s+\[(1)\](?=\s*\S)")

MARKER_GAP_RATIO = 1.8  # a gap above this many line pitches, top to top, is a paragraph boundary's
QUOTED_NUMBER_INDENT = 20.0  # points; a number this far right of the body margin belongs to a quotation
OWN_NUMBER_MIN_GAP = 8.0  # points between a number printed as a span of its own and the text after it
OWN_NUMBER_MARGIN_TOLERANCE = 3.0  # points
SMALL_PAGE_SIZE_RATIO = 0.9  # a page set this much under body size still numbers its paragraphs
BODY_SIZE_RATIO = 0.95

_AFTER_REFERENCE_PUNCTUATION = ",.;:)]-–"
_SENTENCE_ENDINGS = ".?!:;”\")]"


def paragraph_marker_match(text: str, paragraph_open: bool) -> re.Match | None:
    """The "[n]" opening the line, or, before any paragraph has opened, a judge-led "[1]"."""
    match = PARA_MARKER.match(text)
    if match is None and not paragraph_open:
        match = JUDGE_LED_PARA_ONE.match(text)
    return match


def marker_gap_anomalous(lines: list[Line], index: int) -> bool:
    """True when the gap above `lines[index]` is a paragraph boundary's rather than a line wrap's: more than
    `MARKER_GAP_RATIO` times the pitch of the two lines before it. With fewer than two earlier lines on the
    page there is nothing to measure and the marker is trusted."""
    if index < 2:
        return True
    line, previous, before = lines[index], lines[index - 1], lines[index - 2]
    if previous.page != line.page or before.page != line.page:
        return True
    typical = previous.bbox[1] - before.bbox[1]
    return typical <= 0 or line.bbox[1] - previous.bbox[1] > typical * MARKER_GAP_RATIO


def opens_paragraph(
    lines: list[Line], index: int, match: re.Match, current: Paragraph | None,
    thresholds: Thresholds, margin: float,
) -> bool:
    """True when the line, which starts with a marker, opens the paragraph the marker names.

    A marker at body size is a paragraph number; a bracketed number that continues a sentence (a cross-reference
    that wrapped onto its own line) or sits in a quotation is not, and neither is a number set at apparatus size."""
    line = lines[index]
    size = max(element.size or 0.0 for element in line.elements)
    reference = _is_backward_reference(lines, index, match, current)
    if reference and _is_number_span_at_margin(line, margin):
        reference = False
    if (current is not None and line.x0 - margin > QUOTED_NUMBER_INDENT
            and not _is_next_number_at_body_size(match, current, size, thresholds)):
        reference = True
    small_page_next = (
        current is not None
        and size >= SMALL_PAGE_SIZE_RATIO * thresholds.body_size and abs(line.x0 - margin) <= OWN_NUMBER_MARGIN_TOLERANCE
        and int(match.group(1)) == int(current.number) + 1)
    return (size > thresholds.apparatus_ceiling or small_page_next) and not reference


def _is_backward_reference(
    lines: list[Line], index: int, match: re.Match, current: Paragraph | None,
) -> bool:
    """True when the marker reads as a cross-reference rather than a new paragraph: its number does not follow on
    and no paragraph-sized gap precedes it, the text after it continues a sentence, or the line above is
    unfinished. Before any paragraph is open, any number but 1 with no gap above it is a reference (a law
    report's headnote cites paragraphs)."""
    number = match.group(1)
    if current is None:
        return number != "1" and not marker_gap_anomalous(lines, index)
    reference = int(number) <= int(current.number) and not marker_gap_anomalous(lines, index)
    after = lines[index].text[match.end():].strip()
    if (after
            and (after[0].islower() or after[0] in _AFTER_REFERENCE_PUNCTUATION)
            and (int(number) != int(current.number) + 1 or after[0].islower())):
        reference = True
    if (int(number) != int(current.number) + 1
            and not marker_gap_anomalous(lines, index)
            and lines[index - 1].text[-1:] not in _SENTENCE_ENDINGS):
        reference = True
    return reference


def _is_number_span_at_margin(line: Line, margin: float) -> bool:
    """True when the number is a span of its own with a gap before the text, at the body margin. The PDF's own
    misnumbering repeats numbers this way, and `renumber_repeated_block` corrects it; a cross-reference is part
    of its sentence's span."""
    return (len(line.elements) >= 2 and PARA_MARKER.fullmatch(line.elements[0].text.strip()) is not None
            and line.elements[1].x0 - line.elements[0].bbox[2] >= OWN_NUMBER_MIN_GAP
            and abs(line.x0 - margin) <= OWN_NUMBER_MARGIN_TOLERANCE)


def _is_next_number_at_body_size(match: re.Match, current: Paragraph, size: float, thresholds: Thresholds) -> bool:
    """True for the next number set at full body size: a paragraph the typesetter indented, where a quotation's
    own numbers are in the smaller face."""
    return (size >= BODY_SIZE_RATIO * thresholds.body_size
            and int(match.group(1)) == int(current.number) + 1)
