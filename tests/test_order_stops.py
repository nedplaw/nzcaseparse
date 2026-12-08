import pytest

from nzcaseparse.metadata.order_stops import ends_the_order, marker_line_is_order_text


@pytest.mark.parametrize("text", [
    "REASONS FOR DECLINING LEAVE TO APPEAL",
    "(REASONS)",
    "REASONS",
    "  REASONS  ",
])
def test_an_upper_case_reasons_heading_ends_the_order(text):
    assert ends_the_order(text)


@pytest.mark.parametrize("text", [
    "[Reasons to follow]",
    "Reasons for this order will follow.",
    "THE REASONS WILL FOLLOW",
    "UNREASONS",
    "(Reasons to follow)",
    "REASONS to follow shortly.",
    "REASONSABLE DOUBT",
])
def test_reasons_text_that_is_not_an_upper_case_heading_stays_in_the_order(text):
    assert not ends_the_order(text)


@pytest.mark.parametrize("text", [
    "Table of Contents",
    "TABLE OF CONTENTS",
    "table of contents",
    "Table of Contents Para No",
    "Table of Contents Para No.",
    "Table of Contents Para  No",
    "Table of Contents ParaNo",
])
def test_a_table_of_contents_heading_ends_the_order(text):
    assert ends_the_order(text)


def test_a_table_of_contents_heading_must_be_the_whole_line():
    assert not ends_the_order("The Table of Contents is attached")
    assert not ends_the_order("Table of Contents follows")


@pytest.mark.parametrize("text", ["Para No", "Para No.", "para no", "ParaNo"])
def test_the_para_no_column_header_ends_the_order(text):
    assert ends_the_order(text)


def test_para_no_must_be_the_whole_line():
    assert not ends_the_order("Para No 3")


@pytest.mark.parametrize("text", [
    "Judgments",
    "Judgment",
    "Judgments Paragraph No",
    "Judgments Paragraph No.",
    "Judgment Paragraph Number",
    "Judgments Para No",
    "Paragraph No",
    "Paragraph No.",
    "Paragraph Number",
    "Para Number",
    "Para No.",
])
def test_a_judges_index_header_ends_the_order(text):
    assert ends_the_order(text)


def test_a_judges_index_header_is_case_sensitive():
    assert not ends_the_order("JUDGMENTS")


def test_a_judges_index_header_must_be_the_whole_line():
    assert not ends_the_order("Judgments are reserved")


@pytest.mark.parametrize("text", [
    "Tipping & McGrath JJ [1]",
    "Glazebrook J [1]-[64]",
    "Winkelmann CJ, Ellen France and Williams JJ [1]",
])
def test_a_reasons_index_row_ends_the_order(text):
    assert ends_the_order(text)


def test_an_order_sentence_does_not_end_the_order():
    assert not ends_the_order("The application for leave to appeal is dismissed.")


def test_text_is_stripped_before_it_is_tested():
    assert ends_the_order("   Table of Contents   ")


# marker_line_is_order_text


@pytest.mark.parametrize("text", [
    "[5] is dismissed.",
    "[71] of its judgment.",
    "[463].",
    "[3], [4] and [5]",
    "[2];",
    "[2]:",
    "[2])",
    "[2]]",
    "[2]-[4]",
    "[2]–[4]",
])
def test_a_marker_that_continues_a_sentence_is_order_text(text):
    assert marker_line_is_order_text(text, "The appeal")


def test_a_marker_followed_by_a_capital_after_a_full_sentence_is_the_body():
    assert not marker_line_is_order_text("[1] The appellant was convicted.", "The appeal is dismissed.")


def test_a_marker_after_a_colon_opens_a_numbered_ground():
    assert marker_line_is_order_text("[1] Whether the Court erred", "The approved grounds are:")


def test_a_colon_followed_by_trailing_space_still_opens_a_ground():
    assert marker_line_is_order_text("[1] Whether the Court erred", "The approved grounds are:   ")


def test_a_colon_in_the_middle_of_the_previous_line_does_not():
    assert not marker_line_is_order_text("[1] The first.", "Note: the appeal is dismissed.")


def test_a_bare_marker_after_a_complete_sentence_is_the_body():
    assert not marker_line_is_order_text("[1]", "The appeal is dismissed.")


def test_a_bare_marker_after_a_colon_is_order_text():
    assert marker_line_is_order_text("[1]", "The grounds are:")
