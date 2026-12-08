from nzcaseparse.elements import Element
from nzcaseparse.footnote_lines import first_numbered_line, is_lone_page_number, leads_a_row, rejoin_raised_footnote_openings
from nzcaseparse.layout import Line
from tests.factories import word


def test_two_lines_that_overlap_by_less_than_half_the_shorter_height_are_kept_apart():
    italic = Line(page=1, elements=[word("Bullock", 112.0, 680.0, size=10.0, width=40.0)])  # 680 to 691.5
    numbered = Line(page=1, elements=[word("13", 100.0, 689.0, size=10.0, width=8.0)])  # 689 to 700.5
    assert rejoin_raised_footnote_openings([italic, numbered]) == [italic, numbered]


def test_two_side_by_side_numbered_lines_are_kept_apart():
    first = Line(page=1, elements=[word("1", 100.0, 700.0, size=10.0, width=6.0)])
    second = Line(page=1, elements=[word("2", 300.0, 700.0, size=10.0, width=6.0)])
    assert rejoin_raised_footnote_openings([first, second]) == [first, second]


def test_two_side_by_side_numberless_lines_are_kept_apart():
    first = Line(page=1, elements=[word("alpha", 100.0, 700.0, size=10.0, width=30.0)])
    second = Line(page=1, elements=[word("beta", 300.0, 700.0, size=10.0, width=30.0)])
    assert rejoin_raised_footnote_openings([first, second]) == [first, second]


def test_a_line_with_no_height_is_not_merged():
    flat = Line(page=1, elements=[Element(page=1, bbox=(112.0, 700.0, 150.0, 700.0), text="flat", size=10.0)])
    numbered = Line(page=1, elements=[word("13", 100.0, 700.0, size=10.0, width=8.0)])
    assert rejoin_raised_footnote_openings([flat, numbered]) == [flat, numbered]


def test_a_line_of_two_numbers_is_not_a_lone_page_number():
    line = Line(page=1, elements=[word("1", 100.0, 700.0, size=10.0), word("2", 120.0, 700.0, size=10.0)])
    assert not is_lone_page_number(line)


def _numbered(x0, text="3"):
    return Line(page=1, elements=[word(text, x0, 700.0, size=10.0, width=6.0), word("text", x0 + 20, 700.0, size=10.0)])


def test_a_number_up_to_fifteen_points_right_of_the_body_margin_opens_a_footnote_and_one_further_does_not():
    assert first_numbered_line([_numbered(115.0)], 100.0) == 0
    assert first_numbered_line([_numbered(115.5)], 100.0) == 1


def _row(number_top, heading_x, heading_top):
    number = Line(page=1, elements=[word("6", 100.0, number_top, size=10.0, width=6.0)])
    heading = Line(page=1, elements=[word("Interpretation", heading_x, heading_top, size=10.0)])
    return number, heading


def test_a_heading_up_to_four_points_off_the_numbers_row_leads_it_and_one_further_does_not():
    number, heading = _row(40.0, 140.0, 43.9)
    assert leads_a_row(number, [number, heading])
    number, heading = _row(40.0, 140.0, 44.1)
    assert not leads_a_row(number, [number, heading])


def test_a_heading_up_to_forty_points_right_of_the_number_leads_it_and_one_further_does_not():
    number, heading = _row(40.0, 145.9, 40.0)
    assert leads_a_row(number, [number, heading])
    number, heading = _row(40.0, 146.1, 40.0)
    assert not leads_a_row(number, [number, heading])


def test_a_line_that_starts_left_of_the_numbers_right_edge_does_not_lead_it():
    number, heading = _row(40.0, 103.0, 40.0)
    assert not leads_a_row(number, [number, heading])


def test_a_line_with_no_width_does_not_lead_itself():
    flat = Line(page=1, elements=[Element(page=1, bbox=(100.0, 40.0, 100.0, 51.0), text="6", size=10.0)])
    assert not leads_a_row(flat, [flat])
