"""Cross-check of the document's table of contents against the headings the parser captured."""
from __future__ import annotations

import re
from collections import deque
from difflib import SequenceMatcher

from .paragraphs.toc_matching import (
    NEAR_MATCH_MAX_EXTRA_WORDS,
    heading_words,
    is_word_subsequence,
    strip_toc_pinpoint,
)

SAME_PARAGRAPH_TYPO_RATIO = 0.85  # difflib ratio at which two headings before one paragraph are one heading

# (start page, start top, end page, end top) of a "SUMMARY OF REASONS" preamble
SummarySpan = tuple[int, float, int, float]


def cross_check_key(text: str) -> str:
    """The comparison key: lower-case letters and digits only."""
    return re.sub(r"[^a-z0-9]+", "", text.lower())


class _ContentsQueues:
    """The table of contents' entries, one queue per distinct heading key, in document order."""

    def __init__(self, toc_entries: list[dict]) -> None:
        self.queues: dict[str, deque] = {}
        self._words: dict[str, list[str]] = {}
        for entry in toc_entries:
            if entry.get("paragraph") is None:
                continue
            key = cross_check_key(entry["heading"])
            self.queues.setdefault(key, deque()).append(entry)
            self._words.setdefault(key, heading_words(entry["heading"]))

    def near_match(self, text: str) -> deque | None:
        """A non-empty queue whose heading differs from `text` by a few inserted words."""
        candidate = heading_words(text)
        if not candidate:
            return None
        for key, words in self._words.items():
            queue = self.queues.get(key)
            if not queue:
                continue
            shorter, longer = (candidate, words) if len(candidate) <= len(words) else (words, candidate)
            extra = len(longer) - len(shorter)
            if extra > NEAR_MATCH_MAX_EXTRA_WORDS:
                continue
            if is_word_subsequence(shorter, longer):
                return queue
        return None

    def same_paragraph_match(self, key: str, heading: dict) -> deque | None:
        """A queue whose next entry is before the heading's paragraph and reads almost the same."""
        paragraph = heading.get("before_paragraph")
        for other_key, queue in self.queues.items():
            if (
                queue
                and queue[0].get("paragraph") == paragraph
                and SequenceMatcher(None, key, other_key).ratio() >= SAME_PARAGRAPH_TYPO_RATIO
            ):
                return queue
        return None


def _in_summary_of_reasons(heading: dict, spans: list[SummarySpan] | None) -> bool:
    if not spans:
        return False
    position = (heading["page"], heading["bbox"][1])
    return any((start_page, start_top) <= position < (end_page, end_top) for start_page, start_top, end_page, end_top in spans)


def _paragraph_ranges_without_toc(reasons: list[dict] | None) -> list[tuple[int, int | None]]:
    """The paragraph ranges of reasons blocks that print no table of contents of their own."""
    starts = [block for block in (reasons or []) if str(block.get("start_paragraph") or "").isdigit()]
    ranges: list[tuple[int, int | None]] = []
    for index, block in enumerate(starts):
        if not block.get("table_of_contents"):
            end = int(starts[index + 1]["start_paragraph"]) if index + 1 < len(starts) else None
            ranges.append((int(block["start_paragraph"]), end))
    return ranges


def _in_block_without_toc(heading: dict, ranges: list[tuple[int, int | None]]) -> bool:
    paragraph = str(heading.get("before_paragraph") or "")
    if not paragraph.isdigit():
        return False
    number = int(paragraph)
    return any(number >= low and (high is None or number < high) for low, high in ranges)


def _take_entry(queue: deque, paragraph: int | None) -> dict:
    """Pop the queue's row on the heading's own paragraph, else its next row in order."""
    entry = next((e for e in queue if e["paragraph"] == paragraph), None)
    if entry is None:
        return queue.popleft()
    queue.remove(entry)
    return entry


def toc_cross_check_warnings(
    toc_entries: list[dict],
    headings: list[dict],
    summary_spans: list[SummarySpan] | None = None,
    reasons: list[dict] | None = None,
) -> list[str]:
    """Warnings for a table-of-contents entry with no body heading, a body heading with no entry,
    and a pair that disagree on the paragraph that follows. No table of contents gives none."""
    if not toc_entries:
        return []
    contents = _ContentsQueues(toc_entries)
    untocd = _paragraph_ranges_without_toc(reasons)
    warnings: list[str] = []
    for heading in headings:
        text = heading["text"]
        stripped = strip_toc_pinpoint(text)
        if _in_summary_of_reasons(heading, summary_spans) or _in_block_without_toc(heading, untocd):
            continue
        key = cross_check_key(stripped)
        queue = (
            contents.queues.get(key)
            or contents.near_match(stripped)
            or contents.same_paragraph_match(key, heading)
        )
        if not queue:
            warnings.append(
                f"captured heading not found in table_of_contents: {text!r} "
                f"(before paragraph {heading['before_paragraph']})"
            )
            continue
        entry = _take_entry(queue, heading["before_paragraph"])
        if heading["before_paragraph"] is not None and heading["before_paragraph"] != entry["paragraph"]:
            warnings.append(
                f"heading {text!r} precedes paragraph {heading['before_paragraph']} but "
                f"table_of_contents lists it before paragraph {entry['paragraph']}"
            )
    for queue in contents.queues.values():
        for entry in queue:
            warnings.append(f"table_of_contents heading not found in body headings: {entry['heading']!r}")
    return warnings
