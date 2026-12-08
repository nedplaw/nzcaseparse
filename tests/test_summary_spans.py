from nzcaseparse.metadata.summary_spans import summary_of_reasons_spans
from tests.factories import make_doc, word


def _line(text, top, x0=113.0):
    return word(text, x0, top, width=len(text) * 6)


def test_no_heading_gives_no_span():
    assert summary_of_reasons_spans(make_doc({1: [_line("[1] Body text.", 100.0)]})) == []


def test_a_span_runs_from_the_heading_to_the_next_boundary():
    pages = {1: [_line("SUMMARY OF REASONS", 100.0), _line("First ground", 130.0)],
             2: [_line("TABLE OF CONTENTS", 60.0)]}
    assert summary_of_reasons_spans(make_doc(pages)) == [(1, 100.0, 2, 60.0)]


def test_a_boundary_before_the_heading_does_not_close_anything():
    pages = {1: [_line("TABLE OF CONTENTS", 50.0), _line("SUMMARY OF RESULT", 100.0), _line("REASONS", 160.0)]}
    assert summary_of_reasons_spans(make_doc(pages)) == [(1, 100.0, 1, 160.0)]


def test_a_summary_with_no_boundary_runs_to_the_end_of_the_document():
    pages = {1: [_line("SUMMARY OF REASONS", 100.0)], 2: [_line("more prose", 100.0)]}
    assert summary_of_reasons_spans(make_doc(pages)) == [(1, 100.0, 2, float("inf"))]


def test_a_title_case_index_row_is_not_the_heading():
    assert summary_of_reasons_spans(make_doc({1: [_line("Summary of Reasons [1]", 100.0)]})) == []


def test_a_second_heading_inside_an_open_summary_is_not_a_new_span():
    pages = {1: [_line("SUMMARY OF REASONS", 100.0), _line("SUMMARY OF RESULT", 130.0), _line("REASONS", 160.0)]}
    assert summary_of_reasons_spans(make_doc(pages)) == [(1, 100.0, 1, 160.0)]


def test_two_summaries_give_two_spans():
    pages = {1: [_line("SUMMARY OF REASONS", 100.0), _line("REASONS", 160.0)],
             2: [_line("SUMMARY OF REASONS", 100.0), _line("REASONS", 160.0)]}
    assert summary_of_reasons_spans(make_doc(pages)) == [(1, 100.0, 1, 160.0), (2, 100.0, 2, 160.0)]
