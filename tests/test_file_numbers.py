import pytest

from nzcaseparse.layout import Line
from nzcaseparse.metadata.file_numbers import (
    file_number_region, find_file_numbers, is_name_plus_file_number, own_file_numbers, strip_reference_numbers)
from tests.factories import word

COURT = "IN THE SUPREME COURT OF NEW ZEALAND"


def _line(text, top=100.0, page=1):
    return Line(page=page, elements=[word(text, 113.0, top, width=len(text) * 6, page=page)])


def _lines(*texts):
    return [_line(text, 80.0 + 15.0 * i) for i, text in enumerate(texts)]


def _numbers(*texts):
    return [number for number, _ in find_file_numbers(_lines(*texts))]


# -- own_file_numbers -------------------------------------------------------

@pytest.mark.parametrize("text, expected", [
    ("SC 38/2013", ["SC 38/2013"]),
    ("CA441/2023", ["CA441/2023"]),
    ("SC MA 6/2021", ["SC MA 6/2021"]),
    ("SC UR 4/2016", ["SC UR 4/2016"]),
    ("SC CRI 17/2004", ["SC CRI 17/2004"]),
    ("SC CIV 25/2004", ["SC CIV 25/2004"]),
    ("SC-12/2013", ["SC-12/2013"]),           # hyphen between prefix and number, kept as printed
    ("SC  46/2013", ["SC 46/2013"]),          # two spaces
    ("SC 12/ 2013", ["SC 12/2013"]),          # space after the slash
    ("SC 30 /2013", ["SC 30/2013"]),          # space before the slash
    ("SC 142//2013", ["SC 142/2013"]),        # doubled slash
    ("CIV-2018-404-2883", ["CIV-2018-404-2883"]),
    ("D/No 5210", ["D/No 5210"]),
    ("D / No  5210", ["D/No 5210"]),
    ("CIV 2018-404-2883", ["CIV 2018-404-2883"]),
    ("CRI-2015-485-52", ["CRI-2015-485-52"]),
    ("CIV-2011-92-1234", ["CIV-2011-92-1234"]),   # two-digit registry code
    ("SF 2017-463-2", ["SF 2017-463-2"]),
    ("SC 30 & 32/2005", ["SC 30/2005", "SC 32/2005"]),
    ("SC 112-113/2025", ["SC 112-113/2025"]),
    ("SC 117–150/2025", ["SC 117-150/2025"]),   # en dash, as the corpus prints it
    ("SC 117—150/2025", ["SC 117-150/2025"]),   # em dash
    ("SC 12/2013 and CA 5/2012", ["SC 12/2013", "CA 5/2012"]),
])
def test_own_file_numbers_are_captured_in_one_form(text, expected):
    assert list(own_file_numbers(text)) == expected


@pytest.mark.parametrize("text", ["[2013] NZSC 48", "12 March 2013", "para 12/2013", "SCOTT 12/2013", "Appeal 12/2013", ""])
def test_text_with_no_file_number(text):
    assert list(own_file_numbers(text)) == []


@pytest.mark.parametrize("text", [
    "(NO 1 OF 2024) FROM CA441/2023", "FROM SC 58/2019", "from  CA441/2023", "FROM CIV-2018-404-2883",
    "FROM SC 30 & 32/2005", "FROM SC 112-113/2025"])
def test_a_number_after_from_refers_to_another_case(text):
    assert list(own_file_numbers(text)) == []


def test_from_inside_a_longer_word_is_not_a_reference_lead():
    assert list(own_file_numbers("SCHFROM CA 6/2020")) == ["CA 6/2020"]


def test_only_the_number_after_from_is_dropped():
    assert list(own_file_numbers("SC 110/2024 (NO 1 OF 2024) FROM CA441/2023")) == ["SC 110/2024"]


# -- strip_reference_numbers --------------------------------------------------

@pytest.mark.parametrize("text, kept", [
    ("K (CA 644/2008)", "K"),
    ("M(SC34/2011)", "M"),
    ("SMITH (SC 34/2011)", "SMITH"),
    ("SC 12/2013 (Application)", "SC 12/2013 (Application)"),
    ("(SC 12/2013)", "(SC 12/2013)"),
    ("SC 12/2013", "SC 12/2013"),
])
def test_a_number_directly_after_a_name_is_dropped(text, kept):
    assert strip_reference_numbers(text, False) == (kept, False)


def test_a_bracketed_group_of_lower_court_numbers_is_dropped():
    text, in_group = strip_reference_numbers("A v B (CA431/2022 AND CA452/2022) SC 5/2023", False)
    assert in_group is False
    assert "CA" not in text and "SC 5/2023" in text


def test_a_bracketed_group_without_a_lower_court_number_is_kept():
    assert strip_reference_numbers("(SC 5/2023 and SC 6/2023)", False) == ("(SC 5/2023 and SC 6/2023)", False)


def test_a_bracket_left_open_with_no_lower_court_number_is_not_a_group():
    assert strip_reference_numbers("A v B (SC 5/2023 and", False) == ("A v B (SC 5/2023 and", False)


def test_a_number_after_a_number_in_brackets_is_not_a_name_suffix():
    assert strip_reference_numbers("SC 12/2013 (SC 5/2013)", False) == ("SC 12/2013 (SC 5/2013)", False)


def test_a_dropped_group_leaves_a_space_so_the_words_around_it_stay_apart():
    assert strip_reference_numbers("SC 5/2023(CA 4/2020)SC 6/2023", False) == ("SC 5/2023 SC 6/2023", False)


def test_an_open_group_carries_over_printed_lines():
    text, in_group = strip_reference_numbers("A v B (CA431/2022 AND", False)
    assert (text, in_group) == ("A v B ", True)
    assert strip_reference_numbers("CA452/2022 AND", True) == ("", True)
    assert strip_reference_numbers("CA460/2022) SC 5/2023", True) == (" SC 5/2023", False)


# -- find_file_numbers ------------------------------------------------------

def test_a_file_number_is_returned_with_its_line():
    lines = _lines("IN THE SUPREME COURT", "SC 38/2013")
    assert find_file_numbers(lines) == [("SC 38/2013", lines[1])]


def test_a_consolidated_appeal_lists_each_number_once_with_its_first_line():
    lines = _lines("SC 1/2020", "SC 2/2020", "SC 1/2020")
    assert find_file_numbers(lines) == [("SC 1/2020", lines[0]), ("SC 2/2020", lines[1])]


def test_two_numbers_on_one_line_share_the_line():
    lines = _lines("SC 30 & 32/2005")
    assert find_file_numbers(lines) == [("SC 30/2005", lines[0]), ("SC 32/2005", lines[0])]


def test_a_reference_number_that_wraps_after_from_is_not_the_documents_own():
    assert _numbers("(NO 1 OF 2016) FROM", "CRI-2015-485-52, HIGH COURT", "SC 168/2016") == ["SC 168/2016"]


def test_a_number_on_the_line_after_from_but_not_at_its_start_is_kept():
    assert _numbers("(NO 1 OF 2016) FROM", "HIGH COURT CRI-2015-485-52") == ["CRI-2015-485-52"]


def test_a_number_two_lines_after_from_is_kept():
    assert _numbers("FROM", "HIGH COURT", "CRI-2015-485-52") == ["CRI-2015-485-52"]


def test_numbers_inside_a_bracketed_group_across_lines_are_not_the_documents_own():
    assert _numbers("A v B (CA431/2022 AND", "CA452/2022 AND", "CA460/2022)", "SC 5/2023") == ["SC 5/2023"]


def test_a_bracket_that_never_closes_stops_hiding_numbers_after_eight_lines():
    texts = ["A v B (CA431/2022 and"] + ["Respondent"] * 9 + ["SC 5/2023"]
    assert _numbers(*texts) == ["SC 5/2023"]


def test_the_line_that_trips_the_bracket_limit_is_still_hidden():
    texts = ["A v B (CA431/2022 and"] + ["Respondent"] * 8 + ["SC 5/2023"]
    assert _numbers(*texts) == []


def test_a_bare_number_beside_the_neutral_citation_is_a_file_number_as_printed():
    assert _numbers("90/2008", "[2009] NZSC 33") == ["90/2008"]
    assert _numbers("[2009] NZSC 33", "90//2008") == ["90/2008"]
    assert _numbers("25 / 2023", "[2023] NZSC 72") == ["25/2023"]
    assert _numbers("90/1998", "[2009] NZSC 33") == ["90/1998"]
    assert _numbers("1234/2008", "[2009] NZSC 33") == ["1234/2008"]


def test_a_bare_number_elsewhere_is_not_a_file_number():
    assert _numbers("90/2008", "Respondent", "[2009] NZSC 33") == []
    assert _numbers("90/2008") == []
    assert _numbers("12/1850", "[2009] NZSC 33") == []
    assert _numbers("at 90/2008", "[2009] NZSC 33") == []


def test_a_bare_number_on_the_first_line_is_not_matched_to_a_citation_on_the_last():
    assert _numbers("90/2008", "Respondent", "[2009] NZSC 33") == []
    assert _numbers("90/2008", "[2009] NZSC 33") == ["90/2008"]


def test_a_bare_number_on_the_last_line_is_not_matched_to_a_citation_on_the_first():
    assert _numbers("[2009] NZSC 33", "Respondent", "90/2008") == []


def test_a_bare_number_that_repeats_a_found_number_is_not_added_twice():
    assert _numbers("90/2008", "[2009] NZSC 33", "90/2008", "[2009] NZSC 33") == ["90/2008"]


def test_a_number_with_a_prefix_is_found_before_a_later_bare_number():
    assert _numbers("SC 5/2009", "90/2008", "[2009] NZSC 33") == ["SC 5/2009", "90/2008"]


def test_no_lines_no_numbers():
    assert find_file_numbers([]) == []


# -- file_number_region -----------------------------------------------------

def test_with_no_court_line_the_region_is_every_line():
    lines = _lines("NOTE: names suppressed", "SC 1/2020", "Counsel: A Smith", "SC 2/2020")
    assert file_number_region(lines, None) == lines


def test_the_suppression_banner_above_the_court_line_is_left_out():
    lines = _lines("Preamble", "NOTE: see SC 58/2019", "more banner text", COURT, "SC 110/2024")
    assert file_number_region(lines, 3) == [lines[0], lines[3], lines[4]]


@pytest.mark.parametrize("lead", ["NOTE: names suppressed", "ORDER PROHIBITING PUBLICATION OF NAMES"])
def test_both_banner_leads_cut_the_region(lead):
    lines = _lines(lead, "banner", COURT, "SC 1/2020")
    assert file_number_region(lines, 2) == lines[2:]


def test_a_banner_lead_below_the_court_line_does_not_cut():
    lines = _lines(COURT, "NOTE: see SC 58/2019", "SC 110/2024")
    assert file_number_region(lines, 0) == lines


def test_the_region_stops_at_the_counsel_label():
    lines = _lines(COURT, "SC 1/2020", "Counsel: A Smith for Appellants in SC 58/2019", "SC 2/2020")
    assert file_number_region(lines, 0) == lines[:2]


@pytest.mark.parametrize("label", ["Counsel:", "COUNSEL:", "Appearances:", "Appearance: A Smith", "Representation: A Smith"])
def test_every_counsel_spelling_stops_the_region(label):
    lines = _lines(COURT, "SC 1/2020", label, "SC 2/2020")
    assert file_number_region(lines, 0) == lines[:2]


@pytest.mark.parametrize("label", ["Hearing: 12 March 2020", "Court: Elias CJ", "Solicitors: Crown Law", "Judgment: 5 May 2020"])
def test_other_labels_do_not_stop_the_region(label):
    lines = _lines(COURT, "SC 1/2020", label, "SC 2/2020")
    assert file_number_region(lines, 0) == lines


# -- a party printed as an initial plus an earlier registry number ------------------

@pytest.mark.parametrize("text", ["B(SC 114/2010)", "K (CA 644/2008)", "M (SC34/2011)", "A (SC 30 & 32/2005)", "X (SC 112-113/2025)"])
def test_an_initial_followed_by_a_number_is_a_party_name(text):
    assert is_name_plus_file_number(text)


@pytest.mark.parametrize("text", ["SC 114/2010", "SC CRI 17/2004", "SC SC 12/2005", "SC 30 & 32/2005", "CIV-2018-404-2883", "no number here", ""])
def test_a_number_with_nothing_before_it_is_not_a_party_name(text):
    assert not is_name_plus_file_number(text)
