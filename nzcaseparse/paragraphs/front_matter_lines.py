"""The tag loop's handling of a printed line before the document's first numbered paragraph: which front-matter
lines are section headings, and the four facts about the front matter the loop keeps as it goes."""
from __future__ import annotations

import re
from dataclasses import dataclass

from ..elements import is_bold
from ..judge_title import OPENING, FirstMatch
from ..layout import Line
from ..metadata.headings import DISPOSITION_BOUNDARY, GIVEN_BY
from ..metadata.order_banner import DELIVERY_NOTICE
from .furniture_lines import is_judge_heading_line, is_toc_furniture_line, writer_wraps_to_next_line
from .heading_buffer import HeadingBuffer
from .loop_context import LoopContext
from .heading_shape import is_real_heading, line_in_summary_of_reasons, heading_shape
from .toc_matching import match_toc_run

# A front-matter line that starts the judgment's own disposition heading: "JUDGMENT OF THE COURT", a bare "REASONS".
DISPOSITION_MARKER = FirstMatch(re.compile(
    r"^(?:(?:[\[(]?(?:OPEN|INTERIM|AMENDED|SEALED|DRAFT|ORAL|RESULTS?|COSTS|SUPPLEMENTARY|RESERVED|REDACTED"
    r"|FINAL|ANONYMISED|REASONS\s+FOR|ADDENDUM\s+TO)[\])]?)\s+){0,2}"
    r"(?:JUDGE?MENTS?|REASONS|COMMENT|SENTENCING\s+(?:NOTES|REMARKS|OF|BY)|SENTENCE\s+OF"
    r"|(?:(?:ORAL|TRIAL|PRE-EXAMINATION|PRE-TRIAL)\s+)?RULING)\b", re.I
), OPENING)

# A closing label of a High Court cover page's end matter ("Counsel:", "Solicitors/Counsel:", "Copy to:").
COVER_END_LABEL = re.compile(
    r"^(?:Counsel|Solicitors?|Copy(?:\s+(?:to|for))?)\s*(?:/\s*(?:Counsel|Solicitors|party)\s*)?:", re.I)

_SENTENCE_END = re.compile(r"[.!]$")
_PARAGRAPH_MARKER_START = re.compile(r"^\[\d{1,3}\]")


@dataclass
class FrontMatterState:
    """What the loop has seen so far in the front matter.

    `past_disposition`: a disposition heading has gone by, so a heading-shaped line can be a real heading even with
    no table of contents to confirm it. `past_judge_header`: a reasons block's judge-list header has gone by, so a
    heading under it is real even when the contents list does not cover that block. `last_disposition_idx`: the index
    of the last "REASONS" heading, where a document with no numbered paragraph starts its one synthetic paragraph.
    `in_cover_end_matter`: a High Court cover page's end matter (delivery notice, closing labels) is open, and
    nothing in it is a heading until the first bold line."""
    past_disposition: bool = False
    past_judge_header: bool = False
    last_disposition_idx: int | None = None
    in_cover_end_matter: bool = False


def read_front_matter_line(
    index: int, context: LoopContext, state: FrontMatterState, buffer: HeadingBuffer,
) -> int:
    """Read the line at `index`, one that did not open a paragraph, before any paragraph has opened. A heading it
    belongs to is collected into `buffer`; `state` is updated. Returns how many following lines it consumed.

    The caller has already skipped lines inside the order banner and the suppression banner."""
    is_end_matter_label = _track_cover_end_matter(index, context, state)
    is_disposition_line = _track_disposition(index, state, context)
    judge_skip = _track_judge_header(index, context, state)
    heading_skip = _capture_heading(index, context, state, buffer, is_disposition_line, is_end_matter_label)
    return heading_skip or judge_skip


def _track_cover_end_matter(index: int, context: LoopContext, state: FrontMatterState) -> bool:
    """Open or close the cover end matter. Returns whether the line is the label that opens it. Only after the
    disposition heading: the front matter's own "Counsel:" label comes before it."""
    lines, line = context.lines, context.lines[index]
    is_label = state.past_disposition and bool(
        DELIVERY_NOTICE.match(line.text) or COVER_END_LABEL.match(line.text))
    if is_label:
        state.in_cover_end_matter = True
    elif state.in_cover_end_matter and (
            all(is_bold(element) for element in line.elements if element.text.strip())
            # The line straight above [1] is the judgment's first heading, bold or not. A firm and address line
            # ends with an email, so it is not that.
            or (index + 1 < len(lines) and "@" not in line.text
                and _PARAGRAPH_MARKER_START.match(lines[index + 1].text))):
        state.in_cover_end_matter = False
    return is_label


def _track_disposition(index: int, state: FrontMatterState, context: LoopContext) -> bool:
    """Note a disposition heading. Returns whether the line is one. A line that ends in sentence punctuation is
    prose that happens to start with the word, never the heading."""
    text = context.lines[index].text
    is_disposition = bool(DISPOSITION_MARKER.match(text)) and not _SENTENCE_END.search(text)
    if is_disposition:
        state.past_disposition = True
        if text.upper().startswith("REASONS") and not re.match(r"REASONS\s*:", text, re.I):  # not the date label
            state.last_disposition_idx = index
    return is_disposition


def _track_judge_header(index: int, context: LoopContext, state: FrontMatterState) -> int:
    """Note a reasons block's judge-list header, and drop the trust it gives once a table of contents starts.
    Returns how many following lines the header takes (the wrapped end of its writer bracket)."""
    line = context.lines[index]
    if is_judge_heading_line(line.text):
        state.past_judge_header = True
        following = context.lines[index + 1].text if index + 1 < len(context.lines) else None
        return 1 if writer_wraps_to_next_line(line.text, following) else 0
    if is_toc_furniture_line(line.text, line.x0, context.doc.page(line.page).width):
        state.past_judge_header = False
    return 0


def _capture_heading(
    index: int, context: LoopContext, state: FrontMatterState, buffer: HeadingBuffer,
    is_disposition_line: bool, is_end_matter_label: bool,
) -> int:
    """Add the line to the heading run when it is a front-matter heading, else close the run. Returns how many
    following lines a multi-line table-of-contents match consumed."""
    line = context.lines[index]
    style = heading_shape(line)
    run_length = 0
    captured = False
    if style is not None:
        run_length = match_toc_run(context.lines, index, style, context.toc_norm_set) if context.toc_norm_set else 0
        is_toc_heading = run_length > 0 and not buffer.in_toc(line)
        is_post_disposition = _is_post_disposition_heading(
            line, context, state, is_disposition_line, is_end_matter_label)
        if is_toc_heading or is_post_disposition:
            captured = True
            if run_length > 1:
                buffer.start(context.lines[index:index + run_length], style)
            elif buffer.lines and buffer.continues(line, style):
                buffer.append(line)
            else:
                buffer.start([line], style)
    if not captured:
        buffer.flush()
    return run_length - 1 if captured and run_length > 1 else 0


def _is_post_disposition_heading(
    line: Line, context: LoopContext, state: FrontMatterState,
    is_disposition_line: bool, is_end_matter_label: bool,
) -> bool:
    """True when a heading-shaped line after the disposition heading is a real heading without the table of
    contents to confirm it. Needs one of: no table of contents, a judge-list header seen, or the line inside a
    summary of reasons."""
    text = line.text
    has_toc = bool(context.toc_norm_set)
    trusted = (not has_toc or state.past_judge_header
               or line_in_summary_of_reasons(line, context.summary_spans))
    if not (trusted and state.past_disposition and not state.in_cover_end_matter and not is_end_matter_label):
        return False
    # A disposition heading with content beyond the boilerplate ("REASONS FOR DECLINING LEAVE TO APPEAL") is a
    # heading; the boilerplate itself is captured elsewhere. That family is centred, so it skips the margin test.
    if is_disposition_line and DISPOSITION_BOUNDARY.match(text):
        return False
    if not (is_disposition_line or is_real_heading(line, context.body_margin)):
        return False
    page_width = context.doc.page(line.page).width
    return not (
        is_judge_heading_line(text)
        or GIVEN_BY.match(text)
        or is_toc_furniture_line(text, line.x0, page_width)
        or text == "Judgments"  # the header over an older Court of Appeal judges' index, before [1] only
        or (has_toc and text.lower() == "contents"))
