from nzcaseparse.layout import Line
from nzcaseparse.paragraphs.heading_shape import (
    body_margin, heading_length_ok, heading_shape, heading_style,
    is_real_heading, line_in_banner, line_in_summary_of_reasons)
from tests.factories import word


def _line(*words, page=1):
    return Line(page=page, elements=list(words))


def _text_line(text, x0=100.0, top=100.0, page=1, **style):
    return _line(word(text, x0, top, page=page, **style), page=page)


# ── body_margin ──

def test_body_margin_is_the_leftmost_paragraph_opening_line():
    lines = [_text_line("[1] First", x0=113.4), _text_line("[2] Second", x0=120.0), _text_line("prose", x0=90.0)]
    assert body_margin(lines) == 113.4


def test_body_margin_falls_back_to_the_leftmost_line_without_a_paragraph_marker():
    assert body_margin([_text_line("a", x0=140.0), _text_line("b", x0=100.0)]) == 100.0


def test_body_margin_of_no_lines_is_zero():
    assert body_margin([]) == 0.0


# ── heading_style ──

def test_all_bold_line_is_bold():
    assert heading_style(_line(word("Back", 100, 100, bold=True), word("ground", 130, 100, bold=True))) == "bold"


def test_all_italic_line_is_italic():
    assert heading_style(_text_line("Climate change", italic=True)) == "italic"


def test_bold_italic_line_reads_as_bold():
    assert heading_style(_text_line("Both", bold=True, italic=True)) == "bold"


def test_mixed_line_has_no_style():
    assert heading_style(_line(word("see", 100, 100), word("Case", 130, 100, italic=True))) is None


def test_plain_line_has_no_style():
    assert heading_style(_text_line("plain")) is None


def test_line_without_elements_has_no_style():
    assert heading_style(Line(page=1, elements=[])) is None


def test_bold_italic_combo_next_to_plain_italic_is_not_uniform():
    line = _line(word("[REDACTED]", 100, 100, bold=True, italic=True), word("evidence", 190, 100, italic=True))
    assert heading_style(line) == "italic"


# ── heading_length_ok ──

def test_short_unterminated_line_is_ok():
    assert heading_length_ok(_text_line("Background"))


def test_empty_line_is_not_ok():
    assert not heading_length_ok(_text_line("   "))


def test_paragraph_marker_line_is_not_ok():
    assert not heading_length_ok(_text_line("[12] Background"))


def test_underscore_rule_is_not_ok():
    assert not heading_length_ok(_text_line("_" * 30))


def test_short_underscore_run_is_ok():
    assert heading_length_ok(_text_line("_" * 9))


def test_line_ending_in_full_stop_or_exclamation_is_not_ok():
    assert not heading_length_ok(_text_line("It ended."))
    assert not heading_length_ok(_text_line("It ended!"))


def test_line_ending_in_question_mark_is_ok():
    assert heading_length_ok(_text_line("Was it adequate?"))


def test_full_stop_mid_line_is_ok():
    assert heading_length_ok(_text_line("s. 5 target"))


def test_length_limit_is_inclusive():
    assert heading_length_ok(_text_line("a" * 100))
    assert not heading_length_ok(_text_line("a" * (101)))


def test_length_is_of_the_stripped_text():
    assert heading_length_ok(_text_line("  " + "a" * 100 + "  "))


# ── heading_shape ──

def test_shape_is_the_style_of_a_short_line():
    assert heading_shape(_text_line("Background", bold=True)) == "bold"


def test_shape_needs_the_length_gate():
    assert heading_shape(_text_line("Done.", bold=True)) is None


def test_shape_needs_a_style():
    assert heading_shape(_text_line("Background")) is None


# ── is_real_heading ──

def test_heading_at_the_margin_is_real():
    assert is_real_heading(_text_line("x", x0=113.4), 113.4)


def test_heading_at_the_tolerance_is_real_and_past_it_is_not():
    assert is_real_heading(_text_line("x", x0=113.4 + 25.0), 113.4)
    assert not is_real_heading(_text_line("x", x0=113.4 + 25.0 + 0.1), 113.4)


def test_heading_left_of_the_margin_is_real():
    assert is_real_heading(_text_line("x", x0=50.0), 113.4)


def test_quote_block_indent_is_not_real():
    assert not is_real_heading(_text_line("x", x0=148.8), 113.4)


# ── line_in_banner ──

BANNER = (2, (100.0, 200.0, 400.0, 260.0))


def test_no_banner_is_never_a_hit():
    assert not line_in_banner(_text_line("x", top=210.0, page=2), None)


def test_line_inside_the_banner_is_a_hit():
    assert line_in_banner(_text_line("x", top=230.0, page=2), BANNER)


def test_line_on_another_page_is_not_a_hit():
    assert not line_in_banner(_text_line("x", top=230.0, page=3), BANNER)


def test_line_starting_at_the_banner_bottom_is_not_a_hit():
    assert not line_in_banner(_text_line("x", top=260.0, page=2), BANNER)
    assert line_in_banner(_text_line("x", top=259.9, page=2), BANNER)


def test_line_ending_a_point_above_the_banner_top_is_a_hit_only_within_the_point():
    assert line_in_banner(_text_line("x", top=199.5, page=2), BANNER)
    assert not line_in_banner(_text_line("x", top=199.0, page=2), BANNER)


# ── line_in_summary_of_reasons ──

SUMMARY = [(3, 400.0, 4, 120.0)]


def test_no_summary_is_never_a_hit():
    assert not line_in_summary_of_reasons(_text_line("x", top=450.0, page=3), None)
    assert not line_in_summary_of_reasons(_text_line("x", top=450.0, page=3), [])


def test_line_after_the_start_on_the_first_page_is_a_hit():
    assert line_in_summary_of_reasons(_text_line("x", top=450.0, page=3), SUMMARY)


def test_line_at_the_start_is_a_hit_and_before_it_is_not():
    assert line_in_summary_of_reasons(_text_line("x", top=400.0, page=3), SUMMARY)
    assert not line_in_summary_of_reasons(_text_line("x", top=399.9, page=3), SUMMARY)


def test_line_on_a_page_between_is_a_hit():
    assert line_in_summary_of_reasons(_text_line("x", top=10.0, page=4), SUMMARY)


def test_line_at_the_end_is_not_a_hit():
    assert line_in_summary_of_reasons(_text_line("x", top=119.9, page=4), SUMMARY)
    assert not line_in_summary_of_reasons(_text_line("x", top=120.0, page=4), SUMMARY)


def test_line_after_the_end_page_is_not_a_hit():
    assert not line_in_summary_of_reasons(_text_line("x", top=450.0, page=5), SUMMARY)


def test_any_of_several_spans_counts():
    spans = [(1, 0.0, 1, 50.0), (6, 100.0, 6, 200.0)]
    assert line_in_summary_of_reasons(_text_line("x", top=150.0, page=6), spans)
