from __future__ import annotations

from nzcaseparse.verify.model import CheckResult, Reason


def test_reason_dict_names_the_check_and_leaves_out_missing_location():
    assert Reason("code_x", "something").to_dict("my_check") == {
        "check": "my_check", "code": "code_x", "message": "something"}


def test_reason_dict_carries_page_and_rounded_box():
    out = Reason("c", "m", 3, [1.234, 2.0, 3.456, 4.999]).to_dict("k")
    assert out["page"] == 3
    assert out["bbox"] == [1.23, 2.0, 3.46, 5.0]


def test_page_zero_is_a_page():
    assert Reason("c", "m", 0).to_dict("k")["page"] == 0


def test_reason_does_not_alter_its_own_box():
    reason = Reason("c", "m", 1, [1.234, 2, 3, 4])
    reason.to_dict("k")
    assert reason.bbox[0] == 1.234


def test_check_result_defaults_to_no_reasons_or_notes_and_not_shared():
    a, b = CheckResult("a", True), CheckResult("b", True)
    a.reasons.append(Reason("c", "m"))
    a.notes.append(Reason("c", "m"))
    assert b.reasons == [] and b.notes == []


def test_empty_box_is_still_carried():
    assert Reason("c", "m", None, []).to_dict("k")["bbox"] == []
