from __future__ import annotations

import pytest

import nzcaseparse.verify as verify
from nzcaseparse.markdown import render_markdown
from nzcaseparse.verify import attach_verification
from nzcaseparse.verify.model import CheckResult, Reason

from .factories import make_doc, word

CHECKS = ["text_ledger", "paragraph_sequence", "footnote_pairing",
          "required_fields", "internal_consistency", "calibration_drift", "parser_warnings"]


def _result(**metadata):
    md = {"court": "IN THE SUPREME COURT OF NEW ZEALAND", "neutral_citation": "[2024] NZSC 26",
          "judgment_date": "5 March 2024", "unverified": [], "provenance": {}}
    md.update(metadata)
    return {"source": "2024-NZSC-26.pdf", "metadata": md,
            "calibration": {"body_size": 12.0, "apparatus_ceiling": 11.04, "superscript_ceiling": 8.28},
            "paragraphs": [], "headings": [], "footnote_markers": [], "footnotes": [], "appendices": []}


def _doc(text="Word"):
    return make_doc({1: [word(text, 100, 100)]})


@pytest.fixture
def passing(monkeypatch):
    """Every check passes, so a test sees only what attach_verification adds."""
    monkeypatch.setattr(verify, "check_text_ledger", lambda r, d: (CheckResult("text_ledger", True), []))
    monkeypatch.setattr(verify, "add_unshown_text", lambda r, d, ledger, removed: (ledger, removed))
    for name, check in (("check_paragraph_sequence", "paragraph_sequence"),
                        ("check_footnote_pairing", "footnote_pairing"),
                        ("check_internal_consistency", "internal_consistency")):
        monkeypatch.setattr(verify, name, lambda r, c=check: CheckResult(c, True))
    monkeypatch.setattr(verify, "check_required_fields", lambda r, court: CheckResult("required_fields", True))


def test_a_clean_in_scope_result_runs_every_check_in_order(passing):
    r = attach_verification(_result(), _doc())
    v = r["verification"]
    assert [c["name"] for c in v["checks"]] == CHECKS
    assert v["status"] == "checks_passed" and v["tier"] == "supported" and v["notes"] == []
    assert r["removed"] == []


def test_the_pipeline_warnings_are_taken_off_the_result_and_checked(passing):
    result = _result()
    result["warnings"] = ["table_of_contents heading not found in body headings: 'X'"]
    r = attach_verification(result, _doc())
    v = r["verification"]
    assert "warnings" not in r and v["status"] == "checks_passed" and v["reasons"] == []
    assert [(n["check"], n["code"]) for n in v["notes"]] == [("parser_warnings", "parser_warning")]
    assert {c["name"]: c["passed"] for c in v["checks"]}["parser_warnings"] is True


def test_a_missing_required_field_is_a_note_not_a_flag(monkeypatch, passing):
    monkeypatch.setattr(verify, "check_required_fields", lambda r, court: CheckResult(
        "required_fields", False, [Reason("missing_field", "required field 'counsel' was not found")]))
    v = attach_verification(_result(), _doc())["verification"]
    assert v["status"] == "checks_passed" and v["reasons"] == []
    assert [(n["check"], n["code"]) for n in v["notes"]] == [("required_fields", "missing_field")]


def test_an_inconsistency_is_a_note_not_a_flag(monkeypatch, passing):
    monkeypatch.setattr(verify, "check_internal_consistency", lambda r: CheckResult(
        "internal_consistency", False, [Reason("solicitor_record_suspect", "solicitor entry X has neither a city nor a party")]))
    v = attach_verification(_result(), _doc())["verification"]
    assert v["status"] == "checks_passed" and v["reasons"] == []
    assert [n["code"] for n in v["notes"]] == ["solicitor_record_suspect"]


def test_an_advisory_check_that_raises_still_flags(monkeypatch, passing):
    def boom(r, court):
        raise ValueError("bad")
    monkeypatch.setattr(verify, "check_required_fields", boom)
    v = attach_verification(_result(), _doc())["verification"]
    assert v["status"] == "flagged" and [x["code"] for x in v["reasons"]] == ["check_exception"]


def test_a_failed_hard_check_still_flags_beside_a_warning(monkeypatch, passing):
    monkeypatch.setattr(verify, "check_paragraph_sequence", lambda r: CheckResult(
        "paragraph_sequence", False, [Reason("paragraph_out_of_sequence", "expected [2], found [3]")]))
    result = _result()
    result["warnings"] = ["table_of_contents heading not found in body headings: 'X'"]
    v = attach_verification(result, _doc())["verification"]
    assert v["status"] == "flagged"
    assert [x["code"] for x in v["reasons"]] == ["paragraph_out_of_sequence"]
    assert [n["code"] for n in v["notes"]] == ["parser_warning"]


def test_a_result_with_no_warnings_key_has_none(passing):
    assert attach_verification(_result(), _doc())["verification"]["status"] == "checks_passed"


def test_a_scan_is_unsupported_and_returns_only_the_stub(passing):
    r = attach_verification(_result(), _doc(text="   "))
    assert set(r) == {"source", "source_site", "source_url", "verification"}
    assert [x["code"] for x in r["verification"]["reasons"]] == ["no_text_layer"]


def test_a_scan_keeps_the_full_output_when_asked(passing):
    r = attach_verification(_result(), _doc(text="   "), include_unsupported_output=True)
    assert "paragraphs" in r and r["removed"] == []
    assert r["verification"]["status"] == "unsupported"


def test_another_court_is_checked_and_unmeasured(passing):
    r = attach_verification(_result(court="IN THE DISTRICT COURT", neutral_citation="[2024] NZDC 5"), _doc())
    v = r["verification"]
    assert v["tier"] == "unmeasured" and v["status"] == "checks_passed"
    assert [n["code"] for n in v["notes"]] == ["required_fields_skipped"]


def test_a_date_before_the_supported_range_is_checked_and_unmeasured(passing):
    r = attach_verification(_result(judgment_date="1 February 2004"), _doc())
    assert r["verification"]["tier"] == "unmeasured" and "paragraphs" in r


def test_a_court_with_a_required_field_list_has_no_skip_note(passing):
    assert "required_fields_skipped" not in [n["code"] for n in attach_verification(_result(), _doc())["verification"]["notes"]]


def test_the_required_fields_check_is_given_the_court_code(passing, monkeypatch):
    seen = []
    monkeypatch.setattr(verify, "check_required_fields", lambda r, court: seen.append(court) or CheckResult("required_fields", True))
    attach_verification(_result(), _doc())
    assert seen == ["NZSC"]


def test_a_check_that_raises_flags_the_file_and_keeps_the_parse(passing, monkeypatch):
    def boom(_result):
        raise ValueError("synthetic")

    monkeypatch.setattr(verify, "check_footnote_pairing", boom)
    r = attach_verification(_result(), _doc())
    v = r["verification"]
    assert v["status"] == "flagged" and "paragraphs" in r
    reason = next(x for x in v["reasons"] if x["code"] == "check_exception")
    assert reason["check"] == "footnote_pairing" and reason["message"] == "footnote_pairing raised ValueError: synthetic"
    assert [c["name"] for c in v["checks"]] == CHECKS


def test_a_ledger_that_raises_flags_the_file_with_no_removals(passing, monkeypatch):
    def boom(_result, _doc):
        raise RuntimeError("bad ledger")

    monkeypatch.setattr(verify, "check_text_ledger", boom)
    r = attach_verification(_result(), _doc())
    assert r["removed"] == [] and r["verification"]["checks"][0] == {"name": "text_ledger", "passed": False}
    assert r["verification"]["reasons"][0]["code"] == "check_exception"


def test_the_ledger_removals_are_kept_on_the_result(passing, monkeypatch):
    removal = {"page": 1, "bbox": [0, 0, 1, 1], "text": "7", "reason": "page_number"}
    monkeypatch.setattr(verify, "check_text_ledger", lambda r, d: (CheckResult("text_ledger", True), [removal]))
    assert attach_verification(_result(), _doc())["removed"] == [removal]


def test_a_repeated_paragraph_block_is_noted_and_the_key_is_removed(passing):
    result = _result()
    result["_renumbered"] = [{"printed": [9, 10], "renumbered": [11, 12], "after": 12}]
    r = attach_verification(result, _doc())
    assert "_renumbered" not in r
    assert r["verification"]["notes"] == [{
        "check": "source_pdf", "code": "paragraph_numbers_misprinted",
        "message": "the PDF prints paragraph numbers [9, 10] a second time; renumbered [11, 12] (12 paragraphs in all); "
                   "each keeps the printed number in `printed_number`"}]


def test_numbers_drawn_as_pictures_are_noted_and_each_paragraph_says_so(passing):
    doc = _doc()
    doc.numbers_from_images = True
    result = _result()
    result["paragraphs"] = [{"number": "1"}, {"number": "2"}]
    r = attach_verification(result, doc)
    assert [p["number_source"] for p in r["paragraphs"]] == ["image", "image"]
    assert r["verification"]["notes"] == [{
        "check": "source_pdf", "code": "paragraph_numbers_are_images",
        "message": "paragraph numbers are pictures in this PDF; numbered 1 to N by position"}]


def test_no_picture_numbers_leaves_the_paragraphs_alone(passing):
    result = _result()
    result["paragraphs"] = [{"number": "1"}]
    assert "number_source" not in attach_verification(result, _doc())["paragraphs"][0]


def test_a_judgment_on_the_manual_review_list_carries_the_reason(passing):
    result = _result()
    result["source"] = "2015-NZSC-42.pdf"
    assert "by hand" in attach_verification(result, _doc())["verification"]["manual_review"]


def test_an_unlisted_judgment_has_no_manual_review_key(passing):
    assert "manual_review" not in attach_verification(_result(), _doc())["verification"]


def test_a_failed_check_flags_the_status(passing, monkeypatch):
    monkeypatch.setattr(verify, "check_footnote_pairing",
                        lambda r: CheckResult("footnote_pairing", False, [Reason("x", "y")]))
    assert attach_verification(_result(), _doc())["verification"]["status"] == "flagged"


def test_a_calibration_outside_the_baseline_flags_the_status(passing):
    result = _result()
    result["calibration"]["body_size"] = 30.0
    v = attach_verification(result, _doc())["verification"]
    assert v["status"] == "flagged" and v["reasons"][0]["check"] == "calibration_drift"


def _with_party_box(*spans):
    """A result whose one party field claims the whole page but holds only the name "Alpha"."""
    result = _result(parties=[{"name": "Alpha", "role": "Applicant"}],
                     provenance={"parties": {"page": 1, "bbox": [0, 0, 600, 700]}})
    return attach_verification(result, make_doc({1: list(spans)}))


def test_text_a_field_claims_but_the_markdown_does_not_hold_is_lost_and_printed():
    r = _with_party_box(word("Alpha", 100, 100), word("Carrington\xa0Home’s lease", 100, 140))
    assert r["verification"]["status"] == "flagged"
    assert "text_lost" in [x["code"] for x in r["verification"]["reasons"]]
    assert "- Page 1: Carrington\xa0Home’s lease" in render_markdown(r)


def test_an_apostrophe_does_not_spoil_the_printed_lost_text():
    r = _with_party_box(word("Alpha", 100, 100), word("the lessee's rent", 100, 140))
    assert "- Page 1: the lessee's rent\n" in render_markdown(r)


def test_a_label_a_field_claims_is_listed_as_removed_not_lost():
    r = _with_party_box(word("Alpha", 100, 100), word("Copy to:", 100, 140))
    assert [(x["text"], x["reason"]) for x in r["removed"] if x["text"] == "Copy to:"] == [("Copy to:", "label")]
    assert not [x for x in r["verification"]["reasons"] if "Copy to" in x["message"]]


def test_a_copy_to_label_in_front_of_a_name_the_markdown_holds_is_removed_not_lost():
    r = attach_verification(_result(parties=[{"name": "Alpha", "role": "Applicant"}, {"name": "Alpha"}],
                                    provenance={"parties": {"page": 1, "bbox": [0, 0, 600, 700]}}),
                            make_doc({1: [word("Alpha", 100, 100), word("Copy to: Alpha", 100, 140)]}))
    assert [(x["text"], x["reason"]) for x in r["removed"]] == [("Copy to:", "label")]
    assert not [x for x in r["verification"]["reasons"] if x["code"] == "text_lost"]
