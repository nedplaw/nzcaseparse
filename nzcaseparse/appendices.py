"""Appendices printed after a judgment's reasons: statute extracts, a deed, a schedule, maps."""
from __future__ import annotations

import re
from dataclasses import replace
from typing import Optional

from .calibrate import Thresholds
from .elements import Document, Element
from .footer_lines import strip_footer_lines
from .layout import Line, group_lines
from .patterns import PARA_MARKER, SOLICITORS_LABEL

Position = tuple[int, float]  # (page, top)

_NUMBER_WORDS = "One|Two|Three|Four|Five|Six|Seven|Eight|Nine|Ten|Eleven|Twelve"
APPENDIX_TITLE = re.compile(
    r"^(?:APPENDIX|Appendix|SCHEDULE|Schedule|ANNEX(?:URE)?|Annex(?:ure)?)"
    rf"(?:\s+(?:[A-Z]\d?|[IVX]{{1,4}}|\d{{1,2}}[A-Z]?|{_NUMBER_WORDS}|{_NUMBER_WORDS.upper()}))?"
    r"\s*(?:[:–—-]\s*.*|\s(?:of|OF)\s.*)?$")
_UMBRELLA = re.compile(r"^(?:APPENDICES|Appendices|SCHEDULES|Schedules|ANNEXURES|Annexures)$")
_LONE_PAGE_NUMBER = re.compile(r"^\d{1,3}$")
_TITLE_MAX_LEN = 150
_TITLE_INDENT_TOLERANCE = 25.0  # points from the body's left or right edge
_TITLE_CENTRE_TOLERANCE = 40.0  # points from the page centre
_RULE_TOLERANCE = 1.0  # points


def split_appendices(doc: Document, th: Thresholds) -> tuple[Document, list[dict]]:
    """(body Document, appendix entries). With no appendix, or only numbered
    ones (nothing is removed for those), the Document returned is `doc` itself."""
    lay = _Pages(doc, th)
    run = _find_run(lay)
    if run is None:
        return doc, []
    start, stop = run
    rules = {pn: _footnote_rule(doc, th, pn) for pn in lay.pages if pn >= start[0]}

    def in_run(pos: Position) -> bool:
        return pos >= start and (stop is None or pos < stop)

    region = [ln for pn in sorted(lay.pages) if pn >= start[0] for ln in lay.stripped(pn) if in_run(_pos(ln))]

    label = None
    entries: list[dict] = []
    for ln in region:
        t = _title_text(ln, th)
        if lay.is_title(ln) and _UMBRELLA.match(t):
            continue
        if lay.is_title(ln) and (label is None or _label(t) == label):
            label = label or _label(t)
            entries.append({"title": t, "_title": ln, "_lines": []})
        elif entries:
            entries[-1]["_lines"].append(ln)
    if not entries:
        return doc, []

    last = next((n for _pn, ln in reversed(list(lay.ordered()))
                 if _pos(ln) < start and (n := lay.para_number(ln)) is not None), 0)
    out = []
    removed_spans: list[tuple[Position, Optional[Position]]] = []
    for i, a in enumerate(entries):
        lines = [ln for ln in a["_lines"] if not _is_apparatus(ln, rules)]
        nums = []
        for ln in lines:
            n = lay.para_number(ln)
            if n is not None and n == (nums[-1] if nums else last) + 1:
                nums.append(n)
        numbered = bool(nums)
        if numbered:
            last = nums[-1]
        pages = sorted({a["_title"].page} | {ln.page for ln in lines})
        if numbered:
            out.append({"title": a["title"], "numbered": True, "paragraphs": [str(n) for n in nums],
                        "text": "", "pages": pages, "boxes": [_box(a["_title"])]})
            continue
        text = " ".join(" ".join(e.text for e in ln.elements if not _is_marker(e, th)).strip() for ln in lines)
        out.append({"title": a["title"], "numbered": False, "paragraphs": [],
                    "text": re.sub(r"\s+", " ", text).strip(), "pages": pages,
                    "boxes": [_box(a["_title"])] + [_box(ln) for ln in lines]})
        span_start = start if i == 0 else _pos(a["_title"])
        span_stop = _pos(entries[i + 1]["_title"]) if i + 1 < len(entries) else stop
        removed_spans.append((span_start, span_stop))
    if not removed_spans:
        return doc, out

    def removed(pos: Position) -> bool:
        return any(pos >= a and (b is None or pos < b) for a, b in removed_spans)

    drop: set[int] = set()
    for pn in sorted(lay.pages):
        if pn < start[0]:
            continue
        has_rule = rules.get(pn) is not None
        for ln in lay.all_lines[pn]:
            if not removed(_pos(ln)) or _is_apparatus(ln, rules):
                continue
            drop.update(id(e) for e in ln.elements if not (has_rule and _is_marker(e, th)))
    body = replace(doc, elements=[e for e in doc.elements if id(e) not in drop])
    return body, out


class _Pages:
    """A document's lines, and the left and right edges of its body."""

    def __init__(self, doc: Document, th: Thresholds):
        self.doc, self.th = doc, th
        by_page: dict[int, list[Element]] = {p.number: [] for p in doc.pages}
        for e in doc.elements:
            by_page.setdefault(e.page, []).append(e)
        self.all_lines: dict[int, list[Line]] = {pn: group_lines(els) for pn, els in by_page.items()}
        self.pages: dict[int, list[Line]] = {
            pn: [ln for ln in lines if ln.text.strip()] for pn, lines in self.all_lines.items()}
        self._stripped: dict[int, list[Line]] = {}
        last_lines = [ls[-1].text.strip() for ls in self.pages.values() if ls]
        self._repeated_last_lines = {t for t in last_lines if last_lines.count(t) >= 2}
        marker_lines = [ln for ls in self.pages.values() for ln in ls if self.para_number(ln) is not None]
        if marker_lines:
            self.left = min(ln.x0 for ln in marker_lines)
            self.right = max(ln.bbox[2] for ln in marker_lines)
        else:
            self.left = min((e.bbox[0] for e in doc.elements), default=0.0)
            self.right = max((e.bbox[2] for e in doc.elements), default=0.0)

    def stripped(self, pn: int) -> list[Line]:
        """Page `pn`'s lines without the running footer, lone page numbers, or a
        last line that ends another page too. Computed on first use, because
        footer matching is slow on a long document."""
        if pn not in self._stripped:
            lines = [ln for ln in strip_footer_lines(self.pages[pn])
                     if not _LONE_PAGE_NUMBER.match(ln.text.strip())]
            if lines and lines[-1] is (self.pages[pn] or [None])[-1] and lines[-1].text.strip() in self._repeated_last_lines:
                lines = lines[:-1]
            self._stripped[pn] = lines
        return self._stripped[pn]

    def para_number(self, ln: Line) -> Optional[int]:
        m = PARA_MARKER.match(ln.text.strip())
        if not m or max((e.size or 0.0) for e in ln.elements) <= self.th.apparatus_ceiling:
            return None
        return int(m.group(1))

    def is_title(self, ln: Line) -> bool:
        t = _title_text(ln, self.th)
        if not t or len(t) > _TITLE_MAX_LEN or not (APPENDIX_TITLE.match(t) or _UMBRELLA.match(t)):
            return False
        width = self.doc.page(ln.page).width
        centred = abs((ln.bbox[0] + ln.bbox[2]) / 2 - width / 2) <= _TITLE_CENTRE_TOLERANCE
        left = ln.x0 <= self.left + _TITLE_INDENT_TOLERANCE
        right = ln.bbox[2] >= self.right - _TITLE_INDENT_TOLERANCE
        return left or centred or right

    def ordered(self):
        for pn in sorted(self.pages):
            for ln in self.pages[pn]:
                yield pn, ln


def _find_run(lay: _Pages) -> Optional[tuple[Position, Optional[Position]]]:
    """(start, stop) of the appendix run. `stop` is the trailing Solicitors
    label's position when the appendix sits above it, else None."""
    last_label = None
    for pn, ln in lay.ordered():
        if pn > 1 and SOLICITORS_LABEL.match(ln.text.strip()):
            last_label = _pos(ln)
    if last_label:
        for _pn, ln in lay.ordered():
            if _pos(ln) > last_label and lay.is_title(ln):
                return _pos(ln), None
    numbers = [(_pos(ln), n) for _pn, ln in lay.ordered() if (n := lay.para_number(ln)) is not None]
    for pn in sorted(lay.pages):
        if pn == 1 or not any(lay.is_title(ln) for ln in lay.pages[pn]):
            continue
        lines = lay.stripped(pn)
        if not lines or not lay.is_title(lines[0]):
            continue
        start = _pos(lines[0])
        if last_label is not None and start >= last_label:
            continue
        last = next((n for p, n in reversed(numbers) if p < start), 0)
        if not any(n == last + 1 for p, n in numbers if p > start):
            return start, last_label
    return None


def _label(text: str) -> str:
    """"appendix", "schedule" or "annex": later titles open a new entry only under the first title's label."""
    first = text.split()[0].lower()
    return "appendix" if first.startswith("append") else "schedule" if first.startswith("schedule") else "annex"


def _is_marker(e: Element, th: Thresholds) -> bool:
    return bool(e.superscript) and e.size is not None and e.size <= th.superscript_ceiling


def _title_text(ln: Line, th: Thresholds) -> str:
    """The line's text without its footnote markers."""
    kept = [e for e in ln.elements if not _is_marker(e, th)]
    return Line(page=ln.page, elements=kept).text.strip() if kept else ""


def _pos(ln: Line) -> Position:
    return (ln.page, ln.bbox[1])


def _box(ln: Line) -> dict:
    return {"page": ln.page, "bbox": [round(v, 2) for v in ln.bbox]}


def _footnote_rule(doc: Document, th: Thresholds, pn: int) -> Optional[float]:
    """The page's footnote rule, only if a footnote marker sits above it."""
    rule = doc.page(pn).footnote_rule_top
    if rule is None or not any(e.page == pn and e.bbox[1] < rule and _is_marker(e, th) for e in doc.elements):
        return None
    return rule


def _is_apparatus(ln: Line, rules: dict[int, Optional[float]]) -> bool:
    """Footnote apparatus: under the page's rule. Pages with no rule have none."""
    rule = rules.get(ln.page)
    return rule is not None and ln.top >= rule - _RULE_TOLERANCE
