"""Structure checks: paragraph numbering runs 1 to N, and every footnote pairs with a marker."""
from __future__ import annotations

import re

from .model import CheckResult, Reason

PARAGRAPH_NUMBER = re.compile(r"(\d+)([A-Za-z]?)$")
MISSING_NUMBERS_SHOWN = 10


def check_paragraph_sequence(result: dict) -> CheckResult:
    """Pass when the printed paragraph numbers run 1, 2, 3 ... in order.

    A lettered paragraph ("12A") may follow its base number. A synthetic paragraph has no printed
    number and is skipped. A judgment with no paragraphs fails, unless it has an order banner: then
    it is its orders only, which passes with a note."""
    paragraphs = result["paragraphs"]
    if not paragraphs:
        if (result.get("metadata") or {}).get("order_banner"):
            return CheckResult("paragraph_sequence", True, notes=[Reason(
                "orders_only", "the judgment is its orders only; there are no numbered paragraphs")])
        return CheckResult("paragraph_sequence", False, [Reason("no_paragraphs", "no paragraphs were found")])
    reasons: list[Reason] = []
    expected, base_seen = 1, None
    for paragraph in paragraphs:
        if paragraph.get("synthetic"):
            continue
        page = paragraph["pages"][0] if paragraph.get("pages") else None
        match = PARAGRAPH_NUMBER.match(paragraph["number"])
        if not match:
            reasons.append(Reason("paragraph_out_of_sequence",
                                  f"paragraph number [{paragraph['number']}] is not a number", page))
            continue
        base, letter = int(match.group(1)), match.group(2)
        if letter:
            if base != base_seen:
                reasons.append(Reason("paragraph_out_of_sequence",
                                      f"[{paragraph['number']}] does not follow [{base}]", page))
            continue
        if base != expected:
            reasons.append(Reason("paragraph_out_of_sequence", f"expected [{expected}], found [{base}]", page))
        base_seen, expected = base, base + 1
    return CheckResult("paragraph_sequence", not reasons, reasons)


def check_footnote_pairing(result: dict) -> CheckResult:
    """Pass when every footnote has a marker, every marker a footnote, and the footnotes run 1 to N."""
    reasons: list[Reason] = []
    footnote_numbers = {f["number"] for f in result["footnotes"]}
    for footnote in result["footnotes"]:
        if not footnote.get("referenced_by"):
            reasons.append(Reason("footnote_without_marker",
                                  f"footnote {footnote['number']} has no marker in the text",
                                  footnote.get("page"), footnote.get("bbox")))
    for marker in result["footnote_markers"]:
        if marker["number"] not in footnote_numbers:
            reasons.append(Reason("marker_without_footnote", f"marker {marker['number']} has no footnote",
                                  marker.get("page"), marker.get("marker_bbox")))
    numbers = sorted(footnote_numbers)
    if numbers and numbers != list(range(1, numbers[-1] + 1)):
        missing = sorted(set(range(1, numbers[-1] + 1)) - footnote_numbers)
        reasons.append(Reason("footnote_out_of_sequence",
                              f"footnote numbers missing: {missing[:MISSING_NUMBERS_SHOWN]}"))
    return CheckResult("footnote_pairing", not reasons, reasons)
