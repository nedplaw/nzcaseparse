from __future__ import annotations

from nzcaseparse.counsel_cross_check import counsel_cross_check_warnings


def _party(name, role):
    return {"name": name, "role": role}


def test_a_party_named_in_counsel_gives_no_warning():
    assert counsel_cross_check_warnings(["A Lawyer for Hapu Trust"], [_party("HAPU TRUST", "Applicant")]) == []


def test_a_party_whose_role_is_in_counsel_gives_no_warning():
    assert counsel_cross_check_warnings(["A Lawyer for the Applicant"], [_party("SOMEONE ELSE", "Applicant")]) == []


def test_a_party_absent_by_name_and_role_is_flagged():
    counsel = ["A Lawyer for the Applicant"]
    parties = [_party("HAPU TRUST", "Applicant"), _party("OTHER PARTY", "Respondent")]
    assert counsel_cross_check_warnings(counsel, parties) == [
        "party 'OTHER PARTY' (Respondent) not found anywhere in counsel"
    ]


def test_counsel_lines_wrapped_over_spaces_are_read_as_one_text():
    assert counsel_cross_check_warnings(["A Lawyer   for\nHapu", "Trust"], [_party("HAPU TRUST", "Applicant")]) == []


def test_limited_in_a_name_is_read_as_ltd_in_counsel():
    counsel = ["A Lawyer for Regional Holdings Ltd"]
    assert counsel_cross_check_warnings(counsel, [_party("REGIONAL HOLDINGS LIMITED", "Respondent")]) == []


def test_incorporated_in_a_name_is_read_as_inc_in_counsel():
    counsel = ["A Lawyer for Regional Society Inc"]
    assert counsel_cross_check_warnings(counsel, [_party("REGIONAL SOCIETY INCORPORATED", "Respondent")]) == []


def test_an_abbreviation_does_not_excuse_a_different_name():
    counsel = ["A Lawyer for Other Holdings Ltd"]
    assert len(counsel_cross_check_warnings(counsel, [_party("REGIONAL HOLDINGS LIMITED", "X")])) == 1


def test_a_collective_plural_covers_an_ordinal_role():
    counsel = ["A Lawyer for the Applicant", "B Lawyer for Respondents"]
    parties = [_party("ONE", "Applicant"), _party("TWO", "First Respondent"), _party("THREE", "Second Respondent")]
    assert counsel_cross_check_warnings(counsel, parties) == []


def test_an_ordinal_role_is_covered_by_its_singular_base_too():
    assert counsel_cross_check_warnings(["B Lawyer for Respondent"], [_party("TWO", "Third Respondent")]) == []


def test_an_ordinal_is_matched_in_any_case():
    assert counsel_cross_check_warnings(["B Lawyer for Respondents"], [_party("TWO", "FIRST Respondent")]) == []


def test_a_role_with_no_ordinal_gets_no_base_match():
    assert len(counsel_cross_check_warnings(["B Lawyer for Respondents"], [_party("TWO", "Intervener")])) == 1


def test_no_counsel_or_no_parties_gives_no_warnings():
    assert counsel_cross_check_warnings([], [_party("X", "Applicant")]) == []
    assert counsel_cross_check_warnings(["for the Applicant"], []) == []


def test_line_breaks_inside_a_counsel_entry_are_read_as_spaces():
    assert counsel_cross_check_warnings(["A Lawyer for Hapu\nTrust"], [_party("HAPU TRUST", "Applicant")]) == []


def test_an_ordinal_must_be_a_whole_word():
    assert len(counsel_cross_check_warnings(["for ary respondent"], [_party("X", "Secondary Respondent")])) == 1
