"""Builds the suppression_banner and suppression_banners fields from the publication-restriction notices above the court line."""
from __future__ import annotations

import re
import statistics

from ..elements import Document, bbox_union
from ..layout import Line, group_lines
from .model import Metadata
from .patterns import COURT_LINE, SUPPRESSION_LEAD

_NEW_NOTICE_PITCH_RATIO = 1.8  # a line this many pitches below the one above starts a new notice


def set_suppression_banner(doc: Document, md: Metadata) -> None:
    """Set `suppression_banner` (the first notice, boxed on its lines) and `suppression_banners` (every notice,
    each with text, page and box, boxed on all the banner lines), or mark both unverified.

    The banner is the text on page 1 above the court line, one entry per notice."""
    page_lines = group_lines(doc.page_elements(1))
    banner_lines = _banner_lines(page_lines)
    if banner_lines is None:
        md.set("suppression_banner", None)
        md.set("suppression_banners", None)
        return
    notices = _split_into_notices(banner_lines)
    banners = [{"text": re.sub(r"\s+", " ", " ".join(line.text for line in notice)),
                "page": notice[0].page,
                "bbox": tuple(round(v, 2) for v in bbox_union([line.bbox for line in notice]))}
               for notice in notices]
    md.set("suppression_banner", banners[0]["text"], notices[0])
    md.set("suppression_banners", banners, banner_lines)


def _banner_lines(page_lines: list[Line]) -> list[Line] | None:
    """The lines from the banner's first line down to the court line, or None when page 1 has no banner.

    A bold first line opens the banner whatever it says, when a court line follows it. Otherwise the banner
    opens at the first line that starts with a known lead ("NOTE:", "ORDER PROHIBITING PUBLICATION")."""
    court_index = next((i for i, line in enumerate(page_lines) if COURT_LINE.search(line.text)), None)
    start = next((i for i, line in enumerate(page_lines) if SUPPRESSION_LEAD.match(line.text)), None)
    if court_index is not None and page_lines[0].is_bold:
        start = 0
    if start is None or (court_index is not None and start >= court_index):
        return None
    return page_lines[start:court_index]  # no court line: to the end of the page


def _split_into_notices(banner_lines: list[Line]) -> list[list[Line]]:
    """The banner's lines grouped into notices: a known lead or an unusually large gap starts a new one."""
    notices: list[list[Line]] = []
    for line in banner_lines:
        if not notices or SUPPRESSION_LEAD.match(line.text) or _gap_starts_new_notice(notices[-1], line):
            notices.append([line])
        else:
            notices[-1].append(line)
    return notices


def _gap_starts_new_notice(notice: list[Line], line: Line) -> bool:
    """True when `line` sits unusually far below the notice's last line.

    The gap is measured top to top. A notice of one line has no pitch yet, so that line's own height stands in."""
    gap = line.bbox[1] - notice[-1].bbox[1]
    if len(notice) >= 2:
        typical = statistics.median(notice[k].bbox[1] - notice[k - 1].bbox[1] for k in range(1, len(notice)))
    else:
        typical = notice[-1].bbox[3] - notice[-1].bbox[1]
    return gap > typical * _NEW_NOTICE_PITCH_RATIO
