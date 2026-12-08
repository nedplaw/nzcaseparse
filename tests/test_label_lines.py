from nzcaseparse.layout import Line
from nzcaseparse.metadata.label_lines import (
    label_before_value, merge_label_split_over_lines, merge_reasons_for_judgment, prepare_label_lines)
from tests.factories import word

LABEL_X = 113.0
VALUE_X = 300.0


def _line(*spans, top=100.0, page=1, size=12.0):
    """A line from (text, x0) spans, or from a bare text placed at the label column."""
    spans = [(s, LABEL_X) if isinstance(s, str) else s for s in spans]
    return Line(page=page, elements=[word(text, x0, top, size=size, width=len(text) * 6, page=page) for text, x0 in spans])


def _texts(lines):
    return [line.text for line in lines]


# -- "Reasons for" over "Judgment:" ------------------------------------------------

def test_reasons_for_over_a_judgment_label_becomes_one_label_line():
    lines = [_line("Reasons for", top=100), _line("Judgment:", ("16 September 2011", VALUE_X), top=114)]
    assert _texts(merge_reasons_for_judgment(lines)) == ["Reasons for Judgment: 16 September 2011"]


def test_the_merge_is_case_insensitive_and_keeps_the_lines_around_it():
    lines = [_line("Hearing: 14 May", top=80), _line("reasons for", top=100), _line("Judgment: 16 May", top=114), _line("Counsel:", top=128)]
    assert _texts(merge_reasons_for_judgment(lines)) == ["Hearing: 14 May", "reasons for Judgment: 16 May", "Counsel:"]


def test_only_a_reasons_for_line_is_merged_into_the_judgment_label():
    lines = [_line("Hearing: 3 May", top=100), _line("Judgment: 4 May", top=114)]
    assert _texts(merge_reasons_for_judgment(lines)) == ["Hearing: 3 May", "Judgment: 4 May"]


def test_reasons_for_is_not_merged_across_a_page_break():
    lines = [_line("Reasons for", page=1), _line("Judgment: 16 May", page=2)]
    assert _texts(merge_reasons_for_judgment(lines)) == ["Reasons for", "Judgment: 16 May"]


def test_reasons_for_is_not_merged_with_a_different_label():
    lines = [_line("Reasons for", top=100), _line("Hearing: 16 May", top=114)]
    assert _texts(merge_reasons_for_judgment(lines)) == ["Reasons for", "Hearing: 16 May"]


def test_reasons_for_is_not_merged_with_a_numbered_judgment_label():
    lines = [_line("Reasons for", top=100), _line("Judgment (No 1): 16 May", top=114)]
    assert len(merge_reasons_for_judgment(lines)) == 2


def test_the_merge_leaves_its_input_list_alone():
    lines = [_line("Reasons for", top=100), _line("Judgment: 16 May", top=114)]
    merge_reasons_for_judgment(lines)
    assert len(lines) == 2


# -- a value printed just above its label --------------------------------------------

def test_a_value_printed_above_its_empty_label_is_put_after_it():
    lines = [_line(("Smith J", VALUE_X), top=96), _line("Counsel:", top=100)]
    assert _texts(label_before_value(lines)) == ["Counsel:", "Smith J"]


def test_two_labels_each_with_a_value_above_are_both_put_right():
    lines = [_line(("A for X", VALUE_X), top=96), _line("Counsel:", top=100),
             _line(("3 May 2015", VALUE_X), top=124), _line("Judgment:", top=128)]
    assert _texts(label_before_value(lines)) == ["Counsel:", "A for X", "Judgment:", "3 May 2015"]


def test_a_label_that_has_its_own_value_is_not_moved():
    lines = [_line(("Smith J", VALUE_X), top=96), _line("Counsel: A for X", top=100)]
    assert _texts(label_before_value(lines)) == ["Smith J", "Counsel: A for X"]


def test_a_line_that_is_itself_a_label_is_not_moved_past_the_next_label():
    lines = [_line("Hearing:", ("x", VALUE_X), top=96), _line("Counsel:", top=100)]
    assert _texts(label_before_value(lines)) == ["Hearing: x", "Counsel:"]


def test_a_value_a_full_line_above_is_the_previous_blocks_own_last_line():
    lines = [_line(("Smith J", VALUE_X), top=86), _line("Counsel:", top=100)]
    assert _texts(label_before_value(lines)) == ["Smith J", "Counsel:"]


def test_a_value_level_with_its_label_is_not_moved():
    lines = [_line(("Smith J", VALUE_X), top=100), _line("Counsel:", top=100)]
    assert _texts(label_before_value(lines)) == ["Smith J", "Counsel:"]


def test_a_value_not_indented_into_the_value_column_is_not_moved():
    lines = [_line(("Smith J", LABEL_X + 20), top=96), _line("Counsel:", top=100)]
    assert _texts(label_before_value(lines)) == ["Smith J", "Counsel:"]


def test_a_value_indented_a_little_over_the_minimum_is_moved():
    lines = [_line(("Smith J", LABEL_X + 40), top=96), _line("Counsel:", top=100)]
    assert _texts(label_before_value(lines)) == ["Counsel:", "Smith J"]


def test_a_label_printed_in_the_value_column_is_not_taken_for_a_value():
    lines = [_line(("Court:", VALUE_X), top=96), _line("Counsel:", top=100)]
    assert _texts(label_before_value(lines)) == ["Court:", "Counsel:"]


def test_a_value_that_was_moved_is_not_moved_again_onto_the_next_label():
    lines = [_line(("Smith J", VALUE_X), top=96), _line("Counsel:", top=100), _line("Court:", top=104)]
    assert _texts(label_before_value(lines)) == ["Counsel:", "Smith J", "Court:"]


def test_a_value_on_the_previous_page_is_not_moved():
    lines = [_line(("Smith J", VALUE_X), top=96, page=1), _line("Counsel:", top=100, page=2)]
    assert _texts(label_before_value(lines)) == ["Smith J", "Counsel:"]


# -- a label split over two lines, its value on the first -----------------------------

def test_a_label_whose_tail_wraps_is_rebuilt_with_the_value_after_it():
    lines = [_line("Further memoranda", ("10 May 2021", VALUE_X), top=100), _line("filed:", top=114)]
    assert _texts(merge_label_split_over_lines(lines)) == ["Further memoranda filed: 10 May 2021"]


def test_the_label_is_the_longest_leading_run_of_spans_that_reads_as_a_label():
    lines = [_line("Further", ("memoranda", 170.0), ("10 May 2021", VALUE_X), top=100), _line("filed:", top=114)]
    assert _texts(merge_label_split_over_lines(lines)) == ["Further memoranda filed: 10 May 2021"]


def test_a_tail_that_is_not_lower_case_with_a_colon_does_not_merge():
    lines = [_line("Further memoranda", ("10 May 2021", VALUE_X), top=100), _line("Filed:", top=114)]
    assert len(merge_label_split_over_lines(lines)) == 2


def test_a_tail_not_at_the_same_left_edge_does_not_merge():
    lines = [_line("Further memoranda", ("10 May 2021", VALUE_X), top=100), _line(("filed:", LABEL_X + 10), top=114)]
    assert len(merge_label_split_over_lines(lines)) == 2


def test_a_tail_a_blank_line_or_a_page_away_does_not_merge():
    first = _line("Further memoranda", ("10 May 2021", VALUE_X), top=100)
    assert len(merge_label_split_over_lines([first, _line("filed:", top=140)])) == 2
    assert len(merge_label_split_over_lines([first, _line("filed:", top=114, page=2)])) == 2


def test_a_first_line_with_a_colon_does_not_merge():
    lines = [_line("Further memoranda:", ("10 May 2021", VALUE_X), top=100), _line("filed:", top=114)]
    assert len(merge_label_split_over_lines(lines)) == 2


def test_a_colon_in_the_value_stops_the_merge_too():
    lines = [_line("Further memoranda", ("10:30 am", VALUE_X), top=100), _line("filed:", top=114)]
    assert len(merge_label_split_over_lines(lines)) == 2


def test_spans_out_of_order_on_a_line_are_split_by_position():
    first = Line(page=1, elements=[word("10 May 2021", VALUE_X, 100.0, width=66), word("Further memoranda", LABEL_X, 100.0, width=102)])
    assert _texts(merge_label_split_over_lines([first, _line("filed:", top=114)])) == ["Further memoranda filed: 10 May 2021"]


def test_a_label_fragment_is_at_most_three_words():
    lines = [_line("Further memoranda on matter", ("10 May 2021", VALUE_X), top=100), _line("filed:", top=114)]
    assert len(merge_label_split_over_lines(lines)) == 2


def test_a_first_line_with_one_span_has_no_value_to_split_off():
    lines = [_line("Further memoranda", top=100), _line("filed:", top=114)]
    assert len(merge_label_split_over_lines(lines)) == 2


def test_a_first_line_that_does_not_open_with_a_label_fragment_does_not_merge():
    lines = [_line("the further memoranda", ("10 May 2021", VALUE_X), top=100), _line("filed:", top=114)]
    assert len(merge_label_split_over_lines(lines)) == 2


def test_a_wrapped_hearing_label_with_a_date_is_left_for_the_date_label_pattern():
    lines = [_line("Hearing", ("14 May 2015", VALUE_X), top=100), _line("application:", top=114)]
    assert len(merge_label_split_over_lines(lines)) == 2


# -- all three, in the scan's order ----------------------------------------------------

def test_the_preparation_runs_the_three_steps_in_order():
    lines = [_line("Reasons for", top=60), _line("Judgment: 3 May", top=74),
             _line(("A for X", VALUE_X), top=96), _line("Counsel:", top=100)]
    assert _texts(prepare_label_lines(lines)) == ["Reasons for Judgment: 3 May", "Counsel:", "A for X"]


def test_reasons_for_is_merged_before_a_value_is_moved_back_in_front_of_its_label():
    lines = [_line("Reasons for", top=90), _line(("Smith J", VALUE_X), top=96), _line("Judgment:", top=100)]
    assert _texts(prepare_label_lines(lines)) == ["Reasons for", "Judgment:", "Smith J"]
