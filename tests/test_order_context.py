import pytest

from nzcaseparse.layout import group_lines
from nzcaseparse.metadata.model import Metadata
from nzcaseparse.metadata.order_context import (
    SEPARATOR_LINE, is_reasons_heading, order_page_lines, read_order_context, reasons_heading_follows)
from tests.factories import APPARATUS, BODY, make_doc, word

RULE = "_" * 40


def _w(text, top, x0=113.0, size=BODY, page=1, bold=False):
    return word(text, x0, top, size=size, width=len(text) * 6, bold=bold, page=page)


def _md(court=None):
    md = Metadata()
    if court:
        md.set("court", court)
    return md


# SEPARATOR_LINE


@pytest.mark.parametrize("text, expected", [
    ("_" * 10, True), ("_" * 40, True), ("_" * 9, False), ("_" * 10 + " ", False), (" " + "_" * 10, False),
    ("_" * 10 + "x", False), ("-" * 20, False), ("", False),
])
def test_the_separator_is_a_run_of_ten_or_more_underscores_and_nothing_else(text, expected):
    assert bool(SEPARATOR_LINE.match(text)) is expected


# has_separator


def test_a_drawn_rule_before_the_first_paragraph_marks_the_document_as_having_one():
    doc = make_doc({1: [_w("JUDGMENT OF THE COURT", 40), _w(RULE, 80), _w("[1] The first.", 120)]})
    assert read_order_context(doc, _md()).has_separator


def test_a_rule_after_the_first_paragraph_marker_does_not_count():
    doc = make_doc({1: [_w("JUDGMENT OF THE COURT", 40), _w("[1] The first.", 80), _w(RULE, 120)]})
    assert not read_order_context(doc, _md()).has_separator


def test_a_rule_on_a_later_page_after_the_first_marker_does_not_count():
    doc = make_doc({1: [_w("[1] The first.", 80)], 2: [_w(RULE, 40)]})
    assert not read_order_context(doc, _md()).has_separator


def test_a_rule_on_a_page_before_the_first_marker_counts():
    doc = make_doc({1: [_w(RULE, 40)], 2: [_w("[1] The first.", 80)]})
    assert read_order_context(doc, _md()).has_separator


def test_a_rule_above_the_marker_in_reading_order_counts_even_when_later_on_the_page_in_the_source():
    doc = make_doc({1: [_w("[1] The first.", 120), _w(RULE, 40)]})
    assert read_order_context(doc, _md()).has_separator


def test_a_rule_past_the_fifth_page_is_not_looked_for():
    pages = {n: [_w("text", 40, page=n)] for n in range(1, 6)}
    pages[6] = [_w(RULE, 40)]
    assert not read_order_context(make_doc(pages), _md()).has_separator


def test_a_rule_on_the_fifth_page_counts():
    pages = {n: [_w("text", 40, page=n)] for n in range(1, 5)}
    pages[5] = [_w(RULE, 40)]
    assert read_order_context(make_doc(pages), _md()).has_separator


def test_a_document_with_no_marker_at_all_still_counts_its_rules():
    doc = make_doc({1: [_w(RULE, 40), _w("text", 80)]})
    assert read_order_context(doc, _md()).has_separator


# body_margin


def test_the_body_margin_is_the_leftmost_paragraph_marker_when_there_is_no_rule():
    doc = make_doc({1: [_w("[1] First.", 40, x0=113.0)], 2: [_w("[2] Second.", 40, x0=100.0, page=2)]})
    assert read_order_context(doc, _md()).body_margin == 100.0


def test_the_body_margin_looks_past_the_first_marker():
    doc = make_doc({1: [_w("[1] First.", 40, x0=113.0), _w("[2] Second.", 80, x0=90.0)]})
    assert read_order_context(doc, _md()).body_margin == 90.0


def test_the_body_margin_is_none_with_no_marker():
    doc = make_doc({1: [_w("Introduction", 40)]})
    assert read_order_context(doc, _md()).body_margin is None


def test_the_body_margin_is_none_when_the_document_has_a_rule():
    doc = make_doc({1: [_w(RULE, 40), _w("[1] First.", 80)]})
    assert read_order_context(doc, _md()).body_margin is None


def test_a_marker_past_the_fifth_page_is_not_a_margin():
    pages = {n: [_w("text", 40, page=n)] for n in range(1, 6)}
    pages[6] = [_w("[1] First.", 40, page=6)]
    assert read_order_context(make_doc(pages), _md()).body_margin is None


def test_a_line_that_only_looks_like_a_marker_is_not_one():
    doc = make_doc({1: [_w("[2016] NZSC 18", 40, x0=50.0), _w("[1] First.", 80, x0=113.0)]})
    assert read_order_context(doc, _md()).body_margin == 113.0


# the court


@pytest.mark.parametrize("court, supreme, appeal", [
    ("IN THE SUPREME COURT OF NEW ZEALAND", True, False),
    ("IN THE COURT OF APPEAL OF NEW ZEALAND", False, True),
    ("IN THE HIGH COURT OF NEW ZEALAND", False, False),
    ("in the supreme court of new zealand", True, False),
    ("IN THE SUPREMECOURT OF NEW ZEALAND", True, False),
    ("IN THE COURTOFAPPEAL OF NEW ZEALAND", False, True),
    (None, False, False),
])
def test_the_court_flags(court, supreme, appeal):
    ctx = read_order_context(make_doc({1: [_w("text", 40)]}), _md(court))
    assert (ctx.is_supreme_court, ctx.is_court_of_appeal) == (supreme, appeal)


# order_page_lines


def _page_lines(doc, number=1):
    return order_page_lines(doc, doc.page(number))


def test_blank_lines_are_left_out():
    doc = make_doc({1: [_w("a line", 40), _w("   ", 80)]})
    assert [ln.text for ln in _page_lines(doc)] == ["a line"]


def test_a_page_with_no_footnote_rule_keeps_every_line():
    doc = make_doc({1: [_w("body", 40), _w("small", 300, size=APPARATUS)]})
    assert [ln.text for ln in _page_lines(doc)] == ["body", "small"]


def test_apparatus_sized_lines_under_the_rule_are_dropped():
    doc = make_doc({1: [_w("body", 40), _w("another body", 80), _w("footnote", 300, size=APPARATUS)]})
    doc.pages[0].footnote_rule_top = 280.0
    assert [ln.text for ln in _page_lines(doc)] == ["body", "another body"]


def test_body_sized_lines_under_the_rule_are_kept():
    doc = make_doc({1: [_w("body", 40), _w("order text", 300)]})
    doc.pages[0].footnote_rule_top = 280.0
    assert [ln.text for ln in _page_lines(doc)] == ["body", "order text"]


def test_a_line_just_above_the_rule_is_kept_whatever_its_size():
    doc = make_doc({1: [_w("body", 40), _w("high", 100, size=APPARATUS), _w("above", 278.0, size=APPARATUS)]})
    doc.pages[0].footnote_rule_top = 280.0
    assert [ln.text for ln in _page_lines(doc)] == ["body", "high", "above"]


def test_a_line_within_a_point_of_the_rule_is_dropped_if_small():
    doc = make_doc({1: [_w("body", 40), _w("body two", 60), _w("on rule", 279.0, size=APPARATUS)]})
    doc.pages[0].footnote_rule_top = 280.0
    assert [ln.text for ln in _page_lines(doc)] == ["body", "body two"]


def test_a_line_at_exactly_ninety_five_percent_of_the_body_size_is_kept():
    body = 20.0
    doc = make_doc({1: [_w("body", 40, size=body), _w("body two", 80, size=body),
                        _w("edge", 300, size=body * 0.95)]})
    doc.pages[0].footnote_rule_top = 280.0
    assert "edge" in [ln.text for ln in _page_lines(doc)]


def test_a_line_just_under_ninety_five_percent_of_the_body_size_is_dropped():
    body = 20.0
    doc = make_doc({1: [_w("body", 40, size=body), _w("body two", 80, size=body),
                        _w("edge", 300, size=body * 0.95 - 0.5)]})
    doc.pages[0].footnote_rule_top = 280.0
    assert "edge" not in [ln.text for ln in _page_lines(doc)]


def test_the_body_size_is_the_median_of_the_pages_line_sizes():
    doc = make_doc({1: [_w("small one", 40, size=APPARATUS), _w("body", 80), _w("small two", 300, size=APPARATUS)]})
    doc.pages[0].footnote_rule_top = 280.0
    # the median line size is 10, so 10pt lines are not apparatus
    assert [ln.text for ln in _page_lines(doc)] == ["small one", "body", "small two"]


def test_a_page_whose_every_line_is_blank_gives_nothing():
    doc = make_doc({1: [_w(" ", 40)]})
    doc.pages[0].footnote_rule_top = 280.0
    assert _page_lines(doc) == []


# reasons headings


@pytest.mark.parametrize("text, expected", [
    ("REASONS", True),
    ("REASONS FOR JUDGMENT OF THE COURT", True),
    ("REASONS OF THE COURT", True),
    ("Reasons", True),  # a fixed boundary line is matched in any case
    ("Reasons of the Court", False),
    ("JUDGMENT OF THE COURT", False),
    ("The reasons follow.", False),
    ("TABLE OF CONTENTS", False),
])
def test_a_reasons_heading_is_a_boundary_line_that_opens_with_reasons(text, expected):
    ln = group_lines([_w(text, 40)])[0]
    assert is_reasons_heading(ln) is expected


def _lines(doc, number):
    return [ln for ln in group_lines(doc.page_elements(number)) if ln.text.strip()]


def test_a_reasons_heading_in_the_lines_to_scan_is_found():
    doc = make_doc({1: [_w("A order.", 40), _w("REASONS", 80)]})
    assert reasons_heading_follows(doc, _lines(doc, 1), 1)


def test_a_reasons_heading_on_a_later_page_is_found():
    doc = make_doc({1: [_w("A order.", 40)], 2: [_w("REASONS", 40, page=2)]})
    assert reasons_heading_follows(doc, _lines(doc, 1), 1)


def test_a_reasons_heading_on_an_earlier_page_is_not_found():
    doc = make_doc({1: [_w("REASONS", 40)], 2: [_w("A order.", 40, page=2)]})
    assert not reasons_heading_follows(doc, _lines(doc, 2), 2)


def test_a_reasons_heading_on_the_same_page_is_found_only_among_the_lines_given():
    doc = make_doc({1: [_w("REASONS", 40), _w("A order.", 80)]})
    assert not reasons_heading_follows(doc, _lines(doc, 1)[1:], 1)


def test_a_reasons_heading_past_the_fifth_page_is_not_looked_for():
    pages = {n: [_w("text", 40, page=n)] for n in range(1, 6)}
    pages[6] = [_w("REASONS", 40, page=6)]
    doc = make_doc(pages)
    assert not reasons_heading_follows(doc, _lines(doc, 1), 1)


def test_a_reasons_heading_on_the_fifth_page_is_found():
    pages = {n: [_w("text", 40, page=n)] for n in range(1, 5)}
    pages[5] = [_w("REASONS", 40, page=5)]
    doc = make_doc(pages)
    assert reasons_heading_follows(doc, _lines(doc, 1), 1)


def test_no_reasons_heading_anywhere():
    doc = make_doc({1: [_w("A order.", 40)], 2: [_w("[1] First.", 40, page=2)]})
    assert not reasons_heading_follows(doc, _lines(doc, 1), 1)


def test_a_later_pages_apparatus_lines_are_not_filtered_out():
    doc = make_doc({1: [_w("A order.", 40)], 2: [_w("body", 40, page=2), _w("body", 80, page=2),
                                                  _w("REASONS", 300, size=APPARATUS, page=2)]})
    doc.pages[1].footnote_rule_top = 280.0
    assert reasons_heading_follows(doc, _lines(doc, 1), 1)


def test_a_lower_case_court_of_appeal_line_is_recognised():
    ctx = read_order_context(make_doc({1: [_w("text", 40)]}), _md("in the court of appeal of new zealand"))
    assert ctx.is_court_of_appeal


def test_a_small_line_a_point_and_a_half_above_the_rule_is_kept():
    doc = make_doc({1: [_w("body", 40), _w("body two", 80), _w("near", 278.5, size=APPARATUS)]})
    doc.pages[0].footnote_rule_top = 280.0
    assert "near" in [ln.text for ln in _page_lines(doc)]


def test_a_small_line_that_starts_above_the_rule_but_ends_below_it_is_kept():
    doc = make_doc({1: [_w("body", 40), _w("body two", 80), _w("straddles", 270.0, size=APPARATUS)]})
    doc.pages[0].footnote_rule_top = 280.0
    assert "straddles" in [ln.text for ln in _page_lines(doc)]


def test_a_line_is_as_big_as_its_biggest_span():
    marker = word("1", 100.0, 300.0, size=8.0)
    text = word("order text", 110.0, 300.0, size=BODY, width=60)
    doc = make_doc({1: [_w("body", 40), _w("body two", 80), marker, text]})
    doc.pages[0].footnote_rule_top = 280.0
    assert any("order text" in ln.text for ln in _page_lines(doc))


def test_a_line_whose_first_span_is_big_and_second_small_is_as_big_as_the_first():
    text = word("order text", 100.0, 300.0, size=BODY, width=60)
    marker = word("1", 170.0, 300.0, size=8.0)
    doc = make_doc({1: [_w("body", 40), _w("body two", 80), text, marker]})
    doc.pages[0].footnote_rule_top = 280.0
    assert any("order text" in ln.text for ln in _page_lines(doc))
