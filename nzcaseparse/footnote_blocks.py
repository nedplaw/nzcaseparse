"""Footnote blocks: each page's footnote region cut into numbered footnotes, with the text that is not apparatus
handed back as body and the solicitors trailer read out."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .calibrate import Thresholds
from .elements import BBox, Document, Element, bbox_union
from .footer_lines import FOOTER_SIGNATURE, match_leading_footer_run, strip_footer_lines
from .footnote_lines import (
    first_numbered_line, is_lone_page_number, leads_a_row, looks_like_trailer, number_limit,
    rejoin_raised_footnote_openings, strip_page_number)
from .layout import Line, group_lines
from .page_regions import split_page_regions
from .patterns import SOLICITORS_LABEL, footnote_number
from .running_footer import running_footer_span_ids
from .solicitor_trailer import extract_trailer, trailer_continuation_records
from .style_runs import bold_runs_json, italic_runs_json
from .text import dehyphenate

_ENDS_SENTENCE = re.compile(r"[.!?][\"”')\]]*\s*$")
_WINDOW_MARGIN = 2.0  # pt above a number's row within which a token belongs to that footnote
_CONTINUATION_MARGIN = 1.0  # pt above the first number's row within which a token is not yet a continuation
_SAME_ROW_TOLERANCE = 3.0  # pt: two numbers this close in height are on one row
_ROW_CONTAINMENT_SHARE = 0.5  # share of a number's height a token must cover to be on the number's own row


@dataclass
class Footnote:
    number: int
    page: int
    text: str
    bbox: BBox  # the footnote's own first page only
    line_boxes: list[BBox]
    spans_pages: list[int]
    boxes: list[dict]  # [{"page": p, "bbox": (...)}], one union box per page the footnote runs over
    italic_runs: list[dict] = field(default_factory=list)
    bold_runs: list[dict] = field(default_factory=list)
    referenced_by: list[str] = field(default_factory=list)
    run_elements: list[Element] = field(default_factory=list, repr=False)  # the spans that built `text`, page by page


@dataclass
class FootnoteBlocks:
    footnotes: list[Footnote] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    reclaimed_lines: dict[int, list[Line]] = field(default_factory=dict)  # lines that were body, by page
    solicitors: list[dict] = field(default_factory=list)


@dataclass
class JoinedTokens:
    text: str
    line_boxes: list[BBox]
    elements: list[Element]  # in reading order


def join_tokens(tokens: list[Element]) -> JoinedTokens:
    """The tokens' text in reading order (a line-end hyphen rejoined, whitespace collapsed), a box per printed line,
    and the tokens in the order they were read."""
    lines = group_lines(tokens)
    text = re.sub(r"\s+", " ", dehyphenate("\n".join(line.text for line in lines).strip()))
    return JoinedTokens(text, [line.bbox for line in lines], [e for line in lines for e in line.elements])


def detect_footnotes(doc: Document, thresholds: Thresholds, body_left: float | None) -> FootnoteBlocks:
    """The footnotes of every page, in page order. A footnote that ends without a full stop carries on into the next
    page's region. `body_left` is the document's body margin (`document_body_left`), or None."""
    result = FootnoteBlocks()
    footer_ids = running_footer_span_ids(doc)
    carried: Footnote | None = None
    trailer_open = False
    for page in doc.pages:
        leading, _, region = split_page_regions(
            [e for e in doc.page_elements(page.number) if id(e) not in footer_ids],
            thresholds.apparatus_ceiling, page.footnote_rule_top)
        region = rejoin_raised_footnote_openings(strip_page_number(strip_footer_lines(region), page.width))
        trailer_was_open, trailer_open = trailer_open, False
        _return_leading_lines_as_body(leading, page.number, result)
        if not region:
            continue
        apparatus = _apparatus_lines(region, carried, trailer_was_open, body_left, page.number, result)
        elements = [e for line in apparatus for e in line.elements]
        if not elements:
            continue
        numbers = _footnote_numbers(apparatus, elements, number_limit(body_left, min(e.x0 for e in elements)))
        number_ids = {id(n) for n in numbers}
        blocks, continuation = _blocks_by_number(numbers, [e for e in elements if id(e) not in number_ids], page.number)
        trailer_open = _read_continuation(continuation, page, trailer_was_open, carried, result)
        result.footnotes.extend(blocks)
        carried = blocks[-1] if blocks and not _ENDS_SENTENCE.search(blocks[-1].text) else None
    return result


def _return_leading_lines_as_body(leading: list[Line], page: int, result: FootnoteBlocks) -> None:
    """A block quote carried to the top of a page is as small as a page header, so it lands in `leading`. Hand it back
    as body, leaving out a lone page number and a running footer."""
    footer = match_leading_footer_run(leading)
    footer_ids = {id(line) for line in footer[0]} if footer else set()
    body = [line for line in leading
            if not (is_lone_page_number(line) and not leads_a_row(line, leading))
            and id(line) not in footer_ids and not FOOTER_SIGNATURE.search(line.text)]
    if body:
        result.reclaimed_lines.setdefault(page, []).extend(body)


def _apparatus_lines(region: list[Line], carried: Footnote | None, trailer_was_open: bool,
                     body_left: float | None, page: int, result: FootnoteBlocks) -> list[Line]:
    """The lines of the region that are footnote apparatus. What is not is handed back as body: text above the first
    footnote number, or the whole region when it has no number, opens no trailer and continues nothing."""
    first = first_numbered_line(region, body_left)
    has_numbers = first < len(region)
    if carried is None and has_numbers:
        if region[:first]:
            result.reclaimed_lines.setdefault(page, []).extend(region[:first])
        return region[first:]
    if carried is None and not has_numbers and not looks_like_trailer(region) and not trailer_was_open:
        result.reclaimed_lines.setdefault(page, []).extend(region)
        return []
    return region


def _footnote_numbers(apparatus: list[Line], elements: list[Element], limit: float) -> list[Element]:
    """The spans that open a footnote: a number at the left margin that is the first thing printed on its row."""
    openers = line_openers(apparatus)
    return sorted((e for e in elements if footnote_number(e.text) is not None and e.x0 <= limit and id(e) in openers),
                  key=lambda e: e.top)


def line_openers(lines: list[Line]) -> set[int]:
    """`id()` of the spans that can open a footnote. A figure after the number is text. A number on a row 3pt or more
    lower than one already taken is the next footnote's own number, which row grouping folded into this line."""
    openers: set[int] = set()
    for line in lines:
        taken_tops: list[float] = []
        for element in line.elements:
            is_number = footnote_number(element.text) is not None
            if (is_number and not any(abs(element.top - top) < _SAME_ROW_TOLERANCE for top in taken_tops)) \
                    or not taken_tops:
                openers.add(id(element))
                taken_tops.append(element.top)
    return openers


def _blocks_by_number(numbers: list[Element], text_tokens: list[Element], page: int) -> tuple[list[Footnote], list[Element]]:
    """A footnote for each number: the tokens from its row down to the next number's row. Also the tokens above the
    first number, which continue a footnote from the page before."""
    row_tops = [min(n.top, row_top(n, text_tokens) or n.top) for n in numbers]
    first_top = row_tops[0] if row_tops else float("inf")
    continuation = [e for e in text_tokens if e.top < first_top - _CONTINUATION_MARGIN]
    blocks: list[Footnote] = []
    for index, number in enumerate(numbers):
        low = row_tops[index] - _WINDOW_MARGIN
        high = row_tops[index + 1] - _WINDOW_MARGIN if index + 1 < len(numbers) else float("inf")
        tokens = [e for e in text_tokens if low <= e.top < high]
        if not tokens:
            continue  # a lone digit, such as a page number
        joined = join_tokens(tokens)
        box = bbox_union(joined.line_boxes + [number.bbox])
        blocks.append(Footnote(
            number=int(number.text), page=page, text=joined.text, bbox=box, line_boxes=joined.line_boxes,
            spans_pages=[page], boxes=[{"page": page, "bbox": box}],
            italic_runs=italic_runs_json(joined.elements, joined.text), bold_runs=bold_runs_json(joined.elements, joined.text),
            run_elements=joined.elements))
    return blocks, continuation


def row_top(number: Element, text_tokens: list[Element]) -> float | None:
    """The top of the highest token on the number's own printed row, or None. A raised number is smaller than its
    text, so its own top can sit below the text's top; the row is the tokens that cover most of the number's height."""
    height = number.bottom - number.top
    if height <= 0:
        return None
    tops = [t.top for t in text_tokens
            if min(t.bottom, number.bottom) - max(t.top, number.top) >= _ROW_CONTAINMENT_SHARE * height]
    return min(tops, default=None)


def _read_continuation(continuation: list[Element], page, trailer_was_open: bool, carried: Footnote | None,
                       result: FootnoteBlocks) -> bool:
    """Read the tokens above a page's first footnote number: the solicitors trailer, then what is left, which goes
    onto the footnote carried from the page before. Returns whether the trailer is still open at the page's end."""
    lines = group_lines(continuation)
    before, records, after = extract_trailer(lines, page.width)
    if not records and trailer_was_open:
        more, consumed = trailer_continuation_records(lines, page.width)
        if more:
            records, before, after = more, [], lines[consumed:]
    result.solicitors.extend(records)
    label_last = bool(lines) and bool(SOLICITORS_LABEL.match(lines[-1].text.strip()))
    remaining = [e for line in before + after for e in line.elements]
    if remaining and carried is not None:
        _append_to_footnote(carried, remaining, page.number)
    elif remaining:
        text = join_tokens(remaining).text
        result.warnings.append(f"p{page.number}: footnote-region text with no number and no open footnote to "
                               f"continue: {text[:50]!r}")
    return (bool(records) or label_last) and not after


def _append_to_footnote(footnote: Footnote, tokens: list[Element], page: int) -> None:
    """Add a page's continuation text to a footnote, with its own box on that page. The style runs are found again in
    the whole text, because a page's runs are offset only within that page's piece."""
    joined = join_tokens(tokens)
    footnote.text = (footnote.text + " " + joined.text).strip()
    footnote.line_boxes.extend(joined.line_boxes)
    footnote.boxes.append({"page": page, "bbox": bbox_union(joined.line_boxes)})
    footnote.spans_pages.append(page)
    footnote.run_elements.extend(joined.elements)
    footnote.italic_runs = italic_runs_json(footnote.run_elements, footnote.text)
    footnote.bold_runs = bold_runs_json(footnote.run_elements, footnote.text)
