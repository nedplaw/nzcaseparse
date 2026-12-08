import pymupdf

from nzcaseparse.elements import Document
from nzcaseparse.pipeline import parse_document, parse_pdf
from tests.factories import make_doc, word


def _write_pdf(path, lines, size=12.0):
    document = pymupdf.open()
    page = document.new_page(width=595.2, height=841.8)
    for index, text in enumerate(lines):
        page.insert_text((113.4, 90 + 20 * index), text, fontsize=size)
    document.save(path)
    return path


def _code(result):
    return [r["code"] for r in result["verification"]["reasons"]]


def test_a_file_pymupdf_cannot_open_is_unreadable(tmp_path):
    path = tmp_path / "broken.pdf"
    path.write_bytes(b"this is not a pdf")
    result = parse_pdf(path)
    assert result["source"] == "broken.pdf"
    assert result["verification"]["status"] == "unsupported"
    assert "unreadable_pdf" in str(result["verification"])


def test_a_pdf_with_no_text_is_unsupported_for_want_of_a_text_layer(tmp_path):
    document = pymupdf.open()
    document.new_page()
    document.save(tmp_path / "blank.pdf")
    result = parse_pdf(tmp_path / "blank.pdf")
    assert set(result) == {"source", "source_site", "source_url", "verification"}
    assert "no_text_layer" in str(result["verification"])


def test_a_law_report_is_not_court_issued(tmp_path):
    path = _write_pdf(tmp_path / "report.pdf", ["Supreme Court of New Zealand", "Wellington; [1990] NZCA 12", "Text of the report."])
    result = parse_pdf(path)
    assert set(result) == {"source", "source_site", "source_url", "verification"}
    assert "not_court_issued" in str(result["verification"])


def test_a_court_issued_pdf_is_parsed_and_verified(tmp_path):
    path = _write_pdf(tmp_path / "2020-NZSC-1.pdf", [
        "IN THE SUPREME COURT OF NEW ZEALAND", "SC 1/2020 [2020] NZSC 1", "BETWEEN A B", "Appellant", "AND C D", "Respondent",
        "[1] This is the first paragraph of the judgment and it has some words.",
        "[2] This is the second paragraph of the judgment and it has some words.",
    ])
    result = parse_pdf(path)
    assert result["source"] == "2020-NZSC-1.pdf"
    assert [p["number"] for p in result["paragraphs"]] == ["1", "2"]
    assert result["verification"]["tier"] == "experimental"
    assert "warnings" not in result and "removed" in result


def test_the_result_has_preamble_just_before_paragraphs():
    doc = make_doc({1: [word("[1]", 100, 100), word("Some body text here.", 140, 100, width=120)]})
    result = parse_document(doc)
    keys = list(result)
    assert keys.index("preamble") + 1 == keys.index("paragraphs")
    assert keys[:5] == ["source", "source_site", "source_url", "calibration", "pages"]
    assert result["pages"] == [{"page": 1, "width": 612.0, "height": 792.0}]


def test_the_result_carries_the_stages_warnings_for_verification_to_read():
    result = parse_document(make_doc({1: [word("[1]", 100, 100), word("Some text.", 140, 100, width=60)]}))
    assert result["warnings"] == [] and result["appendices"] == []
    assert "_renumbered" not in result


def test_a_document_with_no_pages_is_unreadable(monkeypatch, tmp_path):
    monkeypatch.setattr(pipeline, "extract_document", lambda path: Document(source="empty.pdf", pages=[], elements=[]))
    result = pipeline.parse_pdf(tmp_path / "empty.pdf")
    assert result["source"] == "empty.pdf" and "no page could be read" in str(result["verification"])


def test_a_truncated_file_that_opens_repaired_is_unreadable(tmp_path):
    path = _write_pdf(tmp_path / "full.pdf", ["IN THE SUPREME COURT OF NEW ZEALAND"] + [f"line {i}" for i in range(40)])
    data = path.read_bytes()
    cut = tmp_path / "cut.pdf"
    cut.write_bytes(data[: len(data) * 6 // 10])
    result = parse_pdf(cut)
    assert result["verification"]["status"] == "unsupported"
    assert "unreadable_pdf" in str(result["verification"])


def test_unsupported_output_can_be_asked_for_on_a_file_with_no_text_layer(tmp_path):
    document = pymupdf.open()
    document.new_page()
    document.save(tmp_path / "blank.pdf")
    result = parse_pdf(tmp_path / "blank.pdf", include_unsupported_output=True)
    assert "paragraphs" in result and "no_text_layer" in str(result["verification"])


def test_a_repeated_block_of_paragraph_numbers_is_renumbered_and_noted():
    words = []
    for index, number in enumerate(["1", "2", "1", "2"]):
        top = 100 + 40 * index
        words += [word(f"[{number}]", 100, top), word(f"Sentence number {index} here.", 140, top, width=150)]
    result = parse_document(make_doc({1: words}))
    assert [p["number"] for p in result["paragraphs"]] == ["1", "2", "3", "4"]
    assert result["_renumbered"]


def test_a_high_court_cover_page_firm_is_read_when_nothing_else_found_one(tmp_path):
    path = _write_pdf(tmp_path / "2020-NZHC-1.pdf", [
        "IN THE HIGH COURT OF NEW ZEALAND", "AUCKLAND REGISTRY", "CIV-2020-404-1 [2020] NZHC 1",
        "Solicitors:", "Some Firm, Auckland for the Plaintiff",
    ])
    result = parse_pdf(path)
    assert result["metadata"]["solicitors"] == [{"firm or name": "Some Firm, Auckland", "for": "the Plaintiff"}]


def test_calibration_and_page_sizes_are_rounded():
    words = [word("[1]", 100, 100, size=11.7), word("Some body text.", 140, 100, size=11.7, width=90)]
    result = parse_document(make_doc({1: words}, width=612.34))
    assert result["calibration"] == {"body_size": 11.7, "apparatus_ceiling": 10.76, "superscript_ceiling": 8.77}
    assert result["pages"][0]["width"] == 612.3


# Wiring: the stages are replaced by recorders so each one's inputs can be seen.

import pytest
from dataclasses import replace

from nzcaseparse import pipeline
from nzcaseparse.footnote_linking import LinkResult
from nzcaseparse.metadata.model import Field
from nzcaseparse.tag_inputs import TagInputs


def _record(monkeypatch, name, returns=None):
    calls = []
    real = getattr(pipeline, name)

    def wrapper(*args, **kwargs):
        calls.append(args)
        return real(*args, **kwargs) if returns is None else returns

    monkeypatch.setattr(pipeline, name, wrapper)
    return calls


def _doc():
    return make_doc({1: [word("[1]", 100, 100), word("Some body text here.", 140, 100, width=120)]})


def test_each_stage_reads_the_document_it_should(monkeypatch):
    doc = _doc()
    body = replace(doc, source="body.pdf")
    monkeypatch.setattr(pipeline, "split_appendices", lambda d, th: (body, []))
    seen = {name: _record(monkeypatch, name) for name in
            ("link_footnotes", "parse_metadata", "summary_of_reasons_spans", "tag_paragraphs", "split_judge_sign_off",
             "add_raw_text", "find_preamble")}
    pipeline.parse_document(doc)
    assert seen["link_footnotes"][0][0] is body and seen["parse_metadata"][0][0] is body
    assert seen["summary_of_reasons_spans"][0][0] is body and seen["tag_paragraphs"][0][0] is body
    assert seen["split_judge_sign_off"][0][2] is body and seen["find_preamble"][0][1] is body
    assert seen["add_raw_text"][0][1] is doc


def test_the_paragraph_stage_gets_the_metadata_stages_boxes(monkeypatch):
    inputs = TagInputs(toc_entries=[], toc_headings=["H"], order_banner=[(1, (1.0, 1.0, 2.0, 2.0))],
                       suppression_banners=[(1, (3.0, 3.0, 4.0, 4.0))], toc_boxes=[(1, (5.0, 5.0, 6.0, 6.0))],
                       reasons_header_boxes=[(1, (7.0, 7.0, 8.0, 8.0))])
    monkeypatch.setattr(pipeline, "read_tag_inputs", lambda md: inputs)
    calls = _record(monkeypatch, "tag_paragraphs")
    pipeline.parse_document(_doc())
    _, _, _, reclaimed, headings, order, spans, suppression, toc, reasons = calls[0]
    assert headings == ["H"] and order == inputs.order_banner and suppression == inputs.suppression_banners
    assert toc == inputs.toc_boxes and reasons == inputs.reasons_header_boxes
    assert reclaimed is not None and spans == []


def test_the_warnings_are_the_footnote_stages_then_contents_then_counsel(monkeypatch):
    real_link = pipeline.link_footnotes

    def link(doc, th):
        linked = real_link(doc, th)
        linked.warnings = ["footnote warning"]
        return linked

    monkeypatch.setattr(pipeline, "link_footnotes", link)
    toc = _record(monkeypatch, "toc_cross_check_warnings", returns=["toc warning"])
    counsel = _record(monkeypatch, "counsel_cross_check_warnings", returns=["counsel warning"])
    result = pipeline.parse_document(_doc())
    assert result["warnings"] == ["footnote warning", "toc warning", "counsel warning"]
    entries, headings, spans, reasons = toc[0]
    assert (entries, spans) == ([], []) and isinstance(headings, list) and reasons is not None
    assert counsel[0] == ([], [])


def test_the_counsel_check_reads_the_metadatas_counsel_and_parties(monkeypatch):
    real = pipeline.parse_metadata

    def parse(doc, th):
        md = real(doc, th)
        md.fields["counsel"] = Field(value=["A for X"])
        md.fields["parties"] = Field(value=[{"name": "X", "role": "Appellant"}])
        return md

    monkeypatch.setattr(pipeline, "parse_metadata", parse)
    calls = _record(monkeypatch, "counsel_cross_check_warnings")
    pipeline.parse_document(_doc())
    assert calls[0] == (["A for X"], [{"name": "X", "role": "Appellant"}])


def test_a_judge_sign_off_is_set_on_the_metadata(monkeypatch):
    monkeypatch.setattr(pipeline, "split_judge_sign_off", lambda *args: ("Hinton J", []))
    assert pipeline.parse_document(_doc())["metadata"]["judge_sign_off"] == "Hinton J"


def test_no_sign_off_sets_nothing(monkeypatch):
    monkeypatch.setattr(pipeline, "split_judge_sign_off", lambda *args: None)
    assert "judge_sign_off" not in pipeline.parse_document(_doc())["metadata"]


def test_the_preamble_is_what_the_preamble_stage_finds(monkeypatch):
    monkeypatch.setattr(pipeline, "find_preamble", lambda result, doc, th: [{"text": "mihi"}])
    assert pipeline.parse_document(_doc())["preamble"] == [{"text": "mihi"}]


def _record_solicitor(name, top):
    return {"firm or name": name, "for": "x", "_page": 1, "_boxes": [(0.0, top, 10.0, top + 5)]}


def test_solicitors_from_both_stages_are_merged_and_cut_above_the_first_appendix(monkeypatch):
    real_link, real_tag = pipeline.link_footnotes, pipeline.tag_paragraphs
    appendix = {"numbered": True, "boxes": [{"page": 1, "bbox": (0.0, 50.0, 10.0, 60.0)}]}
    monkeypatch.setattr(pipeline, "split_appendices", lambda d, th: (d, [appendix]))

    def link(doc, th):
        linked = real_link(doc, th)
        linked.solicitors = [_record_solicitor("Above", 10.0), _record_solicitor("Below", 100.0)]
        return linked

    def tag(*args):
        tagged = real_tag(*args)
        tagged.solicitors = [_record_solicitor("Also above", 20.0)]
        return tagged

    monkeypatch.setattr(pipeline, "link_footnotes", link)
    monkeypatch.setattr(pipeline, "tag_paragraphs", tag)
    firms = [s["firm or name"] for s in pipeline.parse_document(_doc())["metadata"]["solicitors"]]
    assert firms == ["Above", "Also above"]


def test_a_lower_case_high_court_line_still_gets_the_cover_page_firms(monkeypatch):
    doc = make_doc({1: [word("in the high court of new zealand", 100, 60, width=250), word("[1]", 100, 100),
                        word("Some body text here.", 140, 100, width=120)]})
    monkeypatch.setattr(pipeline, "cover_page_solicitors", lambda d: [_record_solicitor("Cover", 10.0)])
    assert [s["firm or name"] for s in pipeline.parse_document(doc)["metadata"]["solicitors"]] == ["Cover"]


def test_another_court_gets_no_cover_page_reading(monkeypatch):
    doc = make_doc({1: [word("IN THE SUPREME COURT OF NEW ZEALAND", 100, 60, width=250), word("[1]", 100, 100),
                        word("Some body text here.", 140, 100, width=120)]})
    monkeypatch.setattr(pipeline, "cover_page_solicitors", lambda d: [_record_solicitor("Cover", 10.0)])
    assert "solicitors" not in pipeline.parse_document(doc)["metadata"]


def test_found_solicitors_are_not_replaced_by_the_cover_page_reading(monkeypatch):
    doc = make_doc({1: [word("IN THE HIGH COURT OF NEW ZEALAND", 100, 60, width=250), word("[1]", 100, 100),
                        word("Some body text here.", 140, 100, width=120)]})
    real_link = pipeline.link_footnotes

    def link(d, th):
        linked = real_link(d, th)
        linked.solicitors = [_record_solicitor("Found", 10.0)]
        return linked

    monkeypatch.setattr(pipeline, "link_footnotes", link)
    monkeypatch.setattr(pipeline, "cover_page_solicitors", lambda d: [_record_solicitor("Cover", 10.0)])
    assert [s["firm or name"] for s in pipeline.parse_document(doc)["metadata"]["solicitors"]] == ["Found"]
