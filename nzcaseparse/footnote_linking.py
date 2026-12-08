"""Linking: each in-text marker paired with the footnote of its number."""
from __future__ import annotations

from dataclasses import dataclass

from .calibrate import Thresholds
from .elements import Document, Element
from .footnote_blocks import Footnote, detect_footnotes
from .footnote_lines import document_body_left
from .footnote_markers import Marker, anchor_element, detect_markers, is_raised, last_word
from .layout import Line
from .page_regions import split_page_regions


@dataclass
class LinkResult:
    markers: list[Marker]
    footnotes: list[Footnote]  # each lists its markers' ids in `referenced_by`
    warnings: list[str]
    reclaimed_lines: dict[int, list[Line]]  # lines that looked like apparatus but are body, by page
    solicitors: list[dict]


def link_footnotes(doc: Document, thresholds: Thresholds) -> LinkResult:
    """The document's markers and footnotes, paired by number. A marker or a footnote left unpaired is a warning."""
    markers = detect_markers(doc, thresholds)
    blocks = detect_footnotes(doc, thresholds, document_body_left(doc, thresholds))
    warnings = list(blocks.warnings)
    warnings.extend(_pair_by_page(markers, blocks.footnotes))
    _add_embedded_markers(doc, thresholds, blocks.footnotes, markers, blocks.reclaimed_lines)
    warnings.extend(f"p{footnote.page}: footnote {footnote.number} has no in-text marker referencing it"
                    for footnote in blocks.footnotes
                    if not footnote.referenced_by and len(footnote.spans_pages) == 1)
    return LinkResult(markers, blocks.footnotes, warnings, blocks.reclaimed_lines, blocks.solicitors)


def _pair_by_page(markers: list[Marker], footnotes: list[Footnote]) -> list[str]:
    """Add each marker's id to its footnote. Returns a warning for each marker with none."""
    by_page_and_number = {(footnote.page, footnote.number): footnote for footnote in footnotes}
    cited = {(marker.page, marker.number) for marker in markers}
    warnings: list[str] = []
    for marker in markers:
        footnote = by_page_and_number.get((marker.page, marker.number))
        if footnote is None and (marker.page + 1, marker.number) not in cited:
            # A footnote pushed whole onto the next page (see "Linking").
            footnote = by_page_and_number.get((marker.page + 1, marker.number))
        if footnote is None:
            warnings.append(f"p{marker.page}: in-text marker {marker.number} has no footnote block on its page")
        else:
            footnote.referenced_by.append(marker.id)
    return warnings


def _add_embedded_markers(doc: Document, thresholds: Thresholds, footnotes: list[Footnote], markers: list[Marker],
                          reclaimed_lines: dict[int, list[Line]]) -> None:
    """For each one-page footnote that no marker cites, look for a reference in the page's quoted text. One that is
    found becomes a new marker, paired with that footnote."""
    for footnote in footnotes:
        if footnote.referenced_by or len(footnote.spans_pages) != 1:
            continue
        lines = _quoted_lines(doc, thresholds, footnote.page, reclaimed_lines)
        found = _find_reference(lines, footnote.number, thresholds)
        if found is None:
            continue
        element, anchor = found
        marker = Marker(id=f"m{len(markers) + 1}", number=footnote.number, page=footnote.page,
                        marker_bbox=element.bbox, anchor_bbox=anchor.bbox if anchor else None,
                        anchor_text=anchor.text if anchor else None)
        markers.append(marker)
        footnote.referenced_by.append(marker.id)


def _quoted_lines(doc: Document, thresholds: Thresholds, page: int,
                  reclaimed_lines: dict[int, list[Line]]) -> list[Line]:
    """The page's text set small that is not footnote apparatus, top to bottom: the body region's lines with nothing
    above the apparatus ceiling, and the lines the footnote stage handed back as body."""
    body = split_page_regions(doc.page_elements(page), thresholds.apparatus_ceiling)[1]
    small = [line for line in body if max((e.size or 0.0) for e in line.elements) <= thresholds.apparatus_ceiling]
    return sorted(small + reclaimed_lines.get(page, []), key=lambda line: line.top)


def _find_reference(lines: list[Line], number: int,
                    thresholds: Thresholds) -> tuple[Element, Element | None] | None:
    """The first raised, marker-sized span reading `number` or "[number]", with the span it follows (or None)."""
    readings = (str(number), f"[{number}]")
    for line_index, line in enumerate(lines):
        for index, element in enumerate(line.elements):
            if (element.text.strip() in readings and thresholds.is_marker_size(element.size)
                    and (element.superscript is True or is_raised(element, line))):
                anchor = anchor_element(line, index)
                if anchor is None and line_index > 0:
                    anchor = last_word(lines[line_index - 1])
                return element, anchor
    return None
