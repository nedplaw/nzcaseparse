from nzcaseparse.elements import Element
from nzcaseparse.layout import Line, continues, group_lines
from tests.factories import word


def _line(text, top, size=12.0, page=1, x0=181.0):
    return Line(page=page, elements=[word(text, x0, top, size=size, width=len(text) * 6, page=page)])


def _texts(lines):
    return [ln.text for ln in lines]


# -- Line -------------------------------------------------------------------

def test_a_line_reports_its_top_left_edge_and_union_box():
    ln = Line(page=1, elements=[word("b", 150, 101, width=20), word("a", 100, 100, width=30)])
    assert ln.top == 100
    assert ln.x0 == 100
    assert ln.bbox == (100, 100, 170, 101 + 12 * 1.15)


def test_a_line_is_bold_only_when_every_span_on_it_is_bold():
    assert Line(page=1, elements=[word("A", 10, 10, bold=True), word("B", 30, 10, bold=True)]).is_bold
    assert not Line(page=1, elements=[word("A", 10, 10, bold=True), word("B", 30, 10)]).is_bold
    assert not Line(page=1, elements=[word("A", 10, 10)]).is_bold
    assert not Line(page=1, elements=[]).is_bold


def test_line_text_joins_two_physical_rows_with_a_space():
    ln = Line(page=1, elements=[word("Counsel for the", 100, 100, width=90), word("appellant", 100, 114, width=50)])
    assert ln.text == "Counsel for the appellant"


def test_line_text_is_stripped():
    assert Line(page=1, elements=[word("x", 100, 100, width=6)]).text == "x"


# -- group_lines: rows ------------------------------------------------------

def test_spans_on_one_row_become_one_line_in_left_to_right_order():
    lines = group_lines([word("world", 160, 100, width=30), word("Hello", 100, 100, width=50)])
    assert _texts(lines) == ["Hello world"]


def test_rows_come_out_top_to_bottom():
    lines = group_lines([word("second", 100, 130), word("first", 100, 100)])
    assert _texts(lines) == ["first", "second"]


def test_two_lines_one_line_height_apart_stay_separate():
    assert len(group_lines([word("a", 100, 100), word("b", 100, 114)])) == 2


def test_tops_a_fraction_of_a_point_apart_are_one_row_wherever_they_fall():
    # Rounding tops to buckets would split 313.2 from 313.9 at a bucket edge.
    lines = group_lines([word("Case", 100, 313.2, width=40), word("name", 145, 313.9, width=40)])
    assert _texts(lines) == ["Case name"]


def test_a_row_is_anchored_on_its_first_span_so_a_staircase_does_not_drift_into_one_row():
    spans = [word(str(i), 100 + 40 * i, 100 + 2.0 * i, width=20) for i in range(4)]   # tops 100, 102, 104, 106
    assert [ln.text for ln in group_lines(spans)] == ["0 1", "2 3"]


# -- group_lines: raised and lowered spans ----------------------------------

def test_a_subscript_that_drops_below_its_row_is_taken_back_into_it():
    spans = [word("moved to B", 100, 100, width=60),
             word("MSY", 161, 103, size=8.0, width=18),
             word("(the average biomass)", 182, 100, width=120)]
    assert _texts(group_lines(spans)) == ["moved to BMSY (the average biomass)"]


def test_a_following_line_of_the_same_size_is_not_taken_for_a_subscript():
    spans = [word("first line", 100, 100, width=60), word("next", 100, 103.5, width=30)]
    assert len(group_lines(spans)) == 2


def test_a_long_smaller_span_on_the_next_row_is_not_taken_for_a_subscript():
    spans = [word("first line", 100, 100, width=60), word("a short sentence", 100, 103, size=8.0, width=90)]
    assert len(group_lines(spans)) == 2


def test_a_paragraph_number_on_the_baseline_of_a_row_anchored_on_a_raised_marker_joins_it():
    spans = [word("9", 190, 98, size=8.0, superscript=True, width=5),
             word("[9]", 113, 101.3, width=20),
             word("The author", 140, 100, width=48)]
    lines = group_lines(spans)
    assert len(lines) == 1
    assert lines[0].elements[0].text == "[9]"


def test_two_rows_on_nearly_the_same_baseline_but_in_separate_columns_stay_apart():
    spans = [word("left column", 100, 100, width=60), word("right column", 400, 102.8, width=70)]
    assert len(group_lines(spans)) == 2


def test_rows_that_share_a_baseline_but_overlap_horizontally_stay_apart():
    spans = [word("overlap one", 100, 100, width=80), word("overlap two", 150, 103.5, width=80)]
    assert len(group_lines(spans)) == 2


def test_an_italic_name_set_a_point_higher_joins_the_row_it_sits_in():
    spans = [word("in", 100, 100, width=12),
             word("R v Taito", 115, 96.9, size=12.0, italic=True, width=55),
             word("at [5]", 173, 100, width=30)]
    assert _texts(group_lines(spans)) == ["in R v Taito at [5]"]


def test_no_spans_give_no_lines():
    assert group_lines([]) == []


def test_each_line_records_its_page():
    assert group_lines([word("x", 100, 100, page=3)])[0].page == 3


def test_rows_that_overlap_vertically_by_under_60_percent_of_the_shorter_stay_apart():
    spans = [word("left", 100, 100, width=40), word("right", 143, 110, width=40)]   # 3.8pt overlap of 13.8
    assert len(group_lines(spans)) == 2


# -- continues -----------------------------------------------------------------

def test_a_line_just_below_continues_the_value():
    assert continues(_line("A", 100.0), _line("B", 113.8))


def test_a_blank_line_gap_starts_a_new_value():
    assert not continues(_line("A", 100.0), _line("B", 127.6))


def test_the_gap_limit_is_1_8_times_the_font_size():
    assert continues(_line("A", 100.0), _line("B", 121.5))
    assert not continues(_line("A", 100.0), _line("B", 121.7))


def test_a_new_page_never_continues_the_value():
    assert not continues(_line("A", 700.0), _line("B", 60.0, page=2))


def test_a_line_with_no_font_size_always_continues():
    no_size = Line(page=1, elements=[Element(page=1, bbox=(0, 100, 50, 112), text="A")])
    assert continues(no_size, _line("B", 400.0))


def test_the_gap_is_measured_against_the_font_size_not_the_box_height():
    tall = Line(page=1, elements=[Element(page=1, bbox=(0, 100, 50, 116.2), text="A", size=12.0)])
    assert not continues(tall, _line("B", 127.6))


# -- merge_split_pinpoint_rows --------------------------------------------------

from nzcaseparse.layout import merge_split_pinpoint_rows  # noqa: E402


def _row(text, top, x0=113.0, width=None):
    return Line(page=1, elements=[word(text, x0, top, width=width if width is not None else len(text) * 6)])


def _merged(lines, **kw):
    return [ln.text for ln in merge_split_pinpoint_rows(lines, **kw)]


def test_a_lone_pinpoint_beside_its_heading_is_merged_into_it():
    assert _merged([_row("Introduction", 100), _row("[1]", 103, x0=500)]) == ["Introduction [1]"]


def test_a_pinpoint_above_its_partner_is_merged_into_it_too():
    assert _merged([_row("[1]", 97, x0=500), _row("Introduction", 100)]) == ["Introduction [1]"]


def test_the_partner_above_is_preferred_to_the_one_below():
    lines = [_row("Above", 100), _row("[1]", 102, x0=500), _row("Below", 104)]
    assert _merged(lines) == ["Above [1]", "Below"]


def test_a_partner_exactly_at_the_tolerance_is_taken():
    assert _merged([_row("Heading", 100), _row("[1]", 104, x0=500)]) == ["Heading [1]"]


def test_a_partner_beyond_the_tolerance_is_not():
    assert _merged([_row("Heading", 100), _row("[1]", 104.5, x0=500)]) == ["Heading", "[1]"]


def test_the_tolerance_can_be_changed():
    assert _merged([_row("Heading", 100), _row("[1]", 110, x0=500)], tolerance=10.0) == ["Heading [1]"]


def test_a_lone_pinpoint_with_no_neighbour_stays():
    assert _merged([_row("[1]", 100)]) == ["[1]"]


def test_a_line_that_already_ends_in_a_pinpoint_is_not_a_partner():
    first = Line(page=1, elements=[word("Heading", 113, 100, width=42), word("[1]", 500, 100, width=18)])
    assert _merged([first, _row("[2]", 102, x0=500)]) == ["Heading [1]", "[2]"]


def test_two_lone_pinpoints_are_not_merged_with_each_other():
    assert _merged([_row("[1]", 100), _row("[2]", 102)]) == ["[1]", "[2]"]


def test_a_pinpoint_with_text_in_the_same_span_is_not_lone():
    assert _merged([_row("Heading", 100), _row("see [1]", 102)]) == ["Heading", "see [1]"]


def test_a_pinpoint_of_several_spans_is_not_lone():
    two = Line(page=1, elements=[word("[", 500, 102, width=4), word("1]", 504, 102, width=8)])
    assert _merged([_row("Heading", 100), two]) == ["Heading", "[1]"]


def test_a_partner_with_no_text_is_not_taken():
    blank = Line(page=1, elements=[word(" ", 113, 100, width=4)])
    assert _merged([blank, _row("[1]", 102, x0=500)]) == ["", "[1]"]


def test_a_partner_already_merged_is_not_taken_twice():
    lines = [_row("[1]", 100, x0=500), _row("Heading", 102), _row("[2]", 104, x0=500)]
    assert _merged(lines) == ["Heading [1]", "[2]"]


def test_the_merged_line_keeps_the_partner_first_and_the_pinpoint_last():
    out = merge_split_pinpoint_rows([_row("Heading", 100), _row("[1]", 102, x0=500)])
    assert [e.text for e in out[0].elements] == ["Heading", "[1]"]


def test_lines_with_no_lone_pinpoint_come_back_unchanged():
    lines = [_row("A", 100), _row("B", 120)]
    assert merge_split_pinpoint_rows(lines) == lines


def test_a_merged_earlier_partner_keeps_its_place_in_the_list():
    lines = [_row("First", 50), _row("Heading", 100), _row("[1]", 102, x0=500), _row("Last", 150)]
    assert _merged(lines) == ["First", "Heading [1]", "Last"]


def test_a_span_that_only_starts_with_a_pinpoint_is_not_lone():
    assert _merged([_row("Heading", 100), _row("[1] more", 102)]) == ["Heading", "[1] more"]


def test_a_pinpoint_of_several_digits_is_lone():
    assert _merged([_row("Heading", 100), _row("[123]", 102, x0=500)]) == ["Heading [123]"]
