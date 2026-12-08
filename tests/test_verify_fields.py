from __future__ import annotations

from nzcaseparse.verify.fields import (check_internal_consistency, check_required_fields, judge_tokens,
                                   known_exceptions, writing_judge_in_panel)

FULL_SC = {"court": "IN THE SUPREME COURT", "file_number": ["SC 1/2024"], "neutral_citation": "[2024] NZSC 99",
           "parties": [{"name": "A"}], "coram": ["Glazebrook J"], "judgment_date": "1 May 2024", "unverified": []}
FULL_HC = {"court": "IN THE HIGH COURT OF NEW ZEALAND", "registry": "AUCKLAND REGISTRY",
           "file_number": ["CIV-2019-404-000906"], "neutral_citation": "[2019] NZHC 2585",
           "parties": [{"name": "A"}], "judgment_date": "14 October 2019", "given_by": "POWELL J",
           "counsel": ["L Kearns for the appellant"], "unverified": []}
FULL_CA = {"court": "IN THE COURT OF APPEAL", "file_number": ["CA1/04"], "parties": [{"name": "A"}],
           "coram": ["X J"], "counsel": ["Y"], "unverified": [], "neutral_citation": None}


def _r(**md):
    return {"metadata": {**FULL_SC, **md}}


def _hc(**md):
    return {"metadata": {**FULL_HC, **md}}


def _ca(**md):
    return {"metadata": {**FULL_CA, **md}}


def _codes(check):
    return [r.code for r in check.reasons]


# required fields

def test_all_required_present_passes():
    c = check_required_fields(_r(), "NZSC")
    assert c.name == "required_fields" and c.passed


def test_missing_field_fails_and_names_it():
    c = check_required_fields(_r(judgment_date=None), "NZSC")
    assert _codes(c) == ["missing_field"]
    assert c.reasons[0].message == "required field 'judgment_date' was not found"


def test_empty_value_counts_as_missing():
    assert not check_required_fields(_r(parties=[]), "NZSC").passed


def test_field_in_unverified_fails_even_with_a_value():
    assert not check_required_fields(_r(unverified=["parties"]), "NZSC").passed


def test_every_missing_field_gets_its_own_reason_in_list_order():
    c = check_required_fields({"metadata": {}}, "NZSC")
    assert [r.message.split("'")[1] for r in c.reasons] == [
        "court", "file_number", "neutral_citation", "parties", "coram", "judgment_date"]


def test_metadata_with_no_unverified_key_still_reads():
    assert check_required_fields({"metadata": {**FULL_SC, "unverified": None}}, "NZSC").passed
    assert check_required_fields({"metadata": {k: v for k, v in FULL_SC.items() if k != "unverified"}}, "NZSC").passed


def test_judge_alone_needs_no_coram():
    assert check_required_fields(_r(coram=None, judgment_type="individual"), "NZSC").passed


def test_a_court_judgment_still_needs_coram():
    assert not check_required_fields(_r(coram=None, judgment_type="court"), "NZSC").passed


def test_judge_alone_excuses_only_coram():
    assert not check_required_fields(_r(parties=None, judgment_type="individual"), "NZSC").passed


def test_known_exception_excuses_a_field_the_judgment_never_prints():
    assert check_required_fields(_r(neutral_citation="[2025] NZSC 58", coram=None), "NZSC").passed


def test_known_exception_excuses_only_its_own_field():
    assert not check_required_fields(_r(neutral_citation="[2025] NZSC 58", coram=None, parties=None), "NZSC").passed


def test_known_exception_is_found_by_citation_with_odd_spacing():
    assert check_required_fields(_r(neutral_citation="[2025]  NZSC  58 ", coram=None), "NZSC").passed


def test_application_naming_no_party_is_excused():
    c = check_required_fields(_hc(neutral_citation="[2023] NZHC 470", parties=None), "NZHC")
    assert c.passed


def test_known_exceptions_cover_only_the_fields_the_checks_require():
    fields = {f for entry in known_exceptions().values() for f in entry}
    assert fields <= {"coram", "file_number", "neutral_citation", "parties"}
    assert all(text for entry in known_exceptions().values() for text in entry.values())


def test_hc_list_differs():
    c = check_required_fields({"metadata": {**FULL_HC, "registry": None, "counsel": None, "given_by": None}}, "NZHC")
    assert [r.message.split("'")[1] for r in c.reasons] == ["registry", "counsel", "given_by"]


def test_hc_needs_no_coram():
    assert check_required_fields(_hc(), "NZHC").passed


def test_court_with_no_list_checks_nothing():
    assert check_required_fields({"metadata": {}}, None).passed
    assert check_required_fields({"metadata": {}}, "NZDC").passed


def test_citation_not_required_before_the_court_printed_them():
    assert check_required_fields(_r(neutral_citation=None, judgment_date="3 February 2005"), "NZSC").passed
    assert check_required_fields(_ca(judgment_date="5 May 2005"), "NZCA").passed
    assert not check_required_fields(_ca(judgment_date="19 September 2008"), "NZCA").passed


def test_first_citation_date_is_itself_required():
    assert not check_required_fields(_r(neutral_citation=None, judgment_date="17 February 2005"), "NZSC").passed
    assert check_required_fields(_r(neutral_citation=None, judgment_date="16 February 2005"), "NZSC").passed
    assert not check_required_fields(_ca(judgment_date="16 February 2007"), "NZCA").passed
    assert check_required_fields(_ca(judgment_date="15 February 2007"), "NZCA").passed


def test_no_date_means_the_citation_is_still_required():
    assert not check_required_fields(_r(neutral_citation=None, judgment_date=None), "NZSC").passed


def test_high_court_needs_its_citation_from_2012():
    assert not check_required_fields(_hc(neutral_citation=None, judgment_date="1 January 2012"), "NZHC").passed
    assert check_required_fields(_hc(neutral_citation=None, judgment_date="31 December 2011"), "NZHC").passed


def test_high_court_without_a_date_still_needs_its_citation():
    assert not check_required_fields(_hc(neutral_citation=None, judgment_date=None), "NZHC").passed


def test_only_the_citation_is_excused_before_citations_existed():
    assert not check_required_fields(_r(neutral_citation=None, judgment_date="3 February 2005", parties=None),
                                     "NZSC").passed


def test_hc_judgment_on_the_papers_needs_no_counsel():
    assert check_required_fields(_hc(counsel=None, unverified=["counsel"], on_the_papers=True), "NZHC").passed


def test_hc_judgment_with_a_hearing_still_needs_counsel():
    c = check_required_fields(_hc(counsel=None, unverified=["counsel"]), "NZHC")
    assert _codes(c) == ["missing_field"] and "counsel" in c.reasons[0].message


def test_on_the_papers_excuses_only_counsel():
    c = check_required_fields(_hc(parties=None, counsel=None, unverified=["counsel"], on_the_papers=True), "NZHC")
    assert [r.message for r in c.reasons] == ["required field 'parties' was not found"]


# judge matching

def test_judge_tokens_are_surnames_without_suffixes_or_and():
    assert judge_tokens(["Glazebrook", "Kós JJ"]) == {"glazebrook", "kós"}
    assert judge_tokens("Williams and Kós JJ") == {"williams", "kós"}
    assert judge_tokens("Ellen France J") == {"ellen", "france"}
    assert judge_tokens(None) == set()


def test_short_words_are_not_surnames():
    assert judge_tokens("Ng J") == set()
    assert judge_tokens("Lee J") == {"lee"}


def test_every_apostrophe_glyph_reads_the_same():
    for glyph in ("'", "‘", "’", "ʼ", "`"):
        assert judge_tokens(f"O{glyph}Regan J") == {"o'regan"}


def test_commas_separate_names():
    assert judge_tokens("Winkelmann CJ,Ellen France") == {"winkelmann", "ellen", "france"}


def test_suffix_is_cut_only_as_a_whole_word():
    assert judge_tokens("Jones") == {"jones"}
    assert judge_tokens("CJones") == {"cjones"}


def test_writer_in_panel():
    assert writing_judge_in_panel(["Glazebrook", "Kós JJ"], "Kós J") is True
    assert writing_judge_in_panel(["Glazebrook J", "Kós J"], "Ellen France J") is False
    assert writing_judge_in_panel(["Glazebrook J"], "Glazebrook and Kós JJ") is False


def test_the_court_is_the_whole_panel_in_any_case():
    assert writing_judge_in_panel(["Glazebrook J"], "The Court") is True
    assert writing_judge_in_panel(["Glazebrook J"], "the court") is True


def test_writer_not_checkable_without_coram_given_by_or_a_surname():
    assert writing_judge_in_panel(None, "Kós J") is None
    assert writing_judge_in_panel([], "Kós J") is None
    assert writing_judge_in_panel(["Kós J"], None) is None
    assert writing_judge_in_panel(["Kós J"], "") is None
    assert writing_judge_in_panel(["Kós J"], "J") is None


# internal consistency

def test_writer_outside_panel_fails():
    c = check_internal_consistency(_r(coram=["Glazebrook J", "Kós J"], given_by="Ellen France J"))
    assert _codes(c) == ["writer_not_in_panel"]
    assert c.reasons[0].message == "'Ellen France J' is not in the panel ['Glazebrook J', 'Kós J']"


def test_writer_in_panel_passes():
    assert check_internal_consistency(_r(coram=["Glazebrook J", "Kós J"], given_by="Kós J")).passed


def test_consistent_front_page_passes():
    c = check_internal_consistency(_r())
    assert c.name == "internal_consistency" and c.passed


def test_footer_citation_mismatch_fails():
    c = check_internal_consistency(_r(footer="A v B [2024] NZSC 98 [1 May 2024]"))
    assert _codes(c) == ["source_citation_conflict"]
    assert c.reasons[0].message == ("the judgment prints two different citations: '[2024] NZSC 99' on the front page, "
                                    "'[2024] NZSC 98' in the running footer")


def test_footer_with_the_same_citation_passes_whatever_the_spacing():
    assert check_internal_consistency(_r(footer="A v B [2024]  NZSC\n99 [1 May 2024]")).passed


def test_footer_with_file_number_only_is_not_compared():
    assert check_internal_consistency(_r(footer="JACK AND JACK V GUY SC SC 1/2005 [11 March 2005]")).passed


def test_blank_footer_or_no_citation_is_not_compared():
    assert check_internal_consistency(_r(footer="   ")).passed
    assert check_internal_consistency(_r(footer=None)).passed
    assert check_internal_consistency(_r(neutral_citation=None, footer="A v B [2024] NZSC 98 [1 May 2024]")).passed
    assert check_internal_consistency(_r(footer=["A v B [2024] NZSC 98 [1 May 2024]"])).passed


def test_file_name_that_agrees_with_the_front_page_blames_the_footer():
    r = {"source": "2024-NZSC-99.pdf", "metadata": {**FULL_SC, "footer": "A v B [2023] NZSC 99 [1 May 2024]"}}
    message = check_internal_consistency(r).reasons[0].message
    assert message.endswith("; the file name agrees with the front page, so the running footer is wrong "
                            "(it prints '[2023] NZSC 99')")


def test_file_name_that_agrees_with_the_footer_blames_the_front_page():
    r = {"source": "2024-NZSC-98.pdf", "metadata": {**FULL_SC, "footer": "A v B [2024] NZSC 98 [1 May 2024]"}}
    assert check_internal_consistency(r).reasons[0].message.endswith(
        "; the file name agrees with the footer, so the front page is wrong")


def test_file_name_that_agrees_with_neither_blames_nobody():
    r = {"source": "2024-NZSC-5.pdf", "metadata": {**FULL_SC, "footer": "A v B [2024] NZSC 98 [1 May 2024]"}}
    assert check_internal_consistency(r).reasons[0].message.endswith("in the running footer")
    r = {"source": "judgment.pdf", "metadata": {**FULL_SC, "footer": "A v B [2024] NZSC 98 [1 May 2024]"}}
    assert check_internal_consistency(r).reasons[0].message.endswith("in the running footer")


def test_two_different_printed_citations_get_their_own_code():
    c = check_internal_consistency(_r(neutral_citation="[2024] NZCA 243", footer="M v H [2023] NZCA 243 [19 June 2024]"))
    assert _codes(c) == ["source_citation_conflict"]


def test_footer_whose_citation_year_differs_from_its_own_date_is_flagged():
    r = {"source": "2015-NZSC-73.pdf",
         "metadata": {**FULL_SC, "neutral_citation": "[2014] NZSC 73", "footer": "X v R [2014] NZSC 73 [29 May 2015]"}}
    c = check_internal_consistency(r)
    assert _codes(c) == ["citation_year_conflict"]
    assert c.reasons[0].message == ("the footer cites [2014] but is dated 2015: "
                                    "'[2014] NZSC 73 [29 May 2015]'")


def test_citation_conflict_hides_the_year_conflict():
    r = _r(neutral_citation="[2014] NZSC 73", footer="X v R [2014] NZSC 74 [29 May 2015]")
    assert _codes(check_internal_consistency(r)) == ["source_citation_conflict"]


def test_footer_with_matching_citation_year_and_date_passes():
    assert check_internal_consistency(_r(neutral_citation="[2015] NZSC 74",
                                         footer="X v R [2015] NZSC 74 [29 May 2015]")).passed


def test_footer_dated_before_its_citation_year_is_not_flagged():
    assert check_internal_consistency(_r(neutral_citation="[2018] NZSC 3",
                                         footer="X v R [2018] NZSC 3 [21 December 2017]")).passed


def test_solicitor_record_with_no_comma_and_no_for_is_flagged():
    r = _r(solicitors=[{"firm or name": "Lee Salmon Long, Auckland", "for": "Greenpeace"},
                       {"firm or name": "Mining Inc", "for": None}])
    c = check_internal_consistency(r)
    assert _codes(c) == ["solicitor_record_suspect"]
    assert c.reasons[0].message == "solicitor entry 'Mining Inc' has neither a city nor a party"


def test_each_suspect_solicitor_record_is_flagged():
    r = _r(solicitors=[{"firm or name": "A, Auckland", "for": "X"}, {"firm or name": "B", "for": None},
                       {"firm or name": "C", "for": None}])
    assert _codes(check_internal_consistency(r)) == ["solicitor_record_suspect"] * 2


def test_solicitor_records_with_a_city_and_no_for_pass():
    r = _r(solicitors=[{"firm or name": "Bell Gully, Auckland", "for": None},
                       {"firm or name": "Chapman Tripp, Auckland", "for": None}])
    assert check_internal_consistency(r).passed


def test_firms_listed_without_any_party_are_not_suspect():
    r = _r(solicitors=[{"firm or name": "Bell Gully, Auckland", "for": None},
                       {"firm or name": "Heaney & Co Auckland", "for": None}])
    assert check_internal_consistency(r).passed


def test_solicitor_with_a_party_is_never_suspect():
    r = _r(solicitors=[{"firm or name": "Mining Inc", "for": "X"}])
    assert check_internal_consistency(r).passed


def test_solicitor_record_with_no_firm_is_read_as_empty():
    r = _r(solicitors=[{"for": "X"}, {"firm or name": None, "for": None}])
    assert _codes(check_internal_consistency(r)) == ["solicitor_record_suspect"]


def test_party_whose_name_is_a_role_word_is_flagged():
    r = _r(parties=[{"name": "S", "role": "First Applicant"}, {"name": "First Respondent", "role": "Second Respondent"}])
    c = check_internal_consistency(r)
    assert _codes(c) == ["party_name_is_a_role"]
    assert c.reasons[0].message == "a party is named 'First Respondent', which is a role, not a name"


def test_role_names_are_matched_whole_and_in_any_case():
    for name in ("appellant", "Respondents", "Third Plaintiff", "  Intervener  ", "TENTH DEFENDANT"):
        assert _codes(check_internal_consistency(_r(parties=[{"name": name}]))) == ["party_name_is_a_role"], name
    for name in ("Respondent Properties", "The Appellant Trust", "Eleventh Appellant", "Applicant X"):
        assert check_internal_consistency(_r(parties=[{"name": name}])).passed, name


def test_ordinary_party_names_are_not_flagged():
    r = _r(parties=[{"name": "RESPONDENT PROPERTIES LIMITED", "role": "Appellant"},
                    {"name": "THE QUEEN", "role": "Respondent"}])
    assert check_internal_consistency(r).passed


def test_party_with_no_name_is_not_a_role():
    assert check_internal_consistency(_r(parties=[{"name": None}, {}])).passed


def test_reasons_come_in_check_order():
    r = {"source": "x.pdf", "metadata": {
        **FULL_SC, "coram": ["Glazebrook J"], "given_by": "Kós J", "footer": "A [2024] NZSC 98 [1 May 2024]",
        "solicitors": [{"firm or name": "A, Akl", "for": "X"}, {"firm or name": "B", "for": None}],
        "parties": [{"name": "Appellant"}]}}
    assert _codes(check_internal_consistency(r)) == [
        "writer_not_in_panel", "source_citation_conflict", "solicitor_record_suspect", "party_name_is_a_role"]


def test_nzca_needs_counsel():
    c = check_required_fields(_ca(counsel=None, unverified=["counsel"], judgment_date="5 May 2005"), "NZCA")
    assert _codes(c) == ["missing_field"] and "counsel" in c.reasons[0].message


def test_conflict_message_quotes_the_footer_citation_with_single_spaces():
    c = check_internal_consistency(_r(footer="A v B [2024]\nNZSC 98 [1 May 2024]"))
    assert "'[2024] NZSC 98' in the running footer" in c.reasons[0].message


def test_high_court_footer_year_conflict_is_flagged():
    r = _hc(neutral_citation="[2018] NZHC 5", footer="A v B [2018] NZHC 5 [3 March 2019]")
    assert _codes(check_internal_consistency(r)) == ["citation_year_conflict"]


def test_solicitor_with_an_empty_for_is_not_suspect():
    r = _r(solicitors=[{"firm or name": "A, Auckland", "for": "X"}, {"firm or name": "B", "for": ""}])
    assert check_internal_consistency(r).passed


def test_solicitor_with_a_city_and_no_for_is_not_suspect_beside_others_with_one():
    r = _r(solicitors=[{"firm or name": "A, Auckland", "for": "X"}, {"firm or name": "B, Wellington", "for": None}])
    assert check_internal_consistency(r).passed


def test_solicitor_record_with_no_firm_is_named_as_empty():
    r = _r(solicitors=[{"firm or name": "A, Auckland", "for": "X"}, {"firm or name": None, "for": None}])
    assert check_internal_consistency(r).reasons[0].message == "solicitor entry '' has neither a city nor a party"


def test_plural_role_names_are_flagged():
    for name in ("Appellants", "Plaintiffs", "Defendants", "Applicants", "Interveners"):
        assert _codes(check_internal_consistency(_r(parties=[{"name": name}]))) == ["party_name_is_a_role"], name
