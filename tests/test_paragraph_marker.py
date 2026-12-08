from nzcaseparse.calibrate import Thresholds
from nzcaseparse.elements import Element
from nzcaseparse.layout import Line
from nzcaseparse.paragraphs.paragraph_marker import (
    marker_gap_anomalous, opens_paragraph, paragraph_marker_match)
from nzcaseparse.paragraphs.records import Paragraph
from tests.factories import word

TH = Thresholds(body_size=12.0, apparatus_ceiling=11.04, superscript_ceiling=9.0)
MARGIN = 100.0


def _line(text, top, x0=MARGIN, page=1, size=12.0):
    return Line(page=page, elements=[word(text, x0, top, size=size, page=page, width=300.0)])


def _para(number):
    return Paragraph(number=number, pages=[], boxes=[], text="")


def _opens(lines, index=None, current=None, margin=MARGIN):
    index = len(lines) - 1 if index is None else index
    match = paragraph_marker_match(lines[index].text, current is not None)
    return opens_paragraph(lines, index, match, current, TH, margin)


# the usual shape: two prose lines 14 apart, then a marker line after a paragraph gap (14 * 2 = 28)
def _after_gap(text, current_number="4", gap=28.0, **kw):
    lines = [_line("prose one", 100), _line("prose two", 114), _line(text, 114 + gap, **kw)]
    return lines, _para(current_number)


# ── paragraph_marker_match ──

def test_a_marker_opens_the_line():
    assert paragraph_marker_match("[47] The appeal", True).group(1) == "47"


def test_a_year_in_brackets_is_not_a_marker():
    assert paragraph_marker_match("[2016] NZCA 18", True) is None


def test_a_judge_led_one_is_a_marker_only_before_a_paragraph_is_open():
    text = "TIPPING J. [1] This appeal concerns"
    assert paragraph_marker_match(text, False).group(1) == "1"
    assert paragraph_marker_match(text, True) is None


def test_a_judge_led_marker_needs_prose_after_it():
    assert paragraph_marker_match("Elias CJ [1]", False) is None
    assert paragraph_marker_match("Elias CJ [1] ", False) is None


def test_a_judge_led_marker_must_be_number_one_with_a_judge_suffix():
    assert paragraph_marker_match("TIPPING J. [2] This appeal", False) is None
    assert paragraph_marker_match("TIPPING. [1] This appeal", False) is None
    assert paragraph_marker_match("Chief Justice Elias P [1] This", False) is not None
    assert paragraph_marker_match("ELIAS CJ [1] The appeal", False) is not None
    assert paragraph_marker_match("Tipping J [1] The appeal", False) is not None
    assert paragraph_marker_match("A B C D J [1] This", False) is None


# ── marker_gap_anomalous ──

def test_the_first_two_lines_are_trusted():
    lines = [_line("a", 100), _line("[1] b", 114)]
    assert marker_gap_anomalous(lines, 0) and marker_gap_anomalous(lines, 1)


def test_a_paragraph_sized_gap_is_anomalous():
    lines = [_line("a", 100), _line("b", 114), _line("[5] c", 114 + 26)]
    assert marker_gap_anomalous(lines, 2)


def test_a_line_wrap_gap_is_not_anomalous():
    lines = [_line("a", 100), _line("b", 114), _line("[5] c", 128)]
    assert not marker_gap_anomalous(lines, 2)


def test_a_gap_of_exactly_one_point_eight_pitches_is_not_anomalous():
    lines = [_line("a", 100), _line("b", 110), _line("[5] c", 128)]
    assert not marker_gap_anomalous(lines, 2)
    lines = [_line("a", 100), _line("b", 110), _line("[5] c", 128.5)]
    assert marker_gap_anomalous(lines, 2)


def test_a_page_change_in_the_two_lines_above_is_trusted():
    assert marker_gap_anomalous([_line("a", 100), _line("b", 114), _line("[5] c", 128, page=2)], 2)
    assert marker_gap_anomalous([_line("a", 100), _line("b", 114, page=2), _line("[5] c", 128, page=2)], 2)


def test_an_unmeasurable_pitch_is_trusted():
    assert marker_gap_anomalous([_line("a", 114), _line("b", 114), _line("[5] c", 120)], 2)
    assert marker_gap_anomalous([_line("a", 114), _line("b", 114), _line("[5] c", 114)], 2)
    assert marker_gap_anomalous([_line("a", 130), _line("b", 100), _line("[5] c", 40)], 2)


def test_the_pitch_is_measured_between_tops_not_bottoms():
    tall = Line(page=1, elements=[word("b", MARGIN, 120, size=24.0)])
    lines = [_line("a", 100), tall, _line("[5] c", 160)]
    assert marker_gap_anomalous(lines, 2)


def test_the_pitch_is_top_to_top_between_the_two_lines_before():
    lines = [_line("a", 100), _line("b", 120), _line("[5] c", 140)]
    assert not marker_gap_anomalous(lines, 2)
    lines = [_line("a", 100), _line("b", 120), _line("[5] c", 157)]
    assert marker_gap_anomalous(lines, 2)


# ── opens_paragraph: the ordinary cases ──

def test_the_next_number_opens_a_paragraph():
    lines, current = _after_gap("[5] Next")
    assert _opens(lines, current=current)


def test_the_first_paragraph_opens_with_no_paragraph_open():
    lines = [_line("front", 100), _line("matter", 114), _line("[1] First", 128)]
    assert _opens(lines)


def test_a_marker_set_at_apparatus_size_is_not_a_paragraph():
    lines, current = _after_gap("[9] Quoted", size=11.0)
    assert not _opens(lines, current=current)


def test_a_marker_at_exactly_the_apparatus_ceiling_is_not_a_paragraph():
    lines, current = _after_gap("[9] Quoted", size=11.04)
    assert not _opens(lines, current=current)
    lines, current = _after_gap("[9] Quoted", size=11.05)
    assert _opens(lines, current=current)


def test_a_number_that_does_not_exceed_the_open_paragraph_after_a_gap_is_a_restart():
    lines, current = _after_gap("[3] Restart", current_number="8")
    assert _opens(lines, current=current)


def test_a_number_that_does_not_exceed_the_open_paragraph_at_line_pitch_is_a_reference():
    lines, current = _after_gap("[3] above.", current_number="8", gap=14.0)
    assert not _opens(lines, current=current)


def test_an_equal_number_counts_as_not_exceeding():
    lines = [_line("prose one", 100), _line("prose two.", 114), _line("[8] Same", 128)]
    assert not _opens(lines, current=_para("8"))


# ── opens_paragraph: before any paragraph ──

def test_before_a_paragraph_opens_a_number_other_than_one_needs_a_gap():
    lines = [_line("a", 100), _line("b", 114), _line("[113], [115]).", 128)]
    assert not _opens(lines)
    lines = [_line("a", 100), _line("b", 114), _line("[113] Prose", 142)]
    assert _opens(lines)


def test_before_a_paragraph_opens_number_one_is_always_trusted():
    lines = [_line("a", 100), _line("b", 114), _line("[1] Prose", 128)]
    assert _opens(lines)


# ── opens_paragraph: text after the marker ──

def test_text_after_the_marker_that_continues_a_sentence_makes_it_a_reference():
    for tail in ("above.", ", suggested", ". The", "; and", ": and", ") and", "] and", "- and", "– and"):
        lines, current = _after_gap("[5]" + (" " if tail[0].isalpha() else "") + tail, current_number="3", gap=28.0)
        assert not _opens(lines, current=current), tail


def test_lower_case_text_after_the_next_number_is_still_a_reference():
    lines, current = _after_gap("[5] above.", current_number="4")
    assert not _opens(lines, current=current)


def test_punctuation_after_the_next_number_is_not_enough_on_its_own():
    lines, current = _after_gap("[5] .Prose", current_number="4")
    assert _opens(lines, current=current)


def test_capital_text_after_a_number_that_jumps_ahead_is_a_paragraph():
    lines, current = _after_gap("[9] Capital", current_number="4")
    assert _opens(lines, current=current)


def test_punctuation_after_a_number_that_jumps_ahead_is_a_reference():
    lines, current = _after_gap("[9], suggested", current_number="4")
    assert not _opens(lines, current=current)


def test_nothing_after_the_marker_does_not_make_a_reference():
    lines, current = _after_gap("[5]", current_number="4")
    assert _opens(lines, current=current)


# ── opens_paragraph: a wrapped cross-reference ──

def test_a_number_that_jumps_ahead_at_line_pitch_after_unfinished_text_is_a_reference():
    lines = [_line("prose", 100), _line("in the reasons given in [58]-", 114), _line("[74] I conclude", 128)]
    assert not _opens(lines, current=_para("4"))


def test_the_same_jump_after_a_finished_sentence_is_a_paragraph():
    for ending in (".", "?", "!", ":", ";", "”", '"', ")", "]"):
        lines = [_line("prose", 100), _line("ends" + ending, 114), _line("[74] Capital", 128)]
        assert _opens(lines, current=_para("4")), ending


def test_the_same_jump_after_a_paragraph_gap_is_a_paragraph():
    lines = [_line("prose", 100), _line("in [58]-", 114), _line("[74] Capital", 142)]
    assert _opens(lines, current=_para("4"))


def test_the_next_number_at_line_pitch_after_unfinished_text_is_a_paragraph():
    lines = [_line("prose", 100), _line("unfinished", 114), _line("[5] Capital", 128)]
    assert _opens(lines, current=_para("4"))


def test_a_marker_on_the_first_line_has_no_line_above_to_test():
    assert _opens([_line("[9] Capital", 100)], current=_para("4"))


# ── opens_paragraph: a number printed as a span of its own ──

def _own_span(gap, x0=MARGIN):
    number = word("[3]", x0, 128, width=20.0)
    text = word("Misnumbered", x0 + 20.0 + gap, 128, width=100.0)
    return Line(page=1, elements=[number, text])


def _own_span_lines(gap, x0=MARGIN):
    return [_line("a", 100), _line("b", 114), _own_span(gap, x0)]


def test_a_repeated_number_set_as_a_span_of_its_own_at_the_margin_opens_a_paragraph():
    assert _opens(_own_span_lines(8.0), current=_para("8"))


def test_a_number_span_with_a_narrow_gap_is_a_reference():
    assert not _opens(_own_span_lines(7.9), current=_para("8"))


def test_a_number_span_off_the_margin_is_a_reference():
    assert not _opens(_own_span_lines(8.0, x0=MARGIN + 3.1), current=_para("8"))
    assert _opens(_own_span_lines(8.0, x0=MARGIN + 3.0), current=_para("8"))


def test_a_lone_number_on_its_own_line_is_not_a_number_span():
    lines = [_line("a", 100), _line("b", 114), _line("[3]", 128)]
    assert not _opens(lines, current=_para("8"))


def test_a_single_span_line_is_not_a_number_span():
    lines, current = _after_gap("[3] Restart", current_number="8", gap=14.0)
    assert not _opens(lines, current=current)


def test_the_first_span_must_be_only_the_number():
    number = word("[3] and", MARGIN, 128, width=40.0)
    text = word("Misnumbered", MARGIN + 60.0, 128, width=100.0)
    lines = [_line("a", 100), _line("b", 114), Line(page=1, elements=[number, text])]
    assert not _opens(lines, current=_para("8"))


# ── opens_paragraph: a quotation's own numbers ──

def test_a_number_indented_into_a_quotation_is_not_a_paragraph():
    lines, current = _after_gap("[5] Quoted", current_number="4", x0=MARGIN + 20.1, size=11.3)
    assert not _opens(lines, current=current)


def test_an_indent_of_exactly_the_tolerance_is_not_a_quotation():
    lines, current = _after_gap("[9] Prose", current_number="4", x0=MARGIN + 20.0)
    assert _opens(lines, current=current)
    lines, current = _after_gap("[9] Prose", current_number="4", x0=MARGIN + 20.1)
    assert not _opens(lines, current=current)


def test_a_number_left_of_the_margin_is_not_a_quotation():
    lines, current = _after_gap("[9] Prose", current_number="4", x0=MARGIN - 40.0)
    assert _opens(lines, current=current, margin=MARGIN)


def test_an_indented_number_before_any_paragraph_is_not_tested_as_a_quotation():
    lines = [_line("a", 100), _line("b", 114), _line("[1] Prose", 142, x0=MARGIN + 30.0)]
    assert _opens(lines)


def test_a_next_number_at_body_size_when_body_size_is_exact_in_binary():
    th = Thresholds(body_size=20.0, apparatus_ceiling=15.0, superscript_ceiling=12.0)
    lines, current = _after_gap("[5] Set in", current_number="4", x0=MARGIN + 30.0, size=19.0)
    match = paragraph_marker_match(lines[-1].text, True)
    assert opens_paragraph(lines, 2, match, current, th, MARGIN)
    lines, current = _after_gap("[5] Quoted", current_number="4", x0=MARGIN + 30.0, size=18.9)
    match = paragraph_marker_match(lines[-1].text, True)
    assert not opens_paragraph(lines, 2, match, current, th, MARGIN)


def test_the_next_number_at_body_size_is_a_paragraph_even_when_indented():
    lines, current = _after_gap("[5] Set in", current_number="4", x0=MARGIN + 30.0, size=11.4)
    assert _opens(lines, current=current)


def test_the_next_number_just_under_body_size_when_indented_is_a_quotation():
    lines, current = _after_gap("[5] Quoted", current_number="4", x0=MARGIN + 30.0, size=11.39)
    assert not _opens(lines, current=current)


def test_an_indented_number_that_is_not_the_next_is_a_quotation_even_at_body_size():
    lines, current = _after_gap("[9] Quoted", current_number="4", x0=MARGIN + 30.0)
    assert not _opens(lines, current=current)


def test_a_span_with_no_size_counts_as_zero():
    sizeless = Line(page=1, elements=[Element(page=1, bbox=(MARGIN, 128, 200.0, 140.0), text="[5] Next", size=None)])
    assert not _opens([_line("a", 100), _line("b", 114), sizeless], current=_para("4"))


def test_the_margin_is_the_callers():
    lines, current = _after_gap("[9] Prose", current_number="4", x0=MARGIN + 30.0)
    assert _opens(lines, current=current, margin=MARGIN + 30.0)


# ── opens_paragraph: a page set a point smaller ──

def test_the_next_number_on_a_page_set_small_is_still_a_paragraph():
    lines, current = _after_gap("[5] Next", current_number="4", size=10.8)
    assert _opens(lines, current=current)


def test_a_small_page_number_must_be_the_next_one():
    lines, current = _after_gap("[6] Next", current_number="4", size=10.8)
    assert not _opens(lines, current=current)


def test_a_small_page_number_must_be_near_body_size():
    lines, current = _after_gap("[5] Next", current_number="4", size=10.79)
    assert not _opens(lines, current=current)
    lines, current = _after_gap("[5] Next", current_number="4", size=10.8)
    assert _opens(lines, current=current)


def test_a_small_page_number_must_be_at_the_body_margin():
    lines, current = _after_gap("[5] Next", current_number="4", size=10.8, x0=MARGIN + 3.1)
    assert not _opens(lines, current=current)
    lines, current = _after_gap("[5] Next", current_number="4", size=10.8, x0=MARGIN + 3.0)
    assert _opens(lines, current=current)


def test_a_small_page_number_needs_a_paragraph_open():
    lines = [_line("a", 100), _line("b", 114), _line("[1] Next", 142, size=10.8)]
    assert not _opens(lines)
