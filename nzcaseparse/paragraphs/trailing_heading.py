"""A section heading fused onto the end of a paragraph, found by the table of contents and the gap above it."""
from __future__ import annotations

import re
import statistics

from .heading_record import heading_record
from .heading_shape import HEADING_INDENT_TOLERANCE
from .records import MemberLine, Paragraph
from .toc_matching import HEADING_LOOKAHEAD_MAX, normalize_heading

TRAILING_GAP_RATIO = 1.8  # a gap above this many typical gaps, bottom to top, is a heading's gap

# "(a)", "(iii)" or "(12)" opening a line: an inline lettered item
SUBHEADING_PREFIX = re.compile(r"^\(?[a-z]\)|^\(?(?:i{1,3}|iv|v|vi{0,3}|ix|x)\)|^\(?\d{1,2}\)", re.I)


def match_toc_run_backward(members: list[MemberLine], end: int, toc_entries: set[str]) -> int:
    """The shortest run of members ending just before `end` whose joined text is a table-of-contents entry,
    up to `HEADING_LOOKAHEAD_MAX` members; 0 when none is."""
    for length in range(1, min(HEADING_LOOKAHEAD_MAX, end) + 1):
        joined = normalize_heading(" ".join(member.text for member in members[end - length:end]))
        if joined in toc_entries:
            return length
    return 0


def split_trailing_heading(
    paragraph: Paragraph, next_paragraph_number: str | None, toc_entries: set[str], margin: float,
) -> dict | None:
    """Remove a heading fused onto the end of the paragraph's members and return it, or None.

    Heading-shaped runs of members at the tail are matched to the table of contents, last first. The heading
    starts at the last of them with an anomalous gap above it; failing that, at the last item if it opens with
    a lettered or numbered prefix and sits at the body margin. Only `paragraph.members` is changed; the caller
    rebuilds the paragraph's text, boxes and pages."""
    members = paragraph.members
    trigger, last_item_length = _trailing_toc_run(members, toc_entries)
    if trigger == 0 or trigger == len(members):
        return None
    split_at = next((index for index in range(len(members) - 1, trigger - 1, -1)
                     if _gap_above_is_anomalous(members, index)), None)
    if split_at is None:
        split_at = _lettered_item_start(members, last_item_length, margin)
    if split_at is None:
        return None
    heading_members = members[split_at:]
    del members[split_at:]
    return heading_record(heading_members, next_paragraph_number)


def _trailing_toc_run(members: list[MemberLine], toc_entries: set[str]) -> tuple[int, int]:
    """Where the run of table-of-contents entries at the tail of `members` starts (`len(members)` when no entry
    ends the paragraph), and how many members the last entry has (0 then)."""
    position = len(members)
    last_item_length = 0
    while position > 0:
        length = match_toc_run_backward(members, position, toc_entries)
        if length == 0:
            break
        if position == len(members):
            last_item_length = length
        position -= length
    return position, last_item_length


def _gap_above_is_anomalous(members: list[MemberLine], index: int) -> bool:
    """True when the gap above `members[index]` is over `TRAILING_GAP_RATIO` times the typical gap before it
    on the page, or when it opens its page. The typical gap is the median bottom-to-top gap of the members
    before it, or the previous member's own height when there is only one. A typical gap of zero or less
    (overlapping boxes) is unmeasurable and never anomalous."""
    candidate = members[index]
    prior = [member for member in members[:index] if member.page == candidate.page]
    if not prior:
        return True
    gap = candidate.bbox[1] - prior[-1].bbox[3]
    if len(prior) >= 2:
        typical = statistics.median(later.bbox[1] - earlier.bbox[3] for earlier, later in zip(prior, prior[1:]))
    else:
        typical = prior[-1].bbox[3] - prior[-1].bbox[1]
    return typical > 0 and gap > typical * TRAILING_GAP_RATIO


def _lettered_item_start(members: list[MemberLine], last_item_length: int, margin: float) -> int | None:
    """The start of the last table-of-contents item (`last_item_length` members, at least one) when its first line has a lettered or numbered prefix and
    sits at the body margin; otherwise None. An echo of a heading phrase in prose is not enough on its own."""
    start = len(members) - last_item_length
    first = members[start]
    if SUBHEADING_PREFIX.match(first.text.strip()) and first.bbox[0] <= margin + HEADING_INDENT_TOLERANCE:
        return start
    return None
