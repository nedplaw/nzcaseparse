"""Text with italics, bold, block quotes and footnote markers spliced in, as Markdown."""
from __future__ import annotations

import re
import unicodedata

NEEDS_ESCAPE = re.compile(r"\*|<|\](?=\()")
TAG_TEXT = {"bold": "**", "italic": "*"}


def escape(text: str) -> str:
    """Backslash-escape the three sequences Markdown would otherwise consume: `*`, `<` and `](`."""
    return NEEDS_ESCAPE.sub(lambda m: "\\" + m.group(), text)


def _escape_at(text: str, pos: int) -> str:
    ch = text[pos]
    if ch == "*" or ch == "<" or (ch == "]" and text[pos + 1:pos + 2] == "("):
        return "\\" + ch
    return ch


def _locate_quote_spans(text: str, quotes: list[dict]) -> list[tuple[int, int]]:
    spans = []
    cursor = 0
    for quote in quotes:
        index = text.find(quote["text"], cursor)
        if index < 0:
            continue
        spans.append((index, index + len(quote["text"])))
        cursor = index + len(quote["text"])
    return spans


def _is_punct(ch: str) -> bool:
    return unicodedata.category(ch)[0] in "PS"


def _is_word_char(ch: str) -> bool:
    return not ch.isspace() and not _is_punct(ch)


def _clear_unbridged_whitespace(text: str, flags: list[bool]) -> None:
    n = len(text)
    i = 0
    while i < n:
        if not text[i].isspace():
            i += 1
            continue
        j = i
        while j < n and text[j].isspace():
            j += 1
        bridged = 0 < i and j < n and flags[i - 1] and flags[j] and all(flags[i:j])
        flags[i:j] = [bridged] * (j - i)
        i = j


def _clear_unflankable_edge_punctuation(text: str, flags: list[bool]) -> None:
    n = len(text)
    i = 0
    while i < n:
        if not flags[i]:
            i += 1
            continue
        start = i
        while i < n and flags[i]:
            i += 1
        end = i
        while start < end and _is_punct(text[start]) and 0 < start and _is_word_char(text[start - 1]):
            flags[start] = False
            start += 1
        while end > start and _is_punct(text[end - 1]) and end < n and _is_word_char(text[end]):
            end -= 1
            flags[end] = False


def _style_flags(text: str, seg_start: int, runs: list[dict]) -> list[bool]:
    """One flag per character of the segment: true where a run covers it and Markdown can flank it."""
    n = len(text)
    flags = [False] * n
    for run in runs:
        if "start" not in run or "end" not in run:
            continue
        for i in range(max(run["start"] - seg_start, 0), min(run["end"] - seg_start, n)):
            flags[i] = True
    while True:
        before = list(flags)
        _clear_unbridged_whitespace(text, flags)
        _clear_unflankable_edge_punctuation(text, flags)
        if flags == before:
            return flags


def _run_ends(flags: list[bool]) -> list[int]:
    """For each index, where the run of true flags it belongs to ends (the index itself when false)."""
    ends = [0] * (len(flags) + 1)
    ends[len(flags)] = len(flags)
    for i in range(len(flags) - 1, -1, -1):
        ends[i] = ends[i + 1] if flags[i] else i
    return ends


def _markers_by_position(marker_points: list[tuple[int, int]], seg_start: int,
                         seg_end: int) -> dict[int, list[int]]:
    at: dict[int, list[int]] = {}
    for offset, number in marker_points:
        if seg_start < offset <= seg_end or offset == seg_start == 0:
            at.setdefault(offset - seg_start, []).append(number)
    return at


def apply_inline_markup(text: str, seg_start: int, italic_runs: list[dict],
                        marker_points: list[tuple[int, int]],
                        bold_runs: list[dict] = ()) -> str:
    """`text` is a segment starting at `seg_start` in the paragraph's text; runs and marker
    offsets are paragraph-absolute. Returns it with emphasis, footnote markers and escapes."""
    markers_at = _markers_by_position(marker_points, seg_start, seg_start + len(text))
    flags = {"bold": _style_flags(text, seg_start, bold_runs),
             "italic": _style_flags(text, seg_start, italic_runs)}
    run_end = {tag: _run_ends(f) for tag, f in flags.items()}

    out: list[str] = []
    open_tags: list[str] = []
    for pos in range(len(text) + 1):
        wanted = {tag: pos < len(text) and flags[tag][pos] for tag in flags}
        first_unwanted = next((k for k, tag in enumerate(open_tags) if not wanted[tag]), None)
        if first_unwanted is not None:
            while len(open_tags) > first_unwanted:
                out.append(TAG_TEXT[open_tags.pop()])
        out.extend(f"[^{number}]" for number in markers_at.get(pos, ()))
        at_whitespace = pos < len(text) and text[pos].isspace()
        to_open = [t for t in ("bold", "italic") if wanted[t] and t not in open_tags and not at_whitespace]
        to_open.sort(key=lambda t: -run_end[t][pos])
        for tag in to_open:
            out.append(TAG_TEXT[tag])
            open_tags.append(tag)
        if pos < len(text):
            out.append(_escape_at(text, pos))
    return "".join(out)


def render_paragraph_text(text: str, quotes: list[dict], italic_runs: list[dict],
                          marker_points: list[tuple[int, int]],
                          bold_runs: list[dict] = ()) -> str:
    """A paragraph's text, each block quote set off as its own `> ` block."""
    blocks: list[str] = []
    cursor = 0
    for start, end in _locate_quote_spans(text, quotes):
        if start > cursor:
            blocks.append(apply_inline_markup(text[cursor:start], cursor, italic_runs, marker_points, bold_runs))
        quoted = apply_inline_markup(text[start:end], start, italic_runs, marker_points, bold_runs)
        blocks.append("\n\n> " + quoted + "\n\n")
        cursor = end
    if cursor < len(text):
        blocks.append(apply_inline_markup(text[cursor:], cursor, italic_runs, marker_points, bold_runs))
    return "".join(blocks)


def styled(text: str, record: dict) -> str:
    """A heading, contents entry or footnote: `text` with the record's own italic and bold runs applied."""
    return apply_inline_markup(text, 0, record.get("italic_runs") or [], [], record.get("bold_runs") or [])
