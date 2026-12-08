"""Edge cases of footnote_markers: the boundaries of each test it makes."""
from dataclasses import replace

from nzcaseparse.calibrate import Thresholds
from nzcaseparse.footnote_markers import (
    anchor_element, _is_lone_marker_row, is_raised, is_unit_exponent, last_word, detect_markers)
from nzcaseparse.layout import Line
from tests.factories import BODY, MARKER, filler_body_words, make_doc, word

THRESHOLDS = Thresholds(body_size=12.0, apparatus_ceiling=11.04, superscript_ceiling=9.0)


def _detect(elements):
    return detect_markers(make_doc({1: elements + filler_body_words()}), THRESHOLDS)


def _sentence(text="the court held", top=200.0):
    return word(text, 100.0, top, width=len(text) * 6)


def _raised(digits, x0, top=198.5):
    return word(digits, x0, top, size=MARKER, superscript=True, width=len(digits) * 4)


def _line_of(*elements):
    return Line(page=1, elements=list(elements))


def test_a_span_is_raised_only_when_its_foot_is_more_than_one_and_a_half_points_above_the_baseline():
    body = word("text", 100.0, 200.0, width=24.0)  # bottom 213.8
    for foot, expected in ((212.2, True), (212.3, False), (212.4, False), (213.8, False)):
        marker = word("3", 130.0, foot - MARKER * 1.15, size=MARKER, width=4.0)
        assert is_raised(marker, _line_of(body, marker)) is expected, foot


def test_the_baseline_is_the_lowest_edge_of_the_other_spans():
    high = word("a", 100.0, 180.0, width=6.0)
    low = word("text", 110.0, 200.0, width=24.0)
    marker = word("3", 140.0, 196.0, size=MARKER, width=4.0)  # bottom 205.2
    assert is_raised(marker, _line_of(high, low, marker)) is True


def test_a_span_alone_on_its_line_is_not_raised():
    marker = word("3", 100.0, 100.0, size=MARKER, width=4.0)
    assert is_raised(marker, _line_of(marker)) is False


def _row(top, size=MARKER):
    return Line(page=1, elements=[word("312", 190.0, top, size=size, width=12.0)])


def test_a_lone_marker_row_sits_under_a_body_line_within_one_pitch():
    above = _line_of(word("text", 100.0, 200.0, width=24.0))  # bottom 213.8, pitch 13.8
    assert _is_lone_marker_row(_row(213.8), 1, [above, _row(213.8)]) is True
    assert _is_lone_marker_row(_row(213.8 + 13.7), 1, [above, _row(213.8 + 13.7)]) is True
    assert _is_lone_marker_row(_row(213.8 + 13.9), 1, [above, _row(213.8 + 13.9)]) is False
    assert _is_lone_marker_row(_row(213.0), 1, [above, _row(213.0)]) is False


def test_the_height_limit_of_a_lone_marker_row_is_eight_tenths_of_the_pitch():
    above = _line_of(word("text", 100.0, 200.0, width=24.0))
    low = _line_of(word("3", 190.0, 214.0, size=9.5, width=12.0))  # height 10.9
    high = _line_of(word("3", 190.0, 214.0, size=9.8, width=12.0))  # height 11.27
    assert _is_lone_marker_row(low, 1, [above, low]) is True
    assert _is_lone_marker_row(high, 1, [above, high]) is False


def test_a_lone_marker_row_is_one_span_under_a_line_of_the_same_page():
    above = _line_of(word("text", 100.0, 200.0, width=24.0))
    two = _line_of(word("3", 190.0, 214.0, size=MARKER, width=4.0), word("4", 200.0, 214.0, size=MARKER, width=4.0))
    assert _is_lone_marker_row(two, 1, [above, two]) is False
    other_page = Line(page=2, elements=[word("3", 190.0, 214.0, size=MARKER, width=4.0)])
    assert _is_lone_marker_row(other_page, 1, [above, other_page]) is False
    assert _is_lone_marker_row(_row(214.0), 0, [_row(214.0)]) is False


def test_the_unit_exponent_test_strips_trailing_space_and_takes_only_two_and_three():
    anchor = word("12 m ", 100.0, 200.0, width=30.0)
    assert is_unit_exponent("2", anchor) is True
    assert is_unit_exponent("3", anchor) is True
    assert is_unit_exponent("4", anchor) is False
    assert is_unit_exponent("2", None) is False


def test_unit_anchors_thousand_and_centimetres():
    for text in ("5 thousand m", "12 cm", "3,500 km", "7 M"):
        assert is_unit_exponent("2", word(text, 100.0, 200.0, width=40.0)) is True, text
    assert is_unit_exponent("2", word("5 million", 100.0, 200.0, width=40.0)) is False


def test_the_anchor_is_the_nearest_earlier_span_with_text():
    first = word("a", 100.0, 200.0, width=6.0)
    blank = word(" ", 110.0, 200.0, width=3.0)
    second = word("b", 120.0, 200.0, width=6.0)
    marker = word("3", 130.0, 198.5, size=MARKER, width=4.0)
    assert anchor_element(_line_of(first, second, marker), 2) is second
    assert anchor_element(_line_of(first, blank, marker), 2) is first
    assert anchor_element(_line_of(marker), 0) is None


def test_the_last_word_of_a_line_is_its_last_span_with_text():
    first = word("a", 100.0, 200.0, width=6.0)
    last = word("b", 120.0, 200.0, width=6.0)
    blank = word(" ", 130.0, 200.0, width=3.0)
    assert last_word(_line_of(first, last, blank)) is last
    assert last_word(_line_of(blank)) is None


def test_a_marker_opening_the_first_body_line_has_no_anchor():
    marker = word("3", 100.0, 198.5, size=MARKER, superscript=True, width=4.0)
    doc = make_doc({1: [marker, word("text", 110.0, 200.0, width=24.0), _sentence("more text", 300.0)]})
    found = detect_markers(doc, THRESHOLDS)
    assert [(m.number, m.anchor_text) for m in found] == [(3, None)]


def test_a_marker_opening_its_line_follows_the_last_span_of_the_line_above():
    above = [word("first", 100.0, 200.0, width=30.0), word("second", 140.0, 200.0, width=36.0)]
    marker = word("5", 100.0, 213.5, size=MARKER, superscript=True, width=4.0)
    rest = word("wrapped text", 110.0, 214.0, width=72.0)
    found = _detect(above + [marker, rest])
    assert [(m.number, m.anchor_text) for m in found] == [(5, "second")]


def test_a_flagged_superscript_is_a_marker_even_when_it_sits_on_the_baseline():
    marker = word("3", 190.0, 204.6, size=MARKER, superscript=True, width=4.0)
    assert [m.number for m in _detect([_sentence(), marker, _sentence("more text", 300.0)])] == [3]


def test_a_body_size_number_flagged_superscript_is_not_a_marker():
    marker = word("3", 190.0, 198.5, size=BODY, superscript=True, width=6.0)
    assert _detect([_sentence(), marker, _sentence("more text", 300.0)]) == []


def test_fused_full_stops_and_closing_quotes_are_allowed_before_the_number():
    for text in (".71", "’71", "”71", ")71", ".123"):
        found = _detect([_sentence(), _raised(text, 190.0), _sentence("x", 300.0)])
        assert [m.number for m in found] == [int(text[1:])], text


def test_a_fused_number_needs_the_superscript_flag_even_on_the_same_row():
    fused = word(".71", 190.0, 199.0, size=MARKER, width=12.0)
    assert _detect([_sentence(), fused, _sentence("more text", 300.0)]) == []


def test_a_bracketed_number_after_a_word_may_have_three_digits():
    assert [m.number for m in _detect([_sentence("see"), _raised("[123]", 140.0), _sentence("x", 300.0)])] == [123]


def test_a_bracketed_number_opening_the_first_line_is_not_a_marker_even_when_raised():
    assert _detect([_raised("[44]", 100.0), _sentence("quoted text", 300.0)]) == []


def test_a_space_around_the_number_does_not_hide_a_unit_exponent():
    assert _detect([_sentence("12 m"), _raised(" 2 ", 190.0), _sentence("x", 300.0)]) == []


def test_a_leading_line_number_needs_the_superscript_flag_and_marker_size():
    plain = [word("121", 100.0, 20.0, size=MARKER, width=12.0)]
    big = [word("121", 100.0, 20.0, size=10.0, superscript=True, width=12.0)]
    assert _detect(plain + [_sentence()]) == []
    assert _detect(big + [_sentence()]) == []


def test_a_following_span_starting_with_a_space_then_a_slash_makes_a_fraction():
    following = word(" /3%", 195.0, 200.0, width=20.0)
    assert _detect([_sentence("33"), _raised("1", 190.0), following, _sentence("x", 300.0)]) == []


def test_the_footnote_rule_keeps_a_quote_above_it_in_the_body():
    quote = word("a quoted line", 100.0, 300.0, size=10.0, width=78.0)
    marker = word("4", 190.0, 296.0, size=MARKER, superscript=True, width=4.0)
    doc = make_doc({1: [_sentence(), quote, marker] + filler_body_words()})
    with_rule = replace(doc, pages=[replace(doc.pages[0], footnote_rule_top=400.0)])
    assert detect_markers(doc, THRESHOLDS) == []
    assert [m.number for m in detect_markers(with_rule, THRESHOLDS)] == [4]
