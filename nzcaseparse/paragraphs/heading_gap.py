"""Is a line that has no style signal a section heading by its place in the table of contents and the gap above it."""
from __future__ import annotations

from ..layout import Line
from ..patterns import SOLICITORS_LABEL
from ..solicitor_trailer import COPY_TO
from .heading_shape import HEADING_INDENT_TOLERANCE
from .records import MemberLine, Paragraph
from .toc_matching import normalize_heading, strip_toc_pinpoint

HEADING_GAP_RATIO = 1.8  # a gap above this many typical line pitches, top to top, is a heading's gap


def gap_anomalous_heading(
    current: Paragraph, line: Line, margin: float, toc_entries: set[str],
) -> bool:
    """True when the line is a table-of-contents entry at the body margin, is not a solicitors label, and sits
    more than `HEADING_GAP_RATIO` typical line pitches below the paragraph's last member on its page. With no
    table of contents, or fewer than two members on the page to measure a pitch from, it is never true."""
    if normalize_heading(strip_toc_pinpoint(line.text)) not in toc_entries:
        return False
    if line.x0 > margin + HEADING_INDENT_TOLERANCE:
        return False
    if SOLICITORS_LABEL.match(line.text) or COPY_TO.match(line.text):
        return False
    on_page = [member for member in current.members if member.page == line.page]
    if len(on_page) < 2:
        return False
    typical = _smallest_pitch(on_page)
    return typical > 0 and line.bbox[1] - on_page[-1].bbox[1] > typical * HEADING_GAP_RATIO


def _smallest_pitch(members: list[MemberLine]) -> float:
    """The smallest top-to-top distance between consecutive members. The last pair alone would read a lettered
    list's item-to-item spacing as ordinary; its within-item wrap pitch is the document's real line pitch."""
    return min(later.bbox[1] - earlier.bbox[1] for earlier, later in zip(members, members[1:]))
