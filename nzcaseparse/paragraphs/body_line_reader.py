"""The tag loop's handling of a printed line after a paragraph has opened: furniture, table-of-contents rows,
section headings, a quoted provision's sub-headings, and ordinary prose."""
from __future__ import annotations

from dataclasses import dataclass

from ..layout import Line
from ..metadata.headings import GIVEN_BY
from .furniture_lines import is_judge_heading_line, is_toc_furniture_line, writer_wraps_to_next_line
from .heading_buffer import HeadingBuffer
from .heading_gap import gap_anomalous_heading
from .heading_shape import (
    HEADING_MAX_LENGTH, heading_length_ok, heading_shape, heading_style, is_real_heading, line_in_summary_of_reasons)
from .loop_context import LoopContext
from .paragraph_text import append_line
from .records import Paragraph
from .toc_matching import match_toc_row_run, match_toc_run

_SENTENCE_OR_BRACKET_END = ".!?]"
_CLOSING_INDENT_TOLERANCE = 1.0  # points; a quoted sub-heading's closing line sits at its first line's left edge


@dataclass(frozen=True)
class _HeadingRun:
    """How many lines from this one are a heading (0 for none). `from_structure_only` is true when the contents
    list has no entry for it and only its shape vouches for it. `lower_case_suspect` is true when the lower-case
    guard applies: a heading's own first line never opens lower case."""
    length: int
    from_structure_only: bool = False
    lower_case_suspect: bool = False


_NO_HEADING = _HeadingRun(0)


def read_body_line(index: int, context: LoopContext, buffer: HeadingBuffer, current: Paragraph) -> int:
    """Read the line at `index`, one that did not open a paragraph, with `current` open. Prose goes onto `current`,
    a heading into `buffer`, furniture nowhere. Returns how many following lines it consumed."""
    line = context.lines[index]
    if is_toc_furniture_line(line.text, line.x0, context.doc.page(line.page).width):
        return 0
    if is_judge_heading_line(line.text):
        return _read_judge_header(index, context, buffer)
    row_length = match_toc_row_run(context.lines, index, context.toc_norm_set)
    if row_length:
        buffer.flush()
        return row_length - 1
    style = heading_shape(line)
    if style is not None:
        return _read_styled_line(index, style, context, buffer, current)
    if _closes_quoted_heading(line, current):
        append_line(current, line, line.text, quote_heading=True)
    elif heading_length_ok(line) and gap_anomalous_heading(current, line, context.body_margin, context.toc_norm_set):
        buffer.add_closed(line)
    else:
        buffer.flush()
        append_line(current, line, line.text)
    return 0


def _read_judge_header(index: int, context: LoopContext, buffer: HeadingBuffer) -> int:
    """A later reasons block's judge-list header is furniture: it closes any heading run and takes with it the
    wrapped end of its writer bracket or the "(Given by X)" line under it. Returns how many lines that is."""
    buffer.flush()
    lines = context.lines
    following = lines[index + 1].text if index + 1 < len(lines) else None
    if writer_wraps_to_next_line(lines[index].text, following):
        return 1
    return 1 if following is not None and GIVEN_BY.match(following) else 0


def _read_styled_line(
    index: int, style: str, context: LoopContext, buffer: HeadingBuffer, current: Paragraph,
) -> int:
    """A line in one uniform style that is short and does not end a sentence: a heading, or else prose or a
    quoted provision's sub-heading."""
    line = context.lines[index]
    at_margin = is_real_heading(line, context.body_margin) and (
        max((element.size or 0.0) for element in line.elements) > context.thresholds.apparatus_ceiling)
    run = _heading_run(index, style, at_margin, context, buffer)
    if run.lower_case_suspect and not buffer.lines and line.text[:1].islower():
        run = _NO_HEADING
    if run.length == 0:
        buffer.flush()
        append_line(current, line, line.text, quote_heading=not at_margin)
        return 0
    return _collect_heading(index, style, run, context, buffer)


def _heading_run(
    index: int, style: str, at_margin: bool, context: LoopContext, buffer: HeadingBuffer,
) -> _HeadingRun:
    """Whether the line starts a heading. A table of contents confirms it; a line it does not list is still taken
    on shape alone unless the line above is an unfinished heading-shaped line (a case name wrapped mid-sentence).
    With no contents list, or inside a summary of reasons, shape alone decides."""
    if not at_margin:
        return _NO_HEADING
    line = context.lines[index]
    if not context.toc_norm_set or line_in_summary_of_reasons(line, context.summary_spans) or buffer.in_toc(line):
        return _HeadingRun(1, lower_case_suspect=True)
    length = match_toc_run(context.lines, index, style, context.toc_norm_set, context.toc_word_lists)
    from_structure_only = False
    if length == 0 and not _line_above_is_unfinished(index, context, buffer):
        length, from_structure_only = 1, True
    return _HeadingRun(length, from_structure_only, lower_case_suspect=length == 1)


def _line_above_is_unfinished(index: int, context: LoopContext, buffer: HeadingBuffer) -> bool:
    """True when no heading run is open and the line above is flush, heading-shaped by position, and does not
    end a sentence or a bracketed pinpoint. A heading that wraps always starts after a finished line."""
    if buffer.lines or index == 0:
        return False
    above = context.lines[index - 1]
    return bool(above.text) and is_real_heading(above, context.body_margin) and above.text[-1] not in _SENTENCE_OR_BRACKET_END


def _collect_heading(index: int, style: str, run: _HeadingRun, context: LoopContext, buffer: HeadingBuffer) -> int:
    """Put the heading line, or a whole wrapped contents entry, into the buffer. Returns the lines consumed."""
    line = context.lines[index]
    if run.length > 1:
        buffer.start(context.lines[index:index + run.length], style)
        return run.length - 1
    if buffer.lines and buffer.continues(line, style) and not _starts_new_unconfirmed_heading(line, run, buffer):
        buffer.append(line, run.from_structure_only)
    else:
        buffer.start([line], style, run.from_structure_only)
    return 0


def _starts_new_unconfirmed_heading(line: Line, run: _HeadingRun, buffer: HeadingBuffer) -> bool:
    """With shape alone vouching for either side, a line opening in upper case is a new heading, not the wrapped
    end of the one above: a wrap resumes mid-phrase in lower case, and appendix titles sit at one line pitch."""
    return (buffer.from_structure_only or run.from_structure_only) and not line.text[:1].islower()


def _closes_quoted_heading(line: Line, current: Paragraph) -> bool:
    """True when the line ends a quoted sub-heading run: it has the style and left edge of the quote-heading line
    just added, and is short. It may end a sentence, which no heading may open with."""
    if not current.members:
        return False
    last = current.members[-1]
    return (last.quote_heading
            and len(line.text) <= HEADING_MAX_LENGTH
            and abs(line.x0 - last.bbox[0]) < _CLOSING_INDENT_TOLERANCE
            and heading_style(line) == heading_style(Line(page=line.page, elements=last.elements)))
