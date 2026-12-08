"""The one public entry point: a PDF in, a verified result out."""
from __future__ import annotations

from pathlib import Path

import pymupdf

from .appendices import split_appendices
from .calibrate import calibrate
from .counsel_cross_check import counsel_cross_check_warnings
from .elements import Document
from .extract import extract_document
from .footnote_linking import link_footnotes
from .metadata import parse_metadata
from .metadata.front_matter import front_matter_lines
from .metadata.summary_spans import summary_of_reasons_spans
from .paragraphs.renumber import renumber_repeated_block
from .paragraphs.tagging import tag_paragraphs
from .preamble import find_preamble
from .raw_text import add_raw_text
from .result_json import footnote_json, heading_json, marker_json, paragraph_json
from .sign_off import split_judge_sign_off
from .solicitor_records import above_appendix, add_solicitors
from .solicitor_trailer import cover_page_solicitors
from .source_check import is_court_issued
from .tag_inputs import read_tag_inputs
from .toc_cross_check import toc_cross_check_warnings
from .verify import attach_verification
from .verify.geometry import has_text_layer
from .verify.report import unsupported_result


def parse_pdf(pdf_path: str | Path, include_unsupported_output: bool = False) -> dict:
    """Parse one judgment PDF and verify the result.

    A file the parser will not read (unreadable, scanned, a law report, another court, a date out of range) returns
    only `source` and `verification`, unless `include_unsupported_output` is set and the file is readable but out
    of range: the whole parse is then returned with an `unsupported` verification."""
    pdf_path = Path(pdf_path)
    try:
        doc = extract_document(pdf_path)
    except pymupdf.FileDataError as error:
        return unsupported_result(pdf_path.name, "unreadable_pdf", str(error))
    if not doc.pages:
        return unsupported_result(doc.source, "unreadable_pdf", "no page could be read")
    if doc.repaired:
        return unsupported_result(doc.source, "unreadable_pdf", "the file is damaged and was repaired on opening")
    if not has_text_layer(doc) and not include_unsupported_output:
        return unsupported_result(doc.source, "no_text_layer")
    if not is_court_issued(front_matter_lines(doc)):
        return unsupported_result(doc.source, "not_court_issued")
    return attach_verification(parse_document(doc), doc, include_unsupported_output)


def parse_document(doc: Document) -> dict:
    """Every parsing stage on an extracted document. The result carries the stages' own `warnings`, which
    `attach_verification` reads and removes."""
    thresholds = calibrate(doc)
    body_doc, appendices = split_appendices(doc, thresholds)
    linked = link_footnotes(body_doc, thresholds)
    md = parse_metadata(body_doc, thresholds)
    inputs = read_tag_inputs(md)
    summary_spans = summary_of_reasons_spans(body_doc)
    tagged = tag_paragraphs(
        body_doc, thresholds, linked.markers, linked.reclaimed_lines, inputs.toc_headings, inputs.order_banner,
        summary_spans, inputs.suppression_banners, inputs.toc_boxes, inputs.reasons_header_boxes,
    )
    renumbered = renumber_repeated_block(tagged.paragraphs, linked.markers)
    sign_off = split_judge_sign_off(tagged.paragraphs, tagged.headings, body_doc, thresholds)
    if sign_off:
        md.set("judge_sign_off", *sign_off)
    metadata = md.to_dict()
    _add_solicitor_records(metadata, md, body_doc, appendices, linked.solicitors + tagged.solicitors)
    add_raw_text(metadata, doc)
    reasons = md.fields.get("reasons")
    warnings = (
        linked.warnings
        + toc_cross_check_warnings(inputs.toc_entries, tagged.headings, summary_spans, reasons.value if reasons else None)
        + counsel_cross_check_warnings(metadata.get("counsel") or [], metadata.get("parties") or [])
    )
    result = {
        "source": body_doc.source,
        "source_site": None,
        "source_url": None,
        "calibration": {
            "body_size": thresholds.body_size,
            "apparatus_ceiling": round(thresholds.apparatus_ceiling, 2),
            "superscript_ceiling": round(thresholds.superscript_ceiling, 2),
        },
        "pages": [{"page": p.number, "width": round(p.width, 1), "height": round(p.height, 1)} for p in body_doc.pages],
        "metadata": metadata,
        "preamble": [],
        "paragraphs": [paragraph_json(p) for p in tagged.paragraphs],
        "headings": [heading_json(h) for h in tagged.headings],
        "footnote_markers": [marker_json(m) for m in linked.markers],
        "footnotes": [footnote_json(f) for f in linked.footnotes],
        "appendices": appendices,
        "warnings": warnings,
    }
    if renumbered:
        result["_renumbered"] = renumbered
    result["preamble"] = find_preamble(result, body_doc, thresholds)
    return result


def _add_solicitor_records(metadata: dict, md, doc: Document, appendices: list[dict], solicitors: list[dict]) -> None:
    court = md.fields.get("court")
    if not solicitors and court is not None and "HIGH COURT" in str(court.value).upper():
        solicitors = cover_page_solicitors(doc)
    add_solicitors(metadata, above_appendix(solicitors, appendices))
