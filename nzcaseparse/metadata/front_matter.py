"""Defines the lines of a judgment's front matter: from the top down to the disposition heading or first paragraph."""
from __future__ import annotations

import re
from dataclasses import replace
from typing import Optional

from ..elements import Document
from ..footer_lines import FOOTER_SIGNATURE, match_footer_run
from ..layout import Line, group_lines
from ..patterns import PARA_MARKER
from .headings import is_boundary
from .labels import LABEL
from .patterns import COURT_LINE, MISPRINTED_CITE, PAPERS_NOTE
from .roles import ROLE

_BARE_NUMBER = re.compile(r"^\d{1,3}$")

# A High Court party list that runs over the page ends its visible part with a continuation marker
# ("Cont Over", "Continued…", "…/2"). A marker is any short line made only of marker words and punctuation
# that says "cont..." or "over", or a bare page reference. A party name never reads that way.
_MARKER_PUNCT = r"[\s….:/()\-_\d�]"
_MARKER_WORD = (r"(?:cont(?:inued|['’]?d)?|continues|continuation|over(?:leaf)?|page|next|on|the|see|for|further|other"
                r"|defendants?|respondents?|plaintiffs?|applicants?|parties|intituling)")
PARTY_CONTINUED = re.compile(
    r"^(?:…|\.{2,})?\s*Cont(?:inued|['’]d)?\.?(?:\s+(?:(?:on\s+)?(?:the\s+)?next\s+page|over(?:leaf)?))?\s*(?:\.|…|\.{2,})?[\s�]*$"
    rf"|^(?=.{{1,60}}$)(?=.*(?:cont|\bover\b)){_MARKER_PUNCT}*(?:{_MARKER_WORD}{_MARKER_PUNCT}*)+$"
    r"|^(?:[….�]{1,6}\s*/?\s*\d{1,2}|\d{1,2}\s*/?\s*[….�]{1,6})\s*[….�]*$",
    re.I)


def front_matter_lines(doc: Document, max_pages: int = 3) -> list[Line]:
    """The front-matter lines of the first `max_pages` pages, with running footers and bare
    number lines dropped, and a party list continued on a later page moved back to where
    its continuation marker stood."""
    lines: list[Line] = []
    continuation: Optional[tuple[int, int]] = None  # (index into lines, page) of a continuation marker
    for page in doc.pages[:max_pages]:
        page_lines = [ln for ln in group_lines(doc.page_elements(page.number)) if ln.text]
        footer_ids = _footer_ids(page_lines)
        court_index = _court_line_index(page_lines) if page is doc.pages[0] else None
        for i, ln in enumerate(page_lines):
            text = ln.text.strip()
            if (court_index is None or i >= court_index) and _ends_front_matter(text):
                return _splice_party_continuation(lines, continuation, doc, ends_on_first_page=page is doc.pages[0])
            trimmed = _cut_trailing_marker(ln)
            if trimmed is not None and (continuation is None or continuation[1] == page.number):
                lines.append(trimmed)
                continuation = (len(lines), page.number)
            elif PARTY_CONTINUED.match(text) and (continuation is None or continuation[1] == page.number):
                continuation = (len(lines), page.number)
            elif not _is_page_furniture(ln, footer_ids):
                lines.append(ln)
    return _splice_party_continuation(lines, continuation, doc)


def _ends_front_matter(text: str) -> bool:
    return (bool(PARA_MARKER.match(text)) and not MISPRINTED_CITE.match(text)) or is_boundary(text)


def _court_line_index(page_lines: list[Line]) -> Optional[int]:
    """Index of the printed all-capitals court line. Above it, on page 1, a suppression banner can hold a
    line that only looks like a paragraph marker or a heading ("[68] OF THE JUDGMENT ...")."""
    return next((i for i, ln in enumerate(page_lines)
                 if ln.text.strip().isupper() and COURT_LINE.search(ln.text.strip())), None)


def _footer_ids(page_lines: list[Line]) -> set[int]:
    match = match_footer_run(page_lines)
    return {id(ln) for ln in match[0]} if match else set()


def _is_page_furniture(ln: Line, footer_ids: set[int]) -> bool:
    text = ln.text.strip()
    return id(ln) in footer_ids or bool(FOOTER_SIGNATURE.search(text)) or bool(_BARE_NUMBER.match(text))


def _cut_trailing_marker(ln: Line) -> Optional[Line]:
    """`ln` cut back to its role when a continuation marker follows the role on the same row, else None."""
    head = _role_before_marker(ln.text.strip())
    return _trim_line(ln, head) if head else None


def _role_before_marker(text: str) -> Optional[str]:
    """The role when `text` is a party role followed on the same row by a continuation marker
    ("Second Defendant      Cont Over"). A status note ("Third Defendant [discontinued]") is not a marker."""
    tokens = text.split()
    for k in range(1, len(tokens)):
        head, tail = " ".join(tokens[:k]), " ".join(tokens[k:])
        if ROLE.match(head) and PARTY_CONTINUED.match(tail):
            return head
    return None


def _trim_line(ln: Line, head: str) -> Optional[Line]:
    """`ln` cut back to the text `head`, or None when the cut falls inside a span that cannot be shortened."""
    elements = list(ln.elements)
    if len(elements) == 1:
        return Line(page=ln.page, elements=[replace(elements[0], text=head)])
    for k in range(len(elements) - 1, 0, -1):
        if Line(page=ln.page, elements=elements[:k]).text == head:
            return Line(page=ln.page, elements=elements[:k])
    return None


def _page_front_lines(doc: Document, page) -> list[Line]:
    """A later page's lines as the scan sees them: footer and bare numbers dropped, a role cut back from its marker."""
    page_lines = [ln for ln in group_lines(doc.page_elements(page.number)) if ln.text]
    footer_ids = _footer_ids(page_lines)
    return [_cut_trailing_marker(ln) or ln for ln in page_lines if not _is_page_furniture(ln, footer_ids)]


def _implicit_party_continuation(lines: list[Line]) -> Optional[tuple[int, int]]:
    """(index, page) of the first label when a role line stands right before it on the first page, else None."""
    if not lines:
        return None
    first_page = lines[0].page
    for i, ln in enumerate(lines):
        if ln.page != first_page:
            return None
        if LABEL.match(ln.text.strip()):
            j = i
            while j and PAPERS_NOTE.match(lines[j - 1].text.strip()):  # "On the papers" under the last role
                j -= 1
            if j and ROLE.match(lines[j - 1].text.strip()):
                return (j, first_page)
            return None
    return None


def _splice_party_continuation(lines: list[Line], continuation: Optional[tuple[int, int]], doc: Document,
                               ends_on_first_page: bool = False) -> list[Line]:
    """Move the party list continued on the following pages to where the continuation marker stood.

    `continuation` is (index into `lines`, page) of the dropped marker. With no marker, the first label
    on page 1 stands in for one, but only when the front matter ended on page 1."""
    if continuation is None and ends_on_first_page:
        continuation = _implicit_party_continuation(lines)
    if continuation is None:
        return lines
    index, page_number = continuation
    run = _continued_run(doc, page_number)
    if not run:
        return lines
    run_keys = {_line_key(ln) for ln in run}
    rest = [ln for ln in lines[index:] if _line_key(ln) not in run_keys]
    return lines[:index] + run + rest


def _continued_run(doc: Document, after_page: int) -> list[Line]:
    """The lines of the pages after `after_page` that carry the continued party list. A page joins
    the run only if it prints a role (starting with a capital); the run stops at the first paragraph,
    heading or label."""
    run: list[Line] = []
    for page in (p for p in doc.pages if p.number > after_page):
        page_run: list[Line] = []
        stopped = False
        for ln in _page_front_lines(doc, page):
            text = ln.text.strip()
            if (PARA_MARKER.match(text) and not MISPRINTED_CITE.match(text)) or is_boundary(text) or LABEL.match(text):
                stopped = True
                break
            if not PARTY_CONTINUED.match(text):
                page_run.append(ln)
        if not any(ROLE.match(t) and t[:1].isupper() for t in (ln.text.strip() for ln in page_run)):
            break
        run += page_run
        if stopped:
            break
    return run


def _line_key(ln: Line) -> tuple[int, float, str]:
    return (ln.page, round(ln.top, 1), ln.text.strip())
