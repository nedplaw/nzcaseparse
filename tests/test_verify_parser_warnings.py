from __future__ import annotations

from nzcaseparse.verify.parser_warnings import check_parser_warnings


def test_no_warnings_passes_with_no_notes():
    c = check_parser_warnings([])
    assert c.name == "parser_warnings" and c.passed and c.reasons == [] and c.notes == []


def test_a_counsel_party_warning_is_a_note_not_a_failure():
    c = check_parser_warnings(["party ATTORNEY-GENERAL not found anywhere in counsel"])
    assert c.passed and [n.code for n in c.notes] == ["counsel_party_unmatched"]
    assert c.notes[0].message == "party ATTORNEY-GENERAL not found anywhere in counsel"


def test_any_other_warning_fails_with_its_text():
    c = check_parser_warnings(["table_of_contents heading not found in body headings: 'X'"])
    assert not c.passed and [r.code for r in c.reasons] == ["parser_warning"]
    assert c.reasons[0].message == "table_of_contents heading not found in body headings: 'X'"


def test_the_counsel_pattern_must_match_the_whole_warning():
    assert not check_parser_warnings(["a party Smith not found anywhere in counsel"]).passed
    assert not check_parser_warnings(["party  not found anywhere in counsel"]).passed
    assert not check_parser_warnings(["party X not found anywhere in counsel."]).passed


def test_mixed_warnings_split_into_failures_and_notes():
    c = check_parser_warnings(["party A not found anywhere in counsel", "marker 3 has no footnote"])
    assert not c.passed and len(c.reasons) == 1 and len(c.notes) == 1
