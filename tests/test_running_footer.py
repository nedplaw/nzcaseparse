from nzcaseparse.elements import Element
from nzcaseparse.running_footer import running_footer_span_ids
from tests.factories import make_doc, word

FOOT = 760.0  # below 0.93 of a 792pt page


def test_only_the_footer_span_is_returned_not_the_body():
    body = word("body", 100, 100)
    footer = word("PATEL v R SC 45/2009 [5 February 2010]", 100, FOOT, size=10)
    doc = make_doc({1: [body, footer]})
    ids = running_footer_span_ids(doc)
    assert ids == {id(e) for e in doc.elements if e.text.startswith("PATEL")}


def test_a_footnote_citing_a_case_high_on_the_page_is_not_a_footer():
    footnote = word("See Patel v R SC 45/2009 [5 February 2010]", 100, 500, size=10)
    doc = make_doc({1: [word("body", 100, 100), footnote]})
    assert running_footer_span_ids(doc) == set()


def test_a_dated_footer_above_the_footer_band_is_not_taken():
    # 0.85 to 0.88 of the page is searched for a wrapped footer, but a dated end only counts in the band.
    high = word("PATEL v R SC 45/2009 [5 February 2010]", 100, 792 * 0.86, size=10)
    doc = make_doc({1: [word("body", 100, 100), high]})
    assert running_footer_span_ids(doc) == set()


def test_a_first_page_footer_with_a_bare_citation_counts_on_the_last_row():
    footer = word("SHAY v R [2020] NZSC 92", 100, FOOT, size=10)
    doc = make_doc({1: [word("body", 100, 100), footer]})
    assert running_footer_span_ids(doc) == {id(doc.elements[1])}


def test_a_bare_citation_with_no_v_is_not_a_footer():
    footer = word("Shay [2020] NZSC 92", 100, FOOT, size=10)
    doc = make_doc({1: [word("body", 100, 100), footer]})
    assert running_footer_span_ids(doc) == set()


def test_a_bare_citation_above_the_last_row_is_not_a_footer():
    upper = word("SHAY v R [2020] NZSC 92", 100, FOOT, size=10)
    last = word("page", 100, FOOT + 12, size=10)
    doc = make_doc({1: [word("body", 100, 100), upper, last]})
    assert running_footer_span_ids(doc) == set()


def test_a_bare_file_number_footer_counts_on_the_last_row():
    footer = word("DOWN v R SC 48/2011", 100, FOOT, size=10)
    doc = make_doc({1: [word("body", 100, 100), footer]})
    assert running_footer_span_ids(doc) == {id(doc.elements[1])}


def test_a_wrapped_footer_takes_the_line_above_when_it_has_a_v():
    upper = word("A VERY LONG NAME v ANOTHER", 100, FOOT - 11.5, size=10)
    lower = word("NAME SC 45/2009 [5 February 2010]", 100, FOOT, size=10)
    doc = make_doc({1: [word("body", 100, 100), upper, lower]})
    assert running_footer_span_ids(doc) == {id(doc.elements[1]), id(doc.elements[2])}


def test_a_wrapped_footer_takes_a_capitals_line_above_it():
    upper = word("MARINE INDUSTRIES LIMITED", 100, FOOT - 11.5, size=10)
    lower = word("NAME SC 45/2009 [5 February 2010]", 100, FOOT, size=10)
    doc = make_doc({1: [word("body", 100, 100), upper, lower]})
    assert id(doc.elements[1]) in running_footer_span_ids(doc)


def test_a_short_capitals_line_above_is_not_taken():
    upper = word("SHORT", 100, FOOT - 11.5, size=10)
    lower = word("NAME SC 45/2009 [5 February 2010]", 100, FOOT, size=10)
    doc = make_doc({1: [word("body", 100, 100), upper, lower]})
    assert running_footer_span_ids(doc) == {id(doc.elements[2])}


def test_a_line_above_at_another_indent_is_not_taken():
    upper = word("A VERY LONG NAME v ANOTHER", 160, FOOT - 11.5, size=10)
    lower = word("NAME SC 45/2009 [5 February 2010]", 100, FOOT, size=10)
    doc = make_doc({1: [word("body", 100, 100), upper, lower]})
    assert running_footer_span_ids(doc) == {id(doc.elements[2])}


def test_a_line_above_too_far_up_is_not_taken():
    upper = word("A VERY LONG NAME v ANOTHER", 100, FOOT - 40, size=10)
    lower = word("NAME SC 45/2009 [5 February 2010]", 100, FOOT, size=10)
    doc = make_doc({1: [word("body", 100, 100), upper, lower]})
    assert running_footer_span_ids(doc) == {id(doc.elements[2])}


def test_each_page_is_read_on_its_own_height():
    footer = word("PATEL v R SC 45/2009 [5 February 2010]", 100, FOOT, size=10)
    doc = make_doc({1: [word("body", 100, 100)], 2: [word("body", 100, 100), footer]})
    assert running_footer_span_ids(doc) == {id(doc.elements[2])}


def test_a_bare_citation_above_the_footer_band_is_not_a_footer():
    footer = word("SHAY v R [2020] NZSC 92", 100, 792 * 0.9, size=10)
    doc = make_doc({1: [word("body", 100, 100), footer]})
    assert running_footer_span_ids(doc) == set()


def test_a_line_wrapped_five_points_above_is_taken_and_one_overlapping_by_two_points_is_taken():
    for offset in (16.5, 9.5):  # gaps of 5 and -2
        upper = word("A VERY LONG NAME v ANOTHER", 100, FOOT - offset, size=10)
        lower = word("NAME SC 45/2009 [5 February 2010]", 100, FOOT, size=10)
        doc = make_doc({1: [word("body", 100, 100), upper, lower]})
        assert running_footer_span_ids(doc) == {id(doc.elements[1]), id(doc.elements[2])}, offset


def test_a_blank_span_below_a_bare_citation_does_not_stop_it_being_the_last_row():
    footer = word("SHAY v R [2020] NZSC 92", 100, FOOT, size=10)
    blank = word("  ", 100, FOOT + 12, size=10)
    doc = make_doc({1: [word("body", 100, 100), footer, blank]})
    assert running_footer_span_ids(doc) == {id(doc.elements[1])}


def test_two_flat_spans_one_over_the_other_are_both_taken_and_the_search_ends():
    lower = Element(page=1, bbox=(100.0, FOOT, 300.0, FOOT + 2), text="A v B SC 45/2009 [5 February 2010]", size=10)
    twin = Element(page=1, bbox=(100.0, FOOT, 300.0, FOOT + 2), text="C v D", size=10)
    doc = make_doc({1: [lower, twin]})
    assert running_footer_span_ids(doc) == {id(doc.elements[0]), id(doc.elements[1])}
