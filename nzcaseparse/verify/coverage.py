"""What the PDF prints that the finished Markdown does not hold: every span's words are looked for in it,
each printed occurrence needing its own. What is not there
is either a deliberate omission, added to `removed`, or lost, added to the text ledger's reasons."""
from __future__ import annotations

import re
from collections import defaultdict
from itertools import accumulate
from typing import Optional, Sequence

from ..elements import Document, Element
from ..markdown import render_markdown
from .geometry import centre_in, tokens
from .ledger_items import Item, box_area, collect_items, resolve_owner, round_box
from .ledger_removed import classify, footer_citation_lines, small_caps_row_labels
from .model import CheckResult, Reason

SAME_LINE = 3  # points between the tops of two spans of one printed word
TOUCHING = 1  # points; a wider gap than this is a space between words
MAX_PARTS = 3  # the most pieces one printed word is looked for as

FOOTNOTE_REFERENCE = re.compile(r"\[\^\d+\]:?")
# A label printed in front of a name on one line; the Markdown keeps the name and not the label.
LEADING_LABEL = re.compile(r"^(?:copy to|copy for|copy)\b:?", re.I)

# Text the renderer writes itself, which must not stand in for page text.
_GENERATED = (
    re.compile(r"(?m)^# .*$"),  # the title, built from the footer or the parties
    re.compile(r"(?m)^\| \| Party \|(?: Role \|)?$"),
    re.compile(r"\*\*SUPPRESSION ORDER:\*\*"),
    re.compile(r"(?m)^## Text the parser did not place$"),
    re.compile(r"(?m)^\*The parser read these words .*\*$"),
    re.compile(r"(?m)^- Page \d+(?::|,)(?: field `\w+`:)?"),
    re.compile(r"(?ms)^## Notes$.*"),
)


class _Words:
    """The Markdown's words, each of which can be used once."""

    def __init__(self, markdown: str) -> None:
        for pattern in (*_GENERATED, FOOTNOTE_REFERENCE):
            markdown = pattern.sub(" ", markdown)
        self._words = tokens(markdown)
        self._used = bytearray(len(self._words))
        self._joined: Optional[str] = None
        self._at: dict[str, list[int]] = defaultdict(list)
        for position, word in enumerate(self._words):
            self._at[word].append(position)

    def take_block(self, text: str) -> bool:
        """Use the first unused stretch of whole words that spells `text`, however each breaks it into words."""
        wanted = "".join(tokens(text))
        if not wanted:
            return True
        if self._joined is None:
            self._joined = "".join(self._words)
            ends = list(accumulate(len(w) for w in self._words))
            self._starts = {end - len(w): i for i, (end, w) in enumerate(zip(ends, self._words))}
            self._ends = {end: i + 1 for i, end in enumerate(ends)}
        at = self._joined.find(wanted)
        while at >= 0:
            first, last = self._starts.get(at), self._ends.get(at + len(wanted))
            if first is not None and last is not None and not any(self._used[first:last]):
                self._used[first:last] = b"\x01" * (last - first)
                return True
            at = self._joined.find(wanted, at + 1)
        return False

    def take_run(self, run: list[str]) -> bool:
        """Use the first unused place where `run` appears word for word."""
        for start in self._at.get(run[0], ()):
            end = start + len(run)
            if self._words[start:end] == run and not any(self._used[start:end]):
                self._used[start:end] = b"\x01" * len(run)
                return True
        return False

    def take_split(self, word: str) -> bool:
        """Use neighbouring words that spell `word` between them."""
        for cut in range(1, len(word)):
            if self.take_run([word[:cut], word[cut:]]):
                return True
        return False


def _continues_word(before: Element, after: Element) -> bool:
    """True when `after` carries on the word `before` ends with: on the same line with no space, or on the next
    line after a hyphen."""
    if before.page != after.page:
        return False
    if abs(after.top - before.top) <= SAME_LINE:
        return not (before.space_after or after.space_before) and after.x0 - before.x1 <= TOUCHING
    return before.text.rstrip().endswith(("-", "­", "‐"))


def _join_broken_words(spans: list[Element], words: list[list[str]], markdown: _Words) -> None:
    """Take a word printed in two or more spans as one, moving it out of `words` when the Markdown has it whole."""
    for i in range(len(spans) - 1):
        for size in range(2, MAX_PARTS + 1):
            group = spans[i:i + size]
            if len(group) < size or not all(_continues_word(a, b) for a, b in zip(group, group[1:])):
                break
            parts = words[i:i + size]
            if not all(parts) or any(len(p) != 1 for p in parts[1:-1]):
                continue
            joined = parts[0][-1] + "".join(p[0] for p in parts[1:])
            if markdown.take_run([joined]):
                parts[0].pop()
                for part in parts[1:]:
                    part.pop(0)
                break


def _owner_of(element: Element, by_page: dict, items: Sequence[Item]) -> Optional[Item]:
    hits: dict[int, float] = {}
    for j, bbox in by_page.get(element.page, ()):
        if centre_in(element, element.page, bbox):
            hits[j] = min(hits.get(j, float("inf")), box_area(bbox))
    owner, _ = resolve_owner(hits, list(items))
    return None if owner is None else items[owner]


def _outside_body(spans: list[Element], markdown: _Words, items: Sequence[Item],
                  differing: set[str]) -> list[Element]:
    """The spans not already accounted for by a footnote marker or by a body item the Markdown holds whole. A
    body item named in `differing` does not spell what the page prints, so its spans are looked for one by one."""
    held = {id(item) for item in sorted((i for i in items if i.kind == "body" and i.key not in differing),
                                        key=lambda i: -len(i.text or ""))
            if markdown.take_block(item.text or "")}
    held |= {id(item) for item in items if item.kind == "marker"}
    by_page: dict = defaultdict(list)
    for j, item in enumerate(items):
        for page, bbox in item.boxes:
            by_page[page].append((j, list(bbox)))
    return [e for e in spans if id(_owner_of(e, by_page, items)) not in held]


def missing_from_markdown(doc: Document, markdown: str, removed: list[dict], items: Sequence[Item] = (),
                          differing: frozenset | set = frozenset(),
                          listed: frozenset | set = frozenset()) -> list[tuple[Element, list[str]]]:
    """(span, its words not found) for each span with a word the Markdown does not hold, in the document's order.
    A span listed in `removed` was left out on purpose and is not looked for. `items` are the ledger's owners.
    `listed` are the (page, box) of spans already reported lost: each uses up its own words and is not returned."""
    left_out = {(r["page"], tuple(r["bbox"])) for r in removed}
    spans = [e for e in doc.elements
             if tokens(e.text) and (e.page, tuple(round_box(e.bbox))) not in left_out]
    available = _Words(markdown)
    spans = _outside_body(spans, available, items, set(differing))
    for element in [e for e in spans if (e.page, tuple(round_box(e.bbox))) in listed]:
        available.take_run(tokens(element.text))
    spans = [e for e in spans if (e.page, tuple(round_box(e.bbox))) not in listed]
    words = [tokens(e.text) for e in spans]
    _join_broken_words(spans, words, available)
    # Longest first, so a short span cannot use up a word that belongs to a longer run.
    unmatched = [i for i in sorted(range(len(spans)), key=lambda i: -len(words[i]))
                 if words[i] and not available.take_run(words[i])]
    missing = []
    for i in sorted(unmatched):
        lost = [w for w in words[i] if not (available.take_run([w]) or available.take_split(w))]
        if lost:
            missing.append((spans[i], lost))
    return missing


def _account(result: dict, doc: Document, ledger_reasons: list[Reason], removed: list[dict],
             items: list[Item]) -> tuple[list[Reason], list[dict]]:
    """One pass: render the Markdown with what has been found so far, and return the new `text_lost` reasons
    and new deliberate omissions."""
    found = {"reasons": [r.to_dict("text_ledger") for r in ledger_reasons]}
    markdown = render_markdown({**result, "removed": removed, "verification": found})
    differing = {r.message.split(":", 1)[0] for r in ledger_reasons if r.code == "text_mismatch"}
    listed = {(r.page, tuple(r.bbox or ())) for r in ledger_reasons if r.code == "text_lost"}
    found_missing = missing_from_markdown(doc, markdown, removed, items, differing, listed)
    missing = [element for element, _ in found_missing]
    metadata, has_appendices = result["metadata"], bool(result.get("appendices"))
    row_label = small_caps_row_labels(missing, metadata)
    row_label.update(footer_citation_lines(missing, doc))
    reasons, omitted = [], []
    for element, lost in found_missing:
        box, text = round_box(element.bbox), element.text.strip()
        why = classify(doc, element, set(), metadata, has_appendices) or row_label.get(id(element))
        label = LEADING_LABEL.match(text)
        if not why and label and set(lost) <= set(tokens(label.group(0))):
            why, text = "label", label.group(0)
        if why:
            omitted.append({"page": element.page, "bbox": box, "text": text, "reason": why})
        else:
            reasons.append(Reason("text_lost", f"{element.text.strip()!r} is in no output field", element.page, box))
    return reasons, omitted


def add_unshown_text(result: dict, doc: Document, ledger: CheckResult,
                     removed: list[dict]) -> tuple[CheckResult, list[dict]]:
    """Account for every span the Markdown does not hold. Returns the ledger check with a `text_lost` reason for
    each one lost, and `removed` with each deliberate omission added. Passes repeat until one finds nothing new,
    because listing lost text changes the Markdown the next pass reads."""
    items = collect_items(result)
    reasons, removed = list(ledger.reasons), list(removed)
    while True:
        new_reasons, omitted = _account(result, doc, reasons, removed, items)
        if not new_reasons and not omitted:
            return CheckResult(ledger.name, not reasons, reasons, ledger.notes), removed
        reasons += new_reasons
        removed += omitted
