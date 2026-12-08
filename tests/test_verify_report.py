from __future__ import annotations

import pytest

from nzcaseparse._version import SCHEMA_VERSION, __version__
from nzcaseparse.verify.model import CheckResult, Reason
from nzcaseparse.verify.report import (
    UNSUPPORTED_MESSAGES, build_verification, unsupported_result, unsupported_verification)


def test_build_verification_names_each_reason_and_note_for_its_check():
    checks = [CheckResult("a", True, [], [Reason("n1", "note one")]),
              CheckResult("b", False, [Reason("r1", "reason one", 2, [1.234, 2, 3, 4.5678])])]
    v = build_verification("flagged", "experimental", checks, [{"check": "x", "code": "c", "message": "m"}])
    assert v["status"] == "flagged" and v["tier"] == "experimental"
    assert v["checks"] == [{"name": "a", "passed": True}, {"name": "b", "passed": False}]
    assert v["reasons"] == [{"check": "b", "code": "r1", "message": "reason one", "page": 2,
                             "bbox": [1.23, 2, 3, 4.57]}]
    assert v["notes"] == [{"check": "a", "code": "n1", "message": "note one"},
                          {"check": "x", "code": "c", "message": "m"}]
    assert v["nzcaseparse_version"] == __version__ and v["schema_version"] == SCHEMA_VERSION


def test_every_reason_of_a_check_is_listed_in_order():
    check = CheckResult("a", False, [Reason("r1", "one"), Reason("r2", "two")])
    assert [r["code"] for r in build_verification("flagged", "experimental", [check])["reasons"]] == ["r1", "r2"]


def test_build_verification_without_extra_notes_has_only_check_notes():
    v = build_verification("checks_passed", "experimental", [CheckResult("a", True)])
    assert v["notes"] == [] and v["reasons"] == []


def test_unsupported_verification_has_one_support_check_with_the_code():
    v = unsupported_verification("no_text_layer")
    assert v["status"] == "unsupported" and v["tier"] == "unsupported"
    assert v["checks"] == [{"name": "support", "passed": False}]
    assert v["reasons"] == [{"check": "support", "code": "no_text_layer",
                             "message": UNSUPPORTED_MESSAGES["no_text_layer"]}]


def test_unsupported_verification_appends_the_detail_in_brackets():
    message = unsupported_verification("unreadable_pdf", "bad xref")["reasons"][0]["message"]
    assert message == UNSUPPORTED_MESSAGES["unreadable_pdf"] + " (bad xref)"


def test_unsupported_result_is_only_the_source_and_the_verification():
    r = unsupported_result("a.pdf", "not_court_issued")
    assert set(r) == {"source", "source_site", "source_url", "verification"} and r["source"] == "a.pdf"
    assert r["verification"]["reasons"][0]["code"] == "not_court_issued"


@pytest.mark.parametrize("code", ["unreadable_pdf", "no_text_layer", "not_court_issued",
                                  "court_not_recognised", "date_out_of_range"])
def test_every_unsupported_code_has_a_message(code):
    assert UNSUPPORTED_MESSAGES[code]


def test_an_unknown_unsupported_code_raises():
    with pytest.raises(KeyError):
        unsupported_verification("nonsense")
