"""Two tests the order-banner scan uses to decide where the order ends: a line that can only follow an order, and a
bracketed number that is part of one."""
from __future__ import annotations

import re

from ..patterns import PARA_MARKER
from .patterns import TOC_COLUMN_HEADER
from .reasons_index_entry import match_reasons_index_entry

_TABLE_OF_CONTENTS_LINE = re.compile(r"^Table\s+of\s+Contents(?:\s+Para\s*No\.?)?$", re.I)
# Printed as one row, or as two lines: "Judgments" over a right-hand "Paragraph No".
_JUDGES_INDEX_HEADER = re.compile(
    r"^(?:Judgments?(?:\s+Para(?:graph)?\s+(?:No\.?|Number))?|Para(?:graph)?\s+(?:No\.?|Number))$")
_UPPER_CASE_REASONS_HEADING = re.compile(r"^\(?REASONS\b")
_SENTENCE_CONTINUATION = ",.;:)]-–"


def ends_the_order(text: str) -> bool:
    """True for a line that can only be what follows an order, never order text: an upper-case reasons heading,
    "Table of Contents", the "Para No" column header, or the header or a row of a judges' index."""
    text = text.strip()
    if _TABLE_OF_CONTENTS_LINE.match(text) or TOC_COLUMN_HEADER.match(text):
        return True
    if _JUDGES_INDEX_HEADER.match(text) or match_reasons_index_entry(text):
        return True
    return text.isupper() and bool(_UPPER_CASE_REASONS_HEADING.match(text))


def marker_line_is_order_text(text: str, previous_text: str) -> bool:
    """True for a Supreme Court line starting "[n]" that belongs to the order and not to the body.

    That is a marker whose text carries on a sentence (lower case or punctuation after it), or one that follows a
    line ending in a colon, where it opens a numbered ground."""
    after = PARA_MARKER.sub("", text).strip()
    if after and (after[0].islower() or after[0] in _SENTENCE_CONTINUATION):
        return True
    return previous_text.rstrip().endswith(":")
