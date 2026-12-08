import pytest

from nzcaseparse.patterns import PARA_MARKER, SOLICITORS_LABEL, footnote_number


# -- paragraph marker -------------------------------------------------------

@pytest.mark.parametrize("text", ["[47] The applicant submits", "[1] ", "[999]"])
def test_a_bracketed_one_to_three_digit_number_at_the_line_start_is_a_marker(text):
    assert PARA_MARKER.match(text)


@pytest.mark.parametrize("text", ["[2016] NZCA 18", "[2025] NZSC 197", "47 The applicant submits",
                                  "See [47] above", "[]", "[1a]"])
def test_a_year_in_a_citation_or_an_unbracketed_number_is_not_a_marker(text):
    assert not PARA_MARKER.match(text)


def test_the_marker_number_is_group_one():
    assert PARA_MARKER.match("[47] The").group(1) == "47"


# -- solicitors label -------------------------------------------------------

@pytest.mark.parametrize("text", ["Solicitors:", "Solicitor:", "Solicitors", "SOLICITORS:", "  Solicitors :",
                                  "Solicitors/Counsel:", "Solicitors / Counsel:", "Solicitors: Crown Law"])
def test_the_solicitors_label_forms(text):
    assert SOLICITORS_LABEL.match(text)


@pytest.mark.parametrize("text", ["Solicitors for the appellant", "The solicitors:", "Counsel:", "Solicitorship:"])
def test_other_lines_are_not_the_solicitors_label(text):
    assert not SOLICITORS_LABEL.match(text)


def test_text_after_the_label_is_group_one():
    assert SOLICITORS_LABEL.match("Solicitors: Crown Law, Wellington").group(1) == "Crown Law, Wellington"


# -- footnote number --------------------------------------------------------

@pytest.mark.parametrize("text, number", [("1", 1), ("12", 12), (" 7 ", 7), ("999", 999), ("1000", 1000),
                                          ("1899", 1899), ("2100", 2100), ("5000", 5000)])
def test_footnote_numbers(text, number):
    assert footnote_number(text) == number


@pytest.mark.parametrize("text", ["1900", "2015", "2099", "12a", "a12", "", "[12]", "12 13"])
def test_a_year_or_a_non_number_is_not_a_footnote_number(text):
    assert footnote_number(text) is None
