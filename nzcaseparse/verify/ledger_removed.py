"""The spans no output item owns, sorted into those removed on purpose (labels, page numbers, running headers and
footers) and those lost."""
from __future__ import annotations

import re
import unicodedata
from collections import defaultdict
from typing import Optional

from ..elements import Document, Element
from ..metadata.front_matter import PARTY_CONTINUED
from ..metadata.labels import HEARING_LABEL_TAIL

HEADER_FOOTER_BAND = 0.12  # share of the page height, at the top and at the bottom
FOOTER_REGION = 0.8  # share of the page height below which a footer citation line sits
ROW_BUCKET = 3  # points; spans whose feet round to one bucket share a printed row
PAGE_NUMBER_CENTRE = 0.7  # a page number sits right of this share of the width...
PAGE_NUMBER_MIDDLE = 0.1  # ...or within this share of the centre
WRAPPED_LINE_GAP = 6  # points between a footer's wrapped line and the line ending in the citation
WRAPPED_LINE_LEFT = 3  # points; the wrapped line starts at the same left edge
COLUMN_HEADER_ROW_GAP = (-6, 8)  # points from "Para" down to the "No" that wraps under it
COLUMN_HEADER_RIGHT = 12  # points; the "No" ends at the same right edge as "Para"

# Labels the output turns into structure. A closed list: "any short line ending in a colon" hid real lost lines
# such as "In the case of ...:" and "Dear ...:".
LABELS = frozenset({
    "between", "and", "and between",
    "solicitors:", "solicitor:", "solicitors", "counsel:",
    "solicitors/counsel", "solicitors/counsel:", "solicitors/counsel :", "parties / solicitors:",
    "parties/solicitors:", "registrar/deputy registrar", "case officer:", "distribution:", "date of hearing:", "counsel/solicitors:", "solicitors/party:",
    "copy to:", "copy to counsel:", "copy for:", "copy:",
    "judgment:", "hearing:", "court:", "date:", "cited as:", "on the papers:", "sentencing:",
})
# Front-page words of the Maori Land and Appellate Courts. Several are ordinary English ("under", "me"), so they count
# as labels only in those courts.
MAORI_COURT_LABELS = frozenset({
    "wāhanga", "mō te take", "i waenga i a", "me", "under", "in the matter of", "hearing", "appearances",
    "judgment date", "nohoanga:", "kanohi kitea:", "whakataunga:", "kōtitanga:",
})
MAORI_COURT = re.compile(r"M[AĀ]ORI", re.I)
NOTES = frozenset({"[reasons to follow]", "[substitute]"})
TE_REO_JUDGE_HEADING = re.compile(r"^TE WHAKATAUNGA Ā KAIWHAKAWĀ\b", re.I)  # Maori courts: "Judgment of Judge ..."
ORDINAL_SUFFIX = re.compile(r"^(?:st|nd|rd|th)$")  # a raised "th" after a day number: the date field holds the digits
REASONS_SUBTITLE = re.compile(r"^\(for\s[^()]{3,80}\)$", re.I)
PAGE_NUMBER = re.compile(r"^(?:page\s+)?\d{1,4}(?:\s+of\s+\d{1,4})?$", re.I)
APPENDICES_DIVIDER = re.compile(r"^(?:APPENDICES|Appendices|SCHEDULES|Schedules|ANNEXURES|Annexures)$")
FOOTER_CITATION_END = re.compile(r"""
    (?:\[\d{4}\]\s+NZ[A-Za-z]+\s+\d+\s*)?   # the neutral citation, when the footer has one
    \[\d{1,2}\s+\w+\s+\d{4}\]\s*$           # the bracketed date that ends it
""", re.X)
PARA_COLUMN_HEADERS = ("paragraph no", "paragraph no.", "para no", "para no.", "para nos", "para nos.", "para")
NO_WORDS = ("no", "no.")
# A heading the output turns into structure, and the metadata fields whose presence shows the structure was captured.
STRUCTURAL_HEADINGS = {
    "reasons": ("reasons",),
    "table of contents": ("table_of_contents",),
    "contents": ("table_of_contents",),
    "para no": ("table_of_contents", "reasons_index"),
    "para": ("table_of_contents",),
    "paragraph": ("table_of_contents",),
    "number": ("table_of_contents",),
    "paragraph number": ("table_of_contents",),
    "judgments": ("reasons",),
}


def band_of(doc: Document, element: Element) -> Optional[str]:
    """"header" or "footer" when the span sits in the top or bottom band of its page, else None."""
    height = doc.page(element.page).height
    if element.bbox[3] <= height * HEADER_FOOTER_BAND:
        return "header"
    if element.bbox[1] >= height * (1 - HEADER_FOOTER_BAND):
        return "footer"
    return None


def running_key(text: str) -> str:
    """The text with digit runs masked, so "Page 3" and "Page 4" are the same running head."""
    return re.sub(r"\s+", " ", re.sub(r"\d+", "#", text)).strip().lower()


def _label_key(text: str) -> str:
    text = re.sub(r"[^\w:/)\]]+$", "", text.strip())
    return re.sub(r"\s*/\s*", "/", re.sub(r"\s+", " ", text)).strip().lower()


def _row_key(element: Element) -> tuple[int, int]:
    return element.page, round(element.bbox[3] / ROW_BUCKET)


def _structure_captured(heading_text: str, metadata: dict) -> bool:
    """True when `heading_text` is a heading the output turned into structure, and that structure was captured."""
    fields = STRUCTURAL_HEADINGS.get(re.sub(r"[^\w ]", "", heading_text).strip().lower(), ())
    reasons = [r for r in metadata.get("reasons") or [] if isinstance(r, dict)]
    return any(metadata.get(field) or any(r.get(field) for r in reasons) for field in fields)


def _is_reasons_subtitle(text: str, metadata: dict) -> bool:
    if not REASONS_SUBTITLE.match(text):
        return False
    reasons = [r for r in metadata.get("reasons") or [] if isinstance(r, dict)]
    return any(r.get("table_of_contents") is not None or r.get("judges") for r in reasons)


def classify(doc: Document, element: Element, running: set[tuple[str, str]], metadata: dict,
             has_appendices: bool) -> Optional[str]:
    """Why an unowned span was left out on purpose ("page_number", "running_header", "label", "note" ...), or None
    when nothing explains it."""
    text, band = element.text.strip(), band_of(doc, element)
    if band and PAGE_NUMBER.match(text):
        return "page_number"
    if band and (band, running_key(text)) in running:
        return f"running_{band}"
    if ORDINAL_SUFFIX.match(text):
        return "ordinal_suffix"
    maori_court = MAORI_COURT.search(str(metadata.get("court") or ""))
    if _label_key(text) in LABELS or (maori_court and _label_key(text) in MAORI_COURT_LABELS):
        return "label"
    if _label_key(text) in NOTES:
        return "note"
    if has_appendices and APPENDICES_DIVIDER.match(text):
        return "label"
    if TE_REO_JUDGE_HEADING.match(unicodedata.normalize("NFC", text)):
        return "label"
    if _is_reasons_subtitle(text, metadata):
        return "note"
    if HEARING_LABEL_TAIL.match(text) and metadata.get("hearing_date"):
        return "label"
    if metadata.get("parties") and PARTY_CONTINUED.match(text):
        return "continuation_marker"
    return "label" if _structure_captured(text, metadata) else None


def column_header_span_ids(doc: Document, metadata: dict) -> set[int]:
    """`id()` of the spans reading "Para No" or "Para" (with the "No" that wraps under it): the column header over a
    table of contents or judges' index, when the output captured one."""
    reasons = [r for r in metadata.get("reasons") or [] if isinstance(r, dict)]
    if not (metadata.get("table_of_contents") or metadata.get("reasons_index")
            or any(r.get("table_of_contents") for r in reasons)):
        return set()
    headers = [e for e in doc.elements if e.text.strip().lower() in PARA_COLUMN_HEADERS]
    found = {id(e) for e in headers}
    low, high = COLUMN_HEADER_ROW_GAP
    for header in (h for h in headers if h.text.strip().lower() == "para"):
        found |= {id(e) for e in doc.elements
                  if e.page == header.page and e.text.strip().lower() in NO_WORDS
                  and low <= e.bbox[1] - header.bbox[3] <= high
                  and abs(e.bbox[2] - header.bbox[2]) <= COLUMN_HEADER_RIGHT}
    return found


def lone_page_number_ids(doc: Document) -> set[int]:
    """`id()` of the spans in the header or footer band that read as the page's own number: the bare number equals
    the page number, it shares its printed row with nothing, and it sits right of centre or in the middle."""
    row_sizes: dict[tuple[int, int], int] = defaultdict(int)
    for element in doc.elements:
        if element.text.strip():
            row_sizes[_row_key(element)] += 1
    found: set[int] = set()
    for element in doc.elements:
        text = element.text.strip()
        # ASCII only: str.isdigit() is true for "²" and "₂", which int() rejects.
        if not (text.isascii() and text.isdigit() and int(text) == element.page):
            continue
        if not band_of(doc, element) or row_sizes[_row_key(element)] != 1:
            continue
        width = doc.page(element.page).width
        centre = (element.bbox[0] + element.bbox[2]) / 2
        if centre >= width * PAGE_NUMBER_CENTRE or abs(centre - width / 2) <= width * PAGE_NUMBER_MIDDLE:
            found.add(id(element))
    return found


def footer_citation_lines(unowned: list[Element], doc: Document) -> dict[int, str]:
    """{id(span): "running_footer"} for the case-name-and-citation footer, which a short judgment prints once and so
    never repeats enough to count as running. A footer wraps: the line above the one ending in the citation goes
    with it."""
    found: dict[int, str] = {}
    for element in unowned:
        floor = doc.page(element.page).height * FOOTER_REGION
        if element.bbox[1] < floor or not FOOTER_CITATION_END.search(element.text.strip()):
            continue
        found[id(element)] = "running_footer"
        for other in unowned:
            if (other.page == element.page and other is not element and other.bbox[1] >= floor
                    and 0 <= element.bbox[1] - other.bbox[3] <= WRAPPED_LINE_GAP
                    and abs(other.bbox[0] - element.bbox[0]) < WRAPPED_LINE_LEFT):
                found[id(other)] = "running_footer"
    return found


def small_caps_row_labels(unowned: list[Element], metadata: dict) -> dict[int, str]:
    """{id(span): "label"} for unowned spans whose whole printed row, joined, is a structural heading the output
    captured. A heading in small caps prints as several spans, so no span alone reads as the heading."""
    rows: dict[tuple[int, int], list[Element]] = defaultdict(list)
    for element in unowned:
        rows[_row_key(element)].append(element)
    found: dict[int, str] = {}
    for spans in rows.values():
        if len(spans) < 2:
            continue
        joined = "".join(e.text for e in sorted(spans, key=lambda e: e.bbox[0]))
        if _structure_captured(joined, metadata):
            found.update({id(e): "label" for e in spans})
    return found
