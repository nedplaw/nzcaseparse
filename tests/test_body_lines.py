from dataclasses import replace

from nzcaseparse.body_lines import body_lines
from nzcaseparse.calibrate import Thresholds
from nzcaseparse.layout import Line
from tests.factories import BODY, MARKER, make_doc, word

THRESHOLDS = Thresholds(body_size=12.0, apparatus_ceiling=11.04, superscript_ceiling=9.0)


def _texts(elements, reclaimed=None):
    doc = make_doc({1: elements})
    return [line.text for line in body_lines(doc, THRESHOLDS, reclaimed)]


def _sentence(text="the court held", top=200.0, x0=100.0):
    return word(text, x0, top, width=len(text) * 6)


def _marker(digits, x0, top=198.5, superscript=True):
    return word(digits, x0, top, size=MARKER, superscript=superscript, width=len(digits) * 4)


def test_lines_come_out_in_reading_order_one_per_row():
    assert _texts([_sentence("second", top=300.0), _sentence("first", top=200.0)]) == ["first", "second"]


def test_a_raised_footnote_number_is_cut_out_of_the_text():
    assert _texts([_sentence(), _marker("3", 190.0), _sentence("and so on", x0=196.0)]) == ["the court held and so on"]


def test_a_marker_sized_digit_sitting_on_the_baseline_is_text():
    # "CO" then a subscript "2": same foot as the line, no superscript flag
    elements = [_sentence("emits CO"), word("2", 148.0, 204.6, size=MARKER, width=4.0)]
    assert _texts(elements) == ["emits CO2"]


def test_a_raised_two_after_a_bare_unit_is_text():
    assert "2" in _texts([_sentence("an area of 481m"), _marker("2", 160.0)])[0]


def test_a_bracketed_number_that_opens_its_line_is_text():
    elements = [_marker("[7]", 100.0, superscript=False), word("Next sentence", 125.0, 200.0, width=80.0)]
    assert _texts(elements) == ["[7] Next sentence"]


def test_a_bracketed_marker_after_a_word_is_cut_out():
    assert _texts([_sentence("document:"), _marker("[59]", 150.0)]) == ["document:"]


def test_a_marker_alone_on_its_line_leaves_no_line():
    above, below = _sentence("above", top=200.0), _sentence("below", top=400.0)  # else it is leading or trailing
    assert _texts([above, _marker("[5]", 100.0, top=300.0, superscript=False), below]) == ["above", "below"]


def test_punctuation_fused_to_a_raised_number_keeps_the_punctuation():
    assert _texts([_sentence("it ended"), _marker(".71", 148.0)]) == ["it ended."]


def test_a_number_at_body_size_is_not_a_marker():
    assert _texts([_sentence("in the year"), word("1989", 170.0, 200.0, size=BODY, width=24.0)]) == ["in the year 1989"]


def test_a_lone_page_number_is_dropped():
    assert _texts([_sentence(), word("12", 300.0, 400.0, width=12.0)]) == ["the court held"]


def test_a_lone_number_that_leads_a_heading_on_its_row_is_kept():
    elements = [word("6", 100.0, 300.0, width=6.0), word("Interpretation", 115.0, 300.0, width=70.0)]
    assert _texts(elements) == ["6 Interpretation"]


def test_a_lone_number_indented_from_the_text_margin_is_a_section_number_and_kept():
    elements = [_sentence("a long enough line of ordinary prose", top=200.0),
                word("32", 140.0, 300.0, width=12.0)]
    assert _texts(elements) == ["a long enough line of ordinary prose", "32"]


def test_a_lone_number_at_the_margin_is_dropped():
    elements = [_sentence("a long enough line of ordinary prose", top=200.0), word("32", 100.0, 300.0, width=12.0)]
    assert _texts(elements) == ["a long enough line of ordinary prose"]


def test_a_year_in_italic_or_bold_is_the_tail_of_a_heading_and_kept():
    assert _texts([word("1908", 100.0, 300.0, italic=True, width=24.0)]) == ["1908"]
    assert _texts([word("1908", 100.0, 300.0, bold=True, width=24.0)]) == ["1908"]
    assert _texts([word("1908", 100.0, 300.0, width=24.0)]) == []


def test_text_under_the_footnote_rule_is_not_body_even_at_body_size():
    footnote = word("1 Footnote text", 100.0, 700.0, size=10.0, width=80.0)
    carried = word("carried over onto the page", 100.0, 720.0, width=150.0)
    doc = make_doc({1: [_sentence(), footnote, carried]})
    assert len(body_lines(doc, THRESHOLDS)) == 3  # with no rule, body-size text under the footnote keeps it all body
    doc.pages[0].footnote_rule_top = 690.0
    assert [line.text for line in body_lines(doc, THRESHOLDS)] == ["the court held"]


def test_the_running_footer_is_not_body_even_at_body_size():
    footer = word("PATEL v R SC 45/2009 [5 February 2010]", 100.0, 750.0, size=BODY, width=200.0)
    doc = make_doc({1: [_sentence(), footer]})
    assert [line.text for line in body_lines(doc, THRESHOLDS)] == ["the court held"]


def test_reclaimed_lines_join_their_page_in_reading_order():
    doc = make_doc({1: [_sentence("first", top=200.0), _sentence("third", top=400.0)]})
    reclaimed = {1: [Line(page=1, elements=[_sentence("second", top=300.0)])]}
    assert [line.text for line in body_lines(doc, THRESHOLDS, reclaimed)] == ["first", "second", "third"]


def test_a_split_pinpoint_row_is_merged_back_into_its_heading():
    heading = word("Background of the appeal", 100.0, 300.0, width=140.0)
    pinpoint = word("[12]", 480.0, 304.0, width=24.0)
    lines = body_lines(make_doc({1: [heading, pinpoint]}), THRESHOLDS)
    assert [line.text for line in lines] == ["Background of the appeal [12]"]


def test_the_input_elements_are_not_modified():
    fused = _marker(".71", 160.0)
    original = replace(fused)
    body_lines(make_doc({1: [_sentence("it ended"), fused]}), THRESHOLDS)
    assert fused == original


def test_a_digit_raised_by_more_than_the_tolerance_without_a_flag_is_a_marker():
    marker = word("3", 148.0, 201.1, size=MARKER, width=4.0)  # foot 3.5pt above the line's
    assert _texts([_sentence("it ended"), marker, _sentence("and then", x0=152.0)]) == ["it ended and then"]


def test_a_raised_digit_is_judged_against_the_lowest_foot_of_the_line():
    small_high = word("x", 140.0, 200.0, size=6.0, width=4.0)  # a short span whose foot is high
    marker = word("3", 148.0, 202.0, size=MARKER, width=4.0)  # foot 211.2: 2.6pt above the 213.8 baseline
    assert _texts([_sentence("it ended"), small_high, marker]) == ["it endedx"]


def test_a_flagged_superscript_digit_is_a_marker_even_on_the_baseline():
    marker = word("3", 148.0, 204.6, size=MARKER, superscript=True, width=4.0)
    assert _texts([_sentence("it ended"), marker]) == ["it ended"]


def test_a_marker_opening_its_line_is_not_read_against_the_last_span_for_a_unit():
    marker = word("2", 100.0, 198.5, size=MARKER, superscript=True, width=4.0)
    assert _texts([marker, word("10 km", 106.0, 200.0, width=30.0)]) == ["10 km"]


def test_a_marker_sized_digit_at_exactly_the_ceiling_is_a_marker():
    marker = word("3", 148.0, 198.5, size=9.0, superscript=True, width=4.0)
    assert _texts([_sentence("it ended"), marker]) == ["it ended"]


def test_a_digit_of_unknown_size_is_text():
    unsized = replace(word("3", 148.0, 198.5, superscript=True, width=4.0), size=None)
    assert _texts([_sentence("it ended"), unsized]) == ["it ended3"]


def test_a_fused_marker_needs_the_superscript_flag():
    assert _texts([_sentence("it ended"), _marker(".71", 148.0, superscript=False)]) == ["it ended.71"]


def test_a_fused_marker_needs_marker_size():
    big = word(".71", 148.0, 198.5, size=BODY, superscript=True, width=14.0)
    assert _texts([_sentence("it ended"), big]) == ["it ended.71"]


def test_a_fused_marker_of_unknown_size_is_left_alone():
    unsized = replace(word(".71", 148.0, 198.5, superscript=True, width=14.0), size=None)
    assert _texts([_sentence("it ended"), unsized]) == ["it ended.71"]


def test_a_gap_between_the_punctuation_and_its_number_is_cut_with_the_number():
    assert _texts([_sentence("it ended"), _marker(". 71", 148.0)]) == ["it ended."]


def test_a_bracketed_marker_needs_the_whole_span_to_be_the_number():
    assert _texts([_sentence("document:"), _marker("[59]a", 150.0)]) == ["document:[59]a"]


def test_a_lone_number_a_little_in_from_the_margin_is_still_a_page_number():
    elements = [_sentence("a long enough line of ordinary prose"), word("32", 110.0, 300.0, width=12.0)]
    assert _texts(elements) == ["a long enough line of ordinary prose"]


def test_a_lone_number_exactly_25pt_in_from_the_margin_is_a_section_number():
    elements = [_sentence("a long enough line of ordinary prose"), word("32", 125.0, 300.0, width=12.0)]
    assert _texts(elements)[-1] == "32"


def test_the_margin_is_the_leftmost_long_line():
    elements = [_sentence("a long enough line of ordinary prose", top=200.0),
                _sentence("another long enough line of prose", top=250.0, x0=200.0),
                word("32", 150.0, 300.0, width=12.0)]
    assert _texts(elements)[-1] == "32"


def test_a_short_line_is_not_the_margin():
    elements = [_sentence("short", top=200.0), word("32", 300.0, 300.0, width=12.0)]
    assert _texts(elements) == ["short"]


def test_a_section_number_leading_its_row_is_kept_whatever_the_margin():
    number = word("6", 100.0, 300.0, width=6.0)
    heading = word("Interpretation", 140.0, 303.5, width=70.0)  # a different line: tops over 2.5pt apart
    assert _texts([number, heading]) == ["6", "Interpretation"]


def test_a_number_that_is_not_a_year_is_not_kept_for_being_italic_with_extra_digits():
    assert _texts([word("19088", 100.0, 300.0, italic=True, width=30.0)]) == []


def _column_rows():
    rows = []
    for i in range(3):
        top = 100.0 + 20 * i
        rows += [word("quoted text on the line", 100.0, top, width=140.0), word("10", 400.0, top, width=12.0)]
    return rows


def test_a_column_of_numbers_is_cut_from_the_lines_it_ends():
    assert _texts(_column_rows()) == ["quoted text on the line"] * 3


def test_a_number_in_a_documents_column_is_not_kept_as_a_section_number():
    elements = _column_rows() + [word("a long enough line of ordinary prose", 100.0, 300.0, width=200.0),
                                 word("32", 140.0, 400.0, width=12.0)]
    assert _texts(elements)[-1] == "a long enough line of ordinary prose"
