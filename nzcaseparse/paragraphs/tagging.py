"""The paragraph stage's entry point: every body line read in turn into numbered paragraphs and section headings."""
from __future__ import annotations

from ..calibrate import Thresholds
from ..elements import Document
from ..footnote_markers import Marker
from ..body_lines import body_lines
from ..layout import Line
from .body_line_reader import read_body_line
from .front_matter_lines import FrontMatterState, read_front_matter_line
from .heading_buffer import HeadingBuffer
from .heading_shape import OrderBanner, SummarySpan, body_margin, line_in_banner
from .loop_context import LoopContext
from .loop_opening import read_opening
from .marker_association import associate_markers
from .paragraph_text import append_line, rebuild_geometry
from .quotes import detect_quotes
from .records import Paragraph, TagResult
from .solicitors import split_paragraph_solicitors
from .toc_matching import heading_words, normalize_heading
from .trailing_heading import split_trailing_heading

TOC_BOX_TOLERANCE = 1.0  # points; a heading inside a contents row's box may overhang it by this much


def tag_paragraphs(
    doc: Document, thresholds: Thresholds, markers: list[Marker],
    reclaimed_lines: dict[int, list[Line]] | None = None,
    toc_headings: list[str] | None = None,
    order_banner: list[OrderBanner] | None = None,
    summary_spans: list[SummarySpan] | None = None,
    suppression_banners: list[OrderBanner] | None = None,
    toc_boxes: list[OrderBanner] | None = None,
    reasons_header_boxes: list[OrderBanner] | None = None,
) -> TagResult:
    """Read the document's body lines into numbered paragraphs, section headings and solicitors records, and tie
    each footnote marker in `markers` to its paragraph (the markers are updated in place).

    `toc_headings` and `toc_boxes` are the table of contents' entries and where they were printed; the three
    banner lists are the boxes the metadata stage found."""
    lines = body_lines(doc, thresholds, reclaimed_lines)
    toc_headings = toc_headings or []
    context = LoopContext(
        doc=doc, lines=lines, thresholds=thresholds, body_margin=body_margin(lines),
        toc_norm_set={normalize_heading(heading) for heading in toc_headings}, summary_spans=summary_spans,
        toc_word_lists=[heading_words(heading) for heading in toc_headings],
        order_banner_boxes=order_banner or [], suppression_banner_boxes=suppression_banners or [],
        reasons_header_boxes=reasons_header_boxes or [])
    buffer = HeadingBuffer(toc_boxes)
    paragraphs, state = _read_lines(context, buffer)
    headings = buffer.headings
    solicitors = _finish_paragraphs(paragraphs, headings, context)
    if not paragraphs:
        synthetic = _synthetic_paragraph(context, state.last_disposition_idx, solicitors)
        if synthetic is not None:
            paragraphs.append(synthetic)
    headings.sort(key=lambda heading: (heading["page"], heading["bbox"][1]))
    associate_markers(paragraphs, markers)
    headings = [heading for heading in headings if not _is_in_toc_box(heading, toc_boxes or [])]
    return TagResult(paragraphs=paragraphs, headings=headings, solicitors=solicitors)


def _read_lines(context: LoopContext, buffer: HeadingBuffer) -> tuple[list[Paragraph], FrontMatterState]:
    """Run every line through the loop's branches, in order. Returns the paragraphs opened and the front-matter facts
    gathered on the way; `buffer` collects the headings."""
    paragraphs: list[Paragraph] = []
    state = FrontMatterState()
    current: Paragraph | None = None
    skip = 0
    for index in range(len(context.lines)):
        if skip:
            skip -= 1
            continue
        opening = read_opening(index, context, buffer, current)
        if opening.paragraph is not None:
            current = opening.paragraph
            paragraphs.append(current)
        elif not opening.consumed:
            if current is None:
                skip = read_front_matter_line(index, context, state, buffer)
            else:
                skip = read_body_line(index, context, buffer, current)
    buffer.flush()
    return paragraphs, state


def _finish_paragraphs(paragraphs: list[Paragraph], headings: list[dict], context: LoopContext) -> list[dict]:
    """For each paragraph: cut a solicitors trailer and a fused heading off its end, rebuild its text and boxes, and
    find its quotes. Returns the solicitors records; fused headings are added to `headings`."""
    solicitors: list[dict] = []
    for index, paragraph in enumerate(paragraphs):
        solicitors.extend(split_paragraph_solicitors(paragraph, _page_width(context.doc)))
        next_number = paragraphs[index + 1].number if index + 1 < len(paragraphs) else None
        heading = split_trailing_heading(paragraph, next_number, context.toc_norm_set, context.body_margin)
        if heading is not None:
            headings.append(heading)
        rebuild_geometry(paragraph)
        paragraph.quotes = detect_quotes(paragraph.members, context.thresholds)
    return solicitors


def _synthetic_paragraph(context: LoopContext, last_reasons_index: int | None, solicitors: list[dict]) -> Paragraph | None:
    """For a document with no numbered paragraph: read a solicitors trailer from its lines into `solicitors`, and,
    when a "REASONS" heading was found, return its un-numbered prose as one paragraph numbered 1. An order-only
    judgment has no reasoning to record and gets None."""
    source = context.lines[last_reasons_index + 1:] if last_reasons_index is not None else context.lines
    synthetic = Paragraph(number="0", pages=[], boxes=[], text="")
    for line in source:
        if any(line_in_banner(line, box) for box in context.order_banner_boxes):
            continue  # already captured whole as the order banner
        append_line(synthetic, line, line.text)
    solicitors.extend(split_paragraph_solicitors(synthetic, _page_width(context.doc)))
    if last_reasons_index is None or not synthetic.members:
        return None
    synthetic.number = "1"
    synthetic.synthetic = True
    rebuild_geometry(synthetic)
    synthetic.quotes = detect_quotes(synthetic.members, context.thresholds)
    return synthetic


def _is_in_toc_box(heading: dict, toc_boxes: list[OrderBanner]) -> bool:
    """True when the heading sits inside a table-of-contents row's box: that is the row, not a body heading."""
    left, top, right, bottom = heading["bbox"]
    return any(
        page == heading["page"] and top >= box[1] - TOC_BOX_TOLERANCE and bottom <= box[3] + TOC_BOX_TOLERANCE
        and left >= box[0] - TOC_BOX_TOLERANCE and right <= box[2] + TOC_BOX_TOLERANCE
        for page, box in toc_boxes)


def _page_width(doc: Document) -> float:
    return doc.pages[0].width if doc.pages else 0.0
