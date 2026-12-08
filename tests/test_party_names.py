import pytest

from nzcaseparse.layout import Line
from nzcaseparse.metadata.party_names import (
    applicant_name, application_by_name, leading_caps_name, party_key, singular_role_noun,
    split_fused_name_group)
from tests.factories import word


# -- leading_caps_name ---------------------------------------------------------

def test_the_name_is_cut_where_the_prose_starts():
    assert leading_caps_name("RAEWYN WELLS for an order that the will be proved") == "RAEWYN WELLS"


def test_a_lower_case_and_between_two_capitalised_words_stays():
    assert leading_caps_name("NOTTINGHAM and ROBERT EARLE") == "NOTTINGHAM and ROBERT EARLE"


def test_a_trailing_and_is_dropped():
    assert leading_caps_name("JANE SMITH and for the court") == "JANE SMITH"


def test_a_lower_case_and_that_ends_the_text_is_cut():
    assert leading_caps_name("JANE SMITH and") == "JANE SMITH"


def test_words_with_no_letters_pass():
    assert leading_caps_name("ACME & 65 LIMITED to vary") == "ACME & 65 LIMITED"


def test_a_name_whose_first_word_is_not_capitalised_is_returned_unchanged():
    assert leading_caps_name("the Estate of AARON DAVIES") == "the Estate of AARON DAVIES"


def test_trailing_punctuation_is_stripped_from_the_cut_name():
    assert leading_caps_name("JANE SMITH, for an order") == "JANE SMITH"


# -- applicant_name ------------------------------------------------------------

def test_the_applicant_is_cut_at_for_even_when_the_relief_is_in_capitals():
    assert applicant_name("VINCENT ROSS SIEMER FOR ACCESS TO COURT DOCUMENTS") == "VINCENT ROSS SIEMER"


def test_the_applicant_is_cut_at_a_lower_case_for():
    assert applicant_name("ROBERT ERWOOD for a review of the decision") == "ROBERT ERWOOD"


# -- application_by_name -------------------------------------------------------

def test_the_applicant_is_the_capitals_after_by():
    text = "an application for a declaration as to the validity of liquidators by LYNDA JANE SMART for relief"
    assert application_by_name(text) == "LYNDA JANE SMART"


def test_the_article_after_by_stays_as_printed():
    assert application_by_name("an application by the COMMISSIONER OF POLICE for an order") == "the COMMISSIONER OF POLICE"


def test_a_clause_that_names_nobody_has_no_applicant():
    assert application_by_name("an application for an order under s 52 for a vesting order") is None


def test_text_with_no_application_has_no_applicant():
    assert application_by_name("the estate of someone") is None


def test_an_application_by_a_lower_case_name_has_no_applicant():
    assert application_by_name("an application by someone else") is None


# -- singular_role_noun --------------------------------------------------------

@pytest.mark.parametrize("plural, singular", [
    ("Appellants", "Appellant"), ("Respondents", "Respondent"), ("Appellant", "Appellant"),
    ("Interested Parties", "Interested Party"), ("Interested Party", "Interested Party"),
    ("Third Parties", "Third Party"), ("Third Party", "Third Party"), ("  Applicants ", "Applicant")])
def test_a_role_noun_is_made_singular(plural, singular):
    assert singular_role_noun(plural) == singular


# -- split_fused_name_group ----------------------------------------------------

def _group(*texts):
    return [Line(page=1, elements=[word(text, 181.0, 100.0 + 15.0 * i, width=len(text) * 6)]) for i, text in enumerate(texts)]


def test_a_fused_group_is_split_at_and():
    assert split_fused_name_group(_group("ACME LIMITED AND BETA LIMITED"), 2) == ["ACME LIMITED", "BETA LIMITED"]


def test_a_fused_group_is_split_at_commas():
    assert split_fused_name_group(_group("A LTD, B LTD, C LTD"), 3) == ["A LTD", "B LTD", "C LTD"]


def test_a_group_wrapped_over_lines_is_joined_before_it_is_split():
    assert split_fused_name_group(_group("ACME LIMITED AND", "BETA LIMITED"), 2) == ["ACME LIMITED", "BETA LIMITED"]


def test_a_wrong_segment_count_is_never_a_partial_split():
    assert split_fused_name_group(_group("A LTD AND B LTD AND C LTD"), 2) is None


def test_and_inside_a_word_is_not_a_connector():
    assert split_fused_name_group(_group("NEW ZEALAND LIMITED"), 2) is None


# -- party_key -----------------------------------------------------------------

def test_a_party_is_compared_without_case_punctuation_or_spacing():
    assert party_key({"name": "A. B., Ltd", "role": "First Appellant"}) == party_key({"name": "a b ltd", "role": "first-appellant"})


def test_parties_with_different_names_have_different_keys():
    assert party_key({"name": "A", "role": "Appellant"}) != party_key({"name": "B", "role": "Appellant"})
