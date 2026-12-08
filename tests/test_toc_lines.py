import pytest

from nzcaseparse.layout import Line
from nzcaseparse.metadata.toc_lines import (
    closes_open_bracket, is_all_caps_line, is_part_heading_apart, looks_like_continuation, lone_pinpoint, opens_toc,
    row_pinpoint)
from tests.factories import PAGE_W, word


def _row(heading, pinpoint=None, top=100.0, bold=False, italic=False):
    elements = [word(heading, 113.0, top, bold=bold, italic=italic, width=len(heading) * 6)]
    if pinpoint:
        elements.append(word(pinpoint, 500.0, top, width=24))
    return Line(page=1, elements=elements)


def _plain(text, top=100.0, x0=113.0):
    return Line(page=1, elements=[word(text, x0, top, width=len(text) * 6)])


# row_pinpoint


@pytest.mark.parametrize("pinpoint, expected", [("[8]", "8"), ("[108]", "108"), ("[8](a)", "8"), ("[8](iii)", "8"),
                                                ("[8](abcde)", None), ("8", None), ("[a]", None)])
def test_a_separate_last_span_gives_the_row_its_pinpoint(pinpoint, expected):
    assert row_pinpoint(_row("Introduction", pinpoint)) == expected


def test_a_row_with_no_pinpoint_gives_none():
    assert row_pinpoint(_row("Introduction")) is None


def test_a_pinpoint_fused_to_the_end_of_one_span_is_found():
    assert row_pinpoint(_plain("Introduction ........ [31]")) == "31"


def test_a_pinpoint_fused_after_an_ellipsis_leader_is_found():
    assert row_pinpoint(_plain("Introduction………. [31]")) == "31"


def test_a_line_that_is_only_a_fused_pinpoint_is_not_a_row():
    assert row_pinpoint(_plain("[31]")) is None


def test_a_pinpoint_in_the_middle_of_the_text_is_not_one():
    assert row_pinpoint(_plain("See [31] for more")) is None


def test_a_last_span_that_is_not_a_pinpoint_falls_back_to_the_fused_test():
    assert row_pinpoint(_row("Heading [3]", "text")) is None


def test_a_separate_pinpoint_wins_over_a_fused_one():
    line = Line(page=1, elements=[word("Heading [3]", 113.0, 100.0, width=66), word("[8]", 500.0, 100.0, width=24)])
    assert row_pinpoint(line) == "8"


# lone_pinpoint


def test_a_pinpoint_alone_in_the_right_hand_column_is_lone():
    assert lone_pinpoint(_plain("[1]", x0=500.0), PAGE_W) == "1"


def test_a_pinpoint_alone_at_the_left_is_not_lone():
    assert lone_pinpoint(_plain("[1]", x0=113.0), PAGE_W) is None


def test_a_pinpoint_exactly_at_the_column_start_is_lone():
    assert lone_pinpoint(_plain("[1]", x0=PAGE_W * 0.6), PAGE_W) == "1"


def test_a_line_of_two_spans_is_never_lone():
    assert lone_pinpoint(_row("Heading", "[1]"), PAGE_W) is None


def test_text_that_is_not_a_pinpoint_is_not_lone():
    assert lone_pinpoint(_plain("Heading", x0=500.0), PAGE_W) is None


def test_a_lone_lettered_pinpoint_gives_its_number():
    assert lone_pinpoint(_plain("[8](a)", x0=500.0), PAGE_W) == "8"


# is_all_caps_line


@pytest.mark.parametrize("text, expected", [("INTRODUCTION", True), ("PART A", True), ("AB", False), ("ABC", True),
                                            ("Introduction", False), ("INTRODUCTION and", False),
                                            ("1 2 3", False), ("A1B", False), ("", False)])
def test_a_caps_line_has_three_letters_all_capitals(text, expected):
    assert is_all_caps_line(text) is expected


# is_part_heading_apart


def test_a_caps_line_over_a_title_case_row_is_a_part_heading():
    row = _row("A brief outline", "[1]")
    assert is_part_heading_apart(_plain("INTRODUCTION"), row.elements, "A brief outline")


def test_a_caps_line_over_a_caps_row_is_a_wrapped_heading():
    row = _row("OF THE CASES", "[1]")
    assert not is_part_heading_apart(_plain("INTRODUCTION"), row.elements, "OF THE CASES")


def test_a_bold_line_over_an_italic_row_is_a_part_heading():
    previous = _row("The statutory context", bold=True)
    row = _row("The Act 2000", "[9]", italic=True)
    assert is_part_heading_apart(previous, row.elements, "The Act 2000")


def test_the_same_style_over_a_row_is_a_wrapped_heading():
    previous = _row("The statutory context and", bold=True)
    row = _row("its effects", "[9]", bold=True)
    assert not is_part_heading_apart(previous, row.elements, "its effects")


def test_a_mixed_style_line_says_nothing():
    mixed = Line(page=1, elements=[word("plain", 113, 100, width=30), word("Italic", 150, 100, italic=True, width=36)])
    row = _row("next", "[9]", bold=True)
    assert not is_part_heading_apart(mixed, row.elements, "next")


def test_a_row_of_only_the_pinpoint_has_no_style():
    previous = _row("Heading", bold=True)
    assert not is_part_heading_apart(previous, [word("[9]", 500, 100, width=24)], "")


# looks_like_continuation


@pytest.mark.parametrize("text, expected", [
    ("consideration to the principles", True), ("Consideration", False), ("(a) the first", False),
    ("(iii) the third", False), ("(2) the second", False), ("“the Minister believes", False), ("‘the person", False),
    ("\"the person", False), ("'the person", False), ("12 months of", True), ("123", False), ("", False),
    ("(some words", True), ("(Some words", False), ("a) closing", False), ("(ab) two", True), ("(xi) eleven", True),
    ("(i) one", False), ("(iv) four", False), ("(vi) six", False), ("(ix) nine", False), ("(x) ten", False),
])
def test_a_line_opening_in_lower_case_is_a_continuation_unless_it_is_a_sub_item_or_quote(text, expected):
    assert looks_like_continuation(text) is expected


# closes_open_bracket


@pytest.mark.parametrize("text, next_text, expected", [
    ("Arnold JJ (given by", "Glazebrook J)", True), ("Arnold JJ (given by", "Glazebrook J", False),
    ("Arnold JJ given by", "Glazebrook J)", False), ("Arnold JJ (given by", "(Glazebrook J)", False),
    ("a (b) (c", "d)", True), ("a (b)", "c)", False), ("", "", False),
])
def test_an_open_bracket_closed_on_the_next_line(text, next_text, expected):
    assert closes_open_bracket(text, next_text) is expected


# opens_toc


def _page(*rows):
    return [row if isinstance(row, Line) else _plain(row, top=100.0 + 20 * i) for i, row in enumerate(rows)]


def _open(lines, index=0, have_entries=False):
    return opens_toc(lines, index, have_entries, PAGE_W)


@pytest.mark.parametrize("text", ["Table of Contents", "TABLE OF CONTENTS", "Table  of  Contents Para No", "T ABLE OF CONTENTS"])
def test_a_table_of_contents_heading_opens_one_in_any_case_and_spacing(text):
    assert _open(_page(text, _row("Intro", "[1]", top=120.0))) == "heading"


def test_a_table_of_contents_heading_over_a_judges_index_row_does_not_open_one():
    lines = _page("Table of Contents", _row("Elias CJ", "[1]", top=120.0))
    assert _open(lines) is None


def test_a_reasons_row_under_the_heading_is_a_contents_row():
    lines = _page("Table of Contents", _row("Reasons of Smith J (given by Smith J)", "[1]", top=120.0))
    assert _open(lines) == "heading"


def test_a_table_of_contents_heading_with_no_rows_still_opens_one():
    assert _open(_page("Table of Contents", "plain")) == "heading"


def test_a_judges_row_beyond_the_lookahead_is_not_seen():
    lines = _page("Table of Contents", "x", "y", "z", "w", _row("Elias CJ", "[1]", top=200.0))
    assert _open(lines) == "heading"


def test_a_contents_heading_opens_one_when_a_pinpoint_row_follows():
    assert _open(_page("Contents", _row("Introduction", "[1]", top=120.0))) == "heading"


def test_a_contents_heading_opens_one_when_a_lone_pinpoint_follows():
    assert _open(_page("Contents", _plain("[1]", top=120.0, x0=500.0))) == "heading"


def test_a_contents_heading_with_no_pinpoint_row_is_a_word():
    assert _open(_page("Contents", "of the lease")) is None


def test_a_contents_heading_in_upper_case_is_matched_in_lower_case_form():
    assert _open(_page("CONTENTS", _row("Introduction", "[1]", top=120.0))) == "heading"


def test_a_pinpoint_row_beyond_the_lookahead_is_not_seen():
    lines = _page("Contents", "a", "b", "c", "d", _row("Introduction", "[1]", top=200.0))
    assert _open(lines) is None


@pytest.mark.parametrize("header", ["Para No", "Para No.", "Para", "para"])
def test_a_para_no_header_opens_a_table_of_contents_when_a_non_judges_row_follows(header):
    assert _open(_page(header, _row("Introduction", "[1]", top=120.0))) == "heading"


def test_a_para_no_header_over_a_judges_index_row_is_not_a_table_of_contents():
    assert _open(_page("Para No", _row("Elias CJ", "[1]", top=120.0))) is None


def test_a_para_no_header_with_no_pinpoint_row_after_it_is_not_one():
    assert _open(_page("Para No", "plain text")) is None


def test_a_para_no_header_does_not_open_when_entries_are_already_open():
    assert _open(_page("Para No", "plain text"), have_entries=True) is None


def test_a_para_no_header_opens_even_when_entries_exist():
    assert _open(_page("Para No", _row("Introduction", "[1]", top=120.0)), have_entries=True) == "heading"


def _headless(first, second_pinpoint="[5]"):
    return _page(first, "text", _row("Next", second_pinpoint, top=140.0))


def test_a_headless_first_row_opens_a_table_of_contents():
    lines = [_row("Introduction", "[1]", top=100.0), _row("Background", "[5]", top=120.0)]
    assert _open(lines) == "row"


def test_a_headless_table_needs_the_next_pinpoint_to_point_further_on():
    lines = [_row("Introduction", "[1]", top=100.0), _row("Background", "[1]", top=120.0)]
    assert _open(lines) is None


def test_a_headless_table_needs_a_second_pinpoint_row():
    assert _open([_row("Introduction", "[1]", top=100.0), _plain("text", top=120.0)]) is None


def test_a_headless_table_sees_a_second_row_up_to_three_lines_on():
    lines = [_row("Introduction", "[1]"), _plain("a", top=120.0), _plain("b", top=140.0), _row("Next", "[5]", top=160.0)]
    assert _open(lines) == "row"


def test_a_headless_table_does_not_see_a_second_row_four_lines_on():
    lines = [_row("Introduction", "[1]"), _plain("a", top=120.0), _plain("b", top=140.0), _plain("c", top=160.0),
             _row("Next", "[5]", top=180.0)]
    assert _open(lines) is None


def test_a_headless_table_must_start_at_one():
    assert _open([_row("Introduction", "[2]"), _row("Background", "[5]", top=120.0)]) is None


def test_a_caps_part_heading_over_the_first_row_opens_a_headless_table():
    lines = [_plain("INTRODUCTION"), _row("A brief outline", "[1]", top=120.0), _row("Next", "[5]", top=140.0)]
    assert _open(lines) == "row"


def test_a_title_case_line_over_the_first_row_does_not_open_a_headless_table():
    lines = [_plain("Introduction"), _row("A brief outline", "[1]", top=120.0), _row("Next", "[5]", top=140.0)]
    assert _open(lines) is None


def test_a_headless_table_is_not_opened_when_entries_already_exist():
    lines = [_row("Introduction", "[1]"), _row("Background", "[5]", top=120.0)]
    assert _open(lines, have_entries=True) is None


def test_a_caps_line_as_the_last_line_cannot_open_a_headless_table():
    assert _open([_plain("INTRODUCTION")]) is None


def test_an_ordinary_line_opens_nothing():
    assert _open(_page("plain text", "more text")) is None


# pinned after mutation testing


def test_a_pinpoint_row_on_the_fourth_line_after_a_contents_heading_is_seen():
    lines = _page("Contents", "a", "b", "c", _row("Introduction", "[1]", top=180.0))
    assert _open(lines) == "heading"


def test_a_lone_pinpoint_just_left_of_the_column_start_is_not_lone():
    assert lone_pinpoint(_plain("[1]", x0=PAGE_W * 0.55), PAGE_W) is None


def test_a_two_digit_numbered_sub_item_is_not_a_continuation():
    assert looks_like_continuation("(12) the twelfth") is False


def test_a_long_roman_sub_item_is_not_a_continuation():
    assert looks_like_continuation("(viii) the eighth") is False


def test_a_lettered_pinpoint_of_four_letters_is_a_pinpoint():
    assert row_pinpoint(_row("Heading", "[8](abcd)")) == "8"


def test_a_line_opening_on_a_letter_with_no_case_is_not_a_continuation():
    assert looks_like_continuation("بب text") is False


def test_a_lone_pinpoint_split_over_two_spans_is_not_lone():
    line = Line(page=1, elements=[word("[", 500, 100, width=4), word("1]", 504, 100, width=8)])
    assert lone_pinpoint(line, PAGE_W) is None


def test_a_bold_line_over_a_plain_row_is_a_part_heading():
    previous = _row("The statutory context", bold=True)
    row = _row("A plain row", "[9]")
    assert is_part_heading_apart(previous, row.elements, "A plain row")


@pytest.mark.parametrize("heading", ["Reasons of Smith J", "REASONS of Smith J", "Reason of Smith J"])
def test_a_reasons_row_under_the_heading_is_a_contents_row_in_any_form(heading):
    lines = _page("Table of Contents", _row(heading, "[1]", top=120.0))
    assert _open(lines) == "heading"


def test_it_is_the_first_pinpoint_row_that_decides_whether_this_is_the_judges_index():
    lines = _page("Table of Contents", _row("Introduction", "[1]", top=120.0), _row("Elias CJ", "[5]", top=140.0))
    assert _open(lines) == "heading"


def test_a_line_that_only_starts_with_contents_is_not_a_contents_heading():
    assert _open(_page("Contents of the lease", _row("Introduction", "[1]", top=120.0))) is None
