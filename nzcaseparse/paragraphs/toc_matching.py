"""Match printed lines against the entries of the document's own table of contents."""
from __future__ import annotations

import re

from ..layout import Line
from .heading_shape import heading_shape

HEADING_LOOKAHEAD_MAX = 4  # lines a wrapped heading is tried over; the longest seen wraps over 2
TOC_ROW_LOOKAHEAD_MAX = 4  # lines a table-of-contents row is tried over; the longest seen wraps over 3
NEAR_MATCH_MAX_EXTRA_WORDS = 4  # words one heading may have over the other and still match it
WRAP_INDENT_TOLERANCE = 1.0  # points; a wrapped heading's lines share one left edge

TOC_PINPOINT = re.compile(r"\s*\[\d{1,3}\]\s*$")
DOT_LEADER = re.compile(r"\s*(?:[.…]\s*){3,}")
HEADING_WORD = re.compile(r"[a-zà-öø-ÿāēīōūĀĒĪŌŪ0-9'’-]+", re.I)  # an apostrophe or hyphen stays inside its word

_TRAILING_PUNCTUATION = re.compile(r"[?.:]+$")


def normalize_heading(text: str) -> str:
    """Lower case, three dots folded to one ellipsis glyph, a trailing "?", "." or ":" cut, all whitespace
    dropped. A heading and its table-of-contents entry compare equal through this."""
    collapsed = re.sub(r"\s+", " ", text.strip().lower()).replace("...", "…")
    return _TRAILING_PUNCTUATION.sub("", collapsed).strip().replace(" ", "")


def strip_toc_pinpoint(text: str) -> str:
    """The text without a trailing "[183]" pinpoint."""
    return TOC_PINPOINT.sub("", text)


def heading_words(text: str) -> list[str]:
    """The text as lower-case word tokens."""
    return [word.lower() for word in HEADING_WORD.findall(text)]


def is_word_subsequence(shorter: list[str], longer: list[str]) -> bool:
    """True when every word of `shorter` is in `longer`, in order, not necessarily next to each other."""
    remaining = iter(longer)
    return all(word in remaining for word in shorter)


def toc_near_match(candidate_text: str, toc_word_lists: list[list[str]] | None) -> bool:
    """True when the candidate's words and some entry's words differ only by words the longer one has extra
    (one to `NEAR_MATCH_MAX_EXTRA_WORDS` of them), every shared word matching in order."""
    if not toc_word_lists:
        return False
    candidate = heading_words(candidate_text)
    if not candidate:
        return False
    for entry in toc_word_lists:
        shorter, longer = (candidate, entry) if len(candidate) <= len(entry) else (entry, candidate)
        extra = len(longer) - len(shorter)
        if 0 < extra <= NEAR_MATCH_MAX_EXTRA_WORDS and is_word_subsequence(shorter, longer):
            return True
    return False


def match_toc_run(
    lines: list[Line], start: int, style: str, toc_norm_set: set[str],
    toc_word_lists: list[list[str]] | None = None,
) -> int:
    """The length of the shortest run of lines from `start` whose joined text is a table-of-contents entry,
    or 0. A run grows over following lines of the same style and left edge, up to `HEADING_LOOKAHEAD_MAX`.
    With no exact match, the whole run is tried once as a near match; a shorter prefix never is, or a
    wrapped entry's first line would match itself before its second line is joined."""
    left_edge = lines[start].x0
    texts = [lines[start].text]
    longest = min(HEADING_LOOKAHEAD_MAX, len(lines) - start)
    run_length = 1
    for length in range(1, longest + 1):
        if length > 1:
            line = lines[start + length - 1]
            if heading_shape(line) != style or abs(line.x0 - left_edge) >= WRAP_INDENT_TOLERANCE:
                break
            texts.append(line.text)
        run_length = length
        if normalize_heading(strip_toc_pinpoint(" ".join(texts))) in toc_norm_set:
            return length
    return run_length if toc_near_match(" ".join(texts), toc_word_lists) else 0


def _row_key(text: str) -> str:
    return normalize_heading(DOT_LEADER.sub(" ", text))


def match_toc_row_run(lines: list[Line], start: int, toc_norm_set: set[str]) -> int:
    """The length of the run of lines from `start` that is one table-of-contents row, or 0. A row's
    pinpoint closes it, so the run grows to the first line ending in one and is tested once there. When
    the pinpoint is on the row's first line, a lower-case line under it is the wrapped tail and joins."""
    texts = [lines[start].text]
    longest = min(TOC_ROW_LOOKAHEAD_MAX, len(lines) - start)
    for length in range(1, longest + 1):
        if length > 1:
            texts.append(lines[start + length - 1].text)
        if not TOC_PINPOINT.search(texts[-1]):
            continue
        without_pinpoint = strip_toc_pinpoint(" ".join(texts))
        if _row_key(without_pinpoint) in toc_norm_set:
            return length
        if start + length < len(lines):
            tail = lines[start + length].text
            if tail[:1].islower() and not TOC_PINPOINT.search(tail):
                if _row_key(without_pinpoint + " " + tail) in toc_norm_set:
                    return length + 1
        return 0
    return 0
