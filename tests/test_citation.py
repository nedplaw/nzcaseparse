import pytest

from nzcaseparse.layout import Line
from nzcaseparse.metadata.citation import (
    citation_court_token, court_token_from_name, find_neutral_citation, neutral_citation_region)
from tests.factories import word

COURT = "IN THE SUPREME COURT OF NEW ZEALAND"


def _lines(*texts):
    return [Line(page=1, elements=[word(text, 113.0, 80.0 + 15.0 * i, width=len(text) * 6)]) for i, text in enumerate(texts)]


def _find(texts, court=COURT):
    lines = _lines(*texts)
    found = find_neutral_citation(lines, court)
    return (found[0], lines.index(found[1])) if found else None


# -- court_token_from_name --------------------------------------------------

@pytest.mark.parametrize("text, token", [
    ("IN THE SUPREME COURT OF NEW ZEALAND", "NZSC"), ("IN THE COURT OF APPEAL OF NEW ZEALAND", "NZCA"),
    ("IN THE HIGH COURT OF NEW ZEALAND", "NZHC"), ("IN THE DISTRICT COURT", "NZDC"),
    ("IN THE FAMILY COURT", "NZFC"), ("IN THE YOUTH COURT", "NZYC"),
    ("IN THE EMPLOYMENT COURT OF NEW ZEALAND", "NZEMPC"), ("IN THE ENVIRONMENT COURT OF NEW ZEALAND", "NZENVC"),
    ("in the supreme court of new zealand", "NZSC")])
def test_the_court_name_gives_the_token_a_citation_carries(text, token):
    assert court_token_from_name(text) == token


@pytest.mark.parametrize("text", [None, "", "IN THE TRIBUNAL OF NEW ZEALAND", "SOME BANNER"])
def test_an_unknown_court_has_no_token(text):
    assert court_token_from_name(text) is None


# -- citation_court_token ---------------------------------------------------

@pytest.mark.parametrize("text, token", [
    ("[2013] NZSC 48", "NZSC"), ("[2023] NZCA 325", "NZCA"), ("[2024] NZHC 1365", "NZHC"),
    ("[2022] NZEmpC 9", "NZEMPC"), ("[2026] NZEnvC 102", "NZENVC"), ("[2019] NZDC 5", "NZDC"),
    ("[2019] NZFC 5", "NZFC"), ("[2019] NZYC 5", "NZYC")])
def test_a_citation_carries_a_court_token(text, token):
    assert citation_court_token(text) == token


def test_the_court_token_is_read_whatever_the_case():
    assert citation_court_token("[2013] nzsc 48") == "NZSC"


@pytest.mark.parametrize("text", ["[2019] UKPC 5", "no citation", "[2013] NZSC", ""])
def test_text_with_no_token(text):
    assert citation_court_token(text) is None


# -- neutral_citation_region ------------------------------------------------

def test_the_region_leaves_out_the_suppression_banner():
    lines = _lines("NOTE: see [2012] NZHC 5", COURT, "[2013] NZSC 48")
    assert neutral_citation_region(lines, 1) == lines[1:]


def test_the_region_stops_at_the_first_label_of_any_kind():
    for label in ("Hearing: 12 March 2020", "Counsel: A Smith", "Judgment: 5 May 2020", "Solicitors: Crown Law"):
        lines = _lines(COURT, "[2013] NZSC 48", label, "See [2007] NZCA 171")
        assert neutral_citation_region(lines, 0) == lines[:2], label


def test_the_label_cut_applies_with_no_court_line_too():
    lines = _lines("[2013] NZSC 48", "Hearing: 12 March 2020", "x")
    assert neutral_citation_region(lines, None) == lines[:1]


def test_with_no_banner_and_no_label_the_region_is_every_line():
    lines = _lines(COURT, "[2013] NZSC 48")
    assert neutral_citation_region(lines, 0) == lines


# -- find_neutral_citation --------------------------------------------------

def test_the_citation_is_the_text_matched_with_its_line():
    assert _find([COURT, "[2013] NZSC 48"]) == ("[2013] NZSC 48", 1)


def test_the_citation_can_sit_inside_a_longer_line():
    assert _find([COURT, "Decision [2024] NZEnvC 223"], "IN THE ENVIRONMENT COURT") == ("[2024] NZEnvC 223", 1)


def test_the_first_of_two_citations_on_one_line_is_taken():
    assert _find(["[2013] NZSC 48 and [2013] NZSC 49"]) == ("[2013] NZSC 48", 0)


def test_the_citation_whose_court_matches_the_court_line_wins_over_an_earlier_one():
    assert _find(["Quoted [2012] NZCA 5", "[2013] NZSC 48"]) == ("[2013] NZSC 48", 1)


def test_the_first_citation_is_taken_when_none_matches_the_court():
    assert _find(["Quoted [2012] NZCA 5", "[2013] NZHC 48"]) == ("[2012] NZCA 5", 0)


def test_the_first_citation_is_taken_when_the_court_is_unknown():
    assert _find(["Quoted [2012] NZCA 5", "[2013] NZSC 48"], None) == ("[2012] NZCA 5", 0)
    assert _find(["Quoted [2012] NZCA 5", "[2013] NZSC 48"], "IN THE TRIBUNAL") == ("[2012] NZCA 5", 0)


def test_with_an_unknown_court_a_citation_with_no_token_is_not_taken_over_the_first():
    assert _find(["[2013] NZSC 48", "[2019] UKPC 5"], None) == ("[2013] NZSC 48", 0)


def test_a_court_match_is_not_case_sensitive():
    assert _find(["Quoted [2012] NZCA 5", "[2022] NZEmpC 9"], "IN THE EMPLOYMENT COURT") == ("[2022] NZEmpC 9", 1)


def test_a_privy_council_citation_is_a_candidate_but_never_matches_the_court():
    assert _find(["[2019] UKPC 5", "[2013] NZSC 48"]) == ("[2013] NZSC 48", 1)
    assert _find(["[2019] UKPC 5"]) == ("[2019] UKPC 5", 0)


def test_no_citation_gives_none():
    assert _find([COURT, "BETWEEN A SMITH"]) is None
    assert find_neutral_citation([], COURT) is None


# -- a citation printed with a typo -----------------------------------------

@pytest.mark.parametrize("text, citation", [
    ("2005 NZSC 63", "[2005] NZSC 63"), ("[2005[ NZSC 76", "[2005] NZSC 76"), ("[2012[ NZSC 57", "[2012] NZSC 57"),
    ("(2005) NZSC 63", "[2005] NZSC 63"), ("[2005 NZSC 63", "[2005] NZSC 63"), ("2005] NZSC 63", "[2005] NZSC 63")])
def test_a_typo_in_the_brackets_is_normalised(text, citation):
    assert _find([COURT, text]) == (citation, 1)


def test_a_typo_line_is_read_for_the_high_court_too():
    assert _find(["IN THE HIGH COURT", "2005 NZHC 63"], "IN THE HIGH COURT OF NEW ZEALAND") == ("[2005] NZHC 63", 1)


def test_a_typo_line_with_no_year_is_not_a_citation():
    assert _find([COURT, "[NZSC] NZSC 83"]) is None


def test_a_typo_line_must_be_the_whole_line():
    assert _find([COURT, "see 2005 NZSC 63 here"]) is None
    assert _find([COURT, "2005 NZSC 63 here"]) is None


def test_a_typo_line_for_another_court_is_not_taken():
    assert _find([COURT, "2005 NZCA 63"]) is None


def test_a_typo_line_is_taken_when_the_court_is_unknown():
    assert _find([COURT, "2005 NZCA 63"], None) == ("[2005] NZCA 63", 1)


def test_the_typo_fallback_covers_only_the_senior_courts():
    assert _find(["IN THE DISTRICT COURT", "2005 NZDC 63"], "IN THE DISTRICT COURT") is None


def test_a_well_formed_citation_beats_a_typo_line_above_it():
    assert _find([COURT, "2005 NZSC 63", "[2005] NZSC 64"]) == ("[2005] NZSC 64", 2)


def test_the_first_usable_typo_line_is_taken():
    assert _find([COURT, "[NZSC] NZSC 83", "2005 NZSC 63", "2005 NZSC 64"]) == ("[2005] NZSC 63", 2)
