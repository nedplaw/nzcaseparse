from nzcaseparse.calibrate import calibrate
from nzcaseparse.footnote_lines import (
    FOOTNOTE_INDENT_TOLERANCE, document_body_left, first_numbered_line, is_lone_page_number, leads_a_row,
    looks_like_trailer, rejoin_raised_footnote_openings, strip_page_number)
from nzcaseparse.layout import Line, group_lines
from tests.factories import filler_body_words, make_doc, word

PAGE_WIDTH = 612.0


def _line(*spans):
    """One line from (text, x0) pairs, all at the same top."""
    return Line(page=1, elements=[word(text, x0, 700.0, size=10.0) for text, x0 in spans])


# first_numbered_line


def test_no_lines_gives_index_zero():
    assert first_numbered_line([], 100.0) == 0


def test_the_first_line_opening_with_a_number_at_the_margin_is_returned():
    lines = [_line(("quoted text", 120.0)), _line(("1", 100.0), ("A footnote.", 110.0))]
    assert first_numbered_line(lines, 100.0) == 1


def test_no_numbered_line_gives_the_length():
    lines = [_line(("Solicitors:", 100.0)), _line(("Smith & Co", 100.0))]
    assert first_numbered_line(lines, 100.0) == 2


def test_a_number_right_of_the_tolerance_is_not_a_footnote_number():
    far = 100.0 + FOOTNOTE_INDENT_TOLERANCE + 1
    assert first_numbered_line([_line(("3", far), ("text", far + 10))], 100.0) == 1


def test_a_number_at_exactly_the_tolerance_is_a_footnote_number():
    edge = 100.0 + FOOTNOTE_INDENT_TOLERANCE
    assert first_numbered_line([_line(("3", edge), ("text", edge + 10))], 100.0) == 0


def test_without_a_body_margin_the_regions_own_left_edge_plus_six_is_used():
    lines = [_line(("quoted", 100.0)), _line(("2", 106.0), ("x", 115.0))]
    assert first_numbered_line(lines, None) == 1
    lines = [_line(("quoted", 100.0)), _line(("2", 107.0), ("x", 115.0))]
    assert first_numbered_line(lines, None) == 2


def test_a_four_digit_number_that_is_not_a_year_opens_a_footnote():
    assert first_numbered_line([_line(("1234", 100.0), ("text", 130.0))], 100.0) == 0


def test_a_four_digit_year_does_not_open_a_footnote():
    assert first_numbered_line([_line(("2015", 100.0), ("text", 130.0))], 100.0) == 1


# is_lone_page_number, leads_a_row


def test_a_line_of_one_number_is_a_lone_page_number():
    assert is_lone_page_number(_line(("12", 300.0)))


def test_a_line_with_a_number_and_text_is_not_a_lone_page_number():
    assert not is_lone_page_number(_line(("12", 100.0), ("text", 120.0)))


def test_a_line_of_one_word_is_not_a_lone_page_number():
    assert not is_lone_page_number(_line(("word", 100.0)))


def test_a_number_with_a_heading_just_to_its_right_on_the_same_row_leads_a_row():
    number = Line(page=1, elements=[word("6", 100.0, 700.0, width=6.0)])
    heading = Line(page=1, elements=[word("Interpretation", 120.0, 700.0)])
    assert leads_a_row(number, [number, heading])


def test_a_number_with_nothing_beside_it_does_not_lead_a_row():
    number = Line(page=1, elements=[word("6", 100.0, 700.0, width=6.0)])
    below = Line(page=1, elements=[word("Interpretation", 120.0, 720.0)])
    assert not leads_a_row(number, [number, below])


def test_a_line_forty_points_to_the_right_is_not_beside_the_number():
    number = Line(page=1, elements=[word("6", 100.0, 700.0, width=6.0)])
    far = Line(page=1, elements=[word("Interpretation", 146.0, 700.0)])
    assert not leads_a_row(number, [number, far])


# strip_page_number


def test_a_bare_number_at_the_right_edge_is_dropped():
    note = _line(("1", 100.0), ("A footnote.", 110.0))
    page_number = Line(page=1, elements=[word("3", 520.0, 760.0, size=10.0)])
    assert strip_page_number([note, page_number], PAGE_WIDTH) == [note]


def test_a_bare_number_in_the_centre_is_dropped():
    note = _line(("1", 100.0), ("A footnote.", 110.0))
    page_number = Line(page=1, elements=[word("3", 300.0, 760.0, size=10.0, width=6.0)])
    assert strip_page_number([note, page_number], PAGE_WIDTH) == [note]


def test_a_bare_number_at_the_left_is_kept():
    note = _line(("1", 100.0), ("A footnote.", 110.0))
    left = Line(page=1, elements=[word("3", 100.0, 760.0, size=10.0, width=6.0)])
    assert strip_page_number([note, left], PAGE_WIDTH) == [note, left]


def test_a_four_digit_number_at_the_right_edge_is_kept():
    note = _line(("1", 100.0), ("A footnote.", 110.0))
    last = Line(page=1, elements=[word("1234", 520.0, 760.0, size=10.0)])
    assert strip_page_number([note, last], PAGE_WIDTH) == [note, last]


def test_a_last_line_of_text_is_kept_and_no_lines_gives_no_lines():
    note = _line(("1", 100.0), ("A footnote.", 110.0))
    assert strip_page_number([note], PAGE_WIDTH) == [note]
    assert strip_page_number([], PAGE_WIDTH) == []


# looks_like_trailer


def test_a_region_opening_with_solicitors_looks_like_a_trailer():
    assert looks_like_trailer(group_lines([word("Solicitors:", 100.0, 700.0, size=10.0)]))


def test_a_region_opening_with_copy_to_looks_like_a_trailer():
    assert looks_like_trailer(group_lines([word("Copy to: Smith", 100.0, 700.0, size=10.0)]))


def test_a_region_of_quoted_text_does_not_look_like_a_trailer_and_nor_does_an_empty_one():
    assert not looks_like_trailer(group_lines([word("quoted text", 100.0, 700.0, size=10.0)]))
    assert not looks_like_trailer([])


# rejoin_raised_footnote_openings


def _split_opening(italic_top=686.4, italic_x=112.0):
    italic = Line(page=1, elements=[word("Bullock v Condon", italic_x, italic_top, size=10.0, italic=True, width=90.0)])
    numbered = Line(page=1, elements=[word("13", 100.0, 689.1, size=7.0, width=8.0),
                                      word("[1907] 1 KB 264.", 205.0, 689.1, size=10.0, width=80.0)])
    return italic, numbered


def test_a_numberless_line_beside_the_numbered_line_below_it_is_merged_into_it():
    italic, numbered = _split_opening()
    out = rejoin_raised_footnote_openings([italic, numbered])
    assert len(out) == 1
    assert [e.text for e in out[0].elements] == ["13", "Bullock v Condon", "[1907] 1 KB 264."]


def test_two_lines_that_do_not_overlap_vertically_are_kept_apart():
    italic, numbered = _split_opening(italic_top=660.0)
    assert rejoin_raised_footnote_openings([italic, numbered]) == [italic, numbered]


def test_a_line_lying_over_the_footnote_text_is_not_merged():
    italic, numbered = _split_opening(italic_x=215.0)
    assert rejoin_raised_footnote_openings([italic, numbered]) == [italic, numbered]


def test_two_numbered_lines_are_kept_apart():
    first = _line(("1", 100.0), ("A footnote.", 110.0))
    second = _line(("2", 100.0), ("Another.", 110.0))
    assert rejoin_raised_footnote_openings([first, second]) == [first, second]


def test_a_numberless_line_on_another_page_is_not_merged():
    italic, numbered = _split_opening()
    italic.page = 2
    assert rejoin_raised_footnote_openings([italic, numbered]) == [italic, numbered]


# document_body_left


def test_the_body_margin_is_the_leftmost_paragraph_marker_of_the_body_lines():
    doc = make_doc({
        1: filler_body_words() + [word("[1]", 113.4, 100), word("[2]", 120.0, 300)],
        2: filler_body_words() + [word("[3]", 113.4, 100)],
    })
    assert document_body_left(doc, calibrate(doc)) == 113.4


def test_a_marker_in_the_footnote_region_is_not_a_body_margin():
    doc = make_doc({1: filler_body_words() + [word("[1]", 130.0, 100), word("[9]", 90.0, 740, size=10.0)]})
    assert document_body_left(doc, calibrate(doc)) == 130.0


def test_a_document_with_no_paragraph_marker_has_no_body_margin():
    doc = make_doc({1: filler_body_words()})
    assert document_body_left(doc, calibrate(doc)) is None
