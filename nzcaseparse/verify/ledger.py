"""The text ledger: nothing the PDF prints goes missing from the output."""
from __future__ import annotations

import difflib
from collections import defaultdict
from typing import Optional

from ..elements import Document, Element
from ..running_footer import running_footer_span_ids
from .geometry import centre_in, tokens
from .ledger_items import Item, box_area, collect_items, resolve_owner, round_box
from .ledger_removed import (
    band_of, classify, column_header_span_ids, footer_citation_lines, lone_page_number_ids, running_key,
    small_caps_row_labels)
from .model import CheckResult, Reason

SAME_ROW = 5  # points between the vertical centres of two spans on one printed row
MISMATCH_WORDS_SHOWN = 8
MIN_PAGES_RUNNING = 2  # a running head or foot repeats on at least this many pages


def _removal(element: Element, reason: str) -> dict:
    return {"page": element.page, "bbox": round_box(element.bbox), "text": element.text.strip(), "reason": reason}


def _reading_order(elements: list[Element]) -> list[Element]:
    """Spans in printed order: by page, then row (a span joins the previous span's row when their vertical centres
    are within `SAME_ROW`), then left to right."""
    ordered: list[Element] = []
    for page in sorted({e.page for e in elements}):
        spans = sorted((e for e in elements if e.page == page), key=lambda e: (e.bbox[1] + e.bbox[3]) / 2)
        rows: list[list[Element]] = []
        for span in spans:
            centre = (span.bbox[1] + span.bbox[3]) / 2
            last = rows[-1][-1] if rows else None
            if last is not None and centre - (last.bbox[1] + last.bbox[3]) / 2 <= SAME_ROW:
                rows[-1].append(span)
            else:
                rows.append([span])
        for row in rows:
            ordered += sorted(row, key=lambda e: e.bbox[0])
    return ordered


def _mismatch(item: Item, expected: list[str], actual: list[str]) -> Reason:
    matcher = difflib.SequenceMatcher(a=expected, b=actual, autojunk=False)
    _, a1, a2, b1, b2 = next(op for op in matcher.get_opcodes() if op[0] != "equal")
    page_has = " ".join(expected[a1:a2][:MISMATCH_WORDS_SHOWN]) or "nothing"
    output_has = " ".join(actual[b1:b2][:MISMATCH_WORDS_SHOWN]) or "nothing"
    page, bbox = item.boxes[0] if item.boxes else (None, None)
    return Reason("text_mismatch", f"{item.key}: the page has [{page_has}] where the output has [{output_has}]",
                  page, round_box(bbox) if bbox else None)


def _words(spans: list[Element], leading_token: Optional[str]) -> list[str]:
    words = [t for span in spans for t in tokens(span.text)]
    return words[1:] if leading_token and words[:1] == [leading_token] else words


def _text_differs(item: Item, spans: list[Element]) -> Optional[Reason]:
    """A reason when the words of the item's own spans differ from its text. Compared with every space removed, so
    a word printed as several spans is the same text while any lost, added or reordered character differs. A span
    handed over out of visual order is tried again in reading order."""
    expected = _words(spans, item.leading_token)
    actual = tokens(item.text or "")
    if "".join(expected) == "".join(actual):
        return None
    if "".join(_words(_reading_order(spans), item.leading_token)) == "".join(actual):
        return None
    return _mismatch(item, expected, actual)


def _owners_by_page(items: list[Item]) -> dict[int, list[tuple[int, list[float]]]]:
    by_page: dict[int, list[tuple[int, list[float]]]] = defaultdict(list)
    for j, item in enumerate(items):
        for page, bbox in item.boxes:
            by_page[page].append((j, list(bbox)))
    return by_page


def _running_heads(unowned: list[Element], doc: Document) -> set[tuple[str, str]]:
    pages_by_key: dict[tuple[str, str], set[int]] = defaultdict(set)
    for element in unowned:
        band = band_of(doc, element)
        if band:
            pages_by_key[(band, running_key(element.text))].add(element.page)
    return {key for key, pages in pages_by_key.items() if len(pages) >= MIN_PAGES_RUNNING}


def check_text_ledger(result: dict, doc: Document) -> tuple[CheckResult, list[dict]]:
    """Give every text-bearing span exactly one owner: a footnote marker, a body item (paragraph, heading, footnote,
    unnumbered appendix) or a metadata field. A span with no owner is a removal on purpose, listed with its reason,
    or lost, which fails. Two body items claiming one span fail too, and so does a body item whose own spans do not
    spell its text. Returns the check and the list of removed spans."""
    items = collect_items(result)
    by_page = _owners_by_page(items)
    metadata = result["metadata"]
    reasons: list[Reason] = []
    owned: dict[int, list[Element]] = defaultdict(list)
    unowned: list[Element] = []
    removed: list[dict] = []
    # These three are settled before ownership: a footnote's or paragraph's box can run down over a running footer,
    # a page number or a column header and would claim it.
    settled = [(running_footer_span_ids(doc), "running_footer"),
               (column_header_span_ids(doc, metadata), "label"),
               (lone_page_number_ids(doc), "page_number")]
    for element in doc.elements:
        if not tokens(element.text):
            continue
        reason = next((why for ids, why in settled if id(element) in ids), None)
        if reason:
            removed.append(_removal(element, reason))
            continue
        hits: dict[int, float] = {}
        for j, bbox in by_page.get(element.page, ()):
            if centre_in(element, element.page, bbox):
                hits[j] = min(hits.get(j, float("inf")), box_area(bbox))
        owner, twice = resolve_owner(hits, items)
        if owner is None:
            unowned.append(element)
            continue
        if twice:
            names = ", ".join(items[j].key for j in sorted(hits))
            reasons.append(Reason("claimed_twice", f"{element.text.strip()!r} is inside {names}",
                                  element.page, round_box(element.bbox)))
        owned[owner].append(element)

    running = _running_heads(unowned, doc)
    row_label = small_caps_row_labels(unowned, metadata)
    row_label.update(footer_citation_lines(unowned, doc))
    for element in unowned:
        why = classify(doc, element, running, metadata, bool(result.get("appendices"))) or row_label.get(id(element))
        if why:
            removed.append(_removal(element, why))
        else:
            reasons.append(Reason("text_lost", f"{element.text.strip()!r} is in no output field",
                                  element.page, round_box(element.bbox)))

    for j, item in enumerate(items):
        if item.kind == "body":
            differs = _text_differs(item, owned[j])
            if differs:
                reasons.append(differs)
    return CheckResult("text_ledger", not reasons, reasons), removed
