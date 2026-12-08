from nzcaseparse.elements import Element
from nzcaseparse.text import dehyphenate, join_spans

BODY = 12.0


def span(text, x0, x1, top=100.0, size=BODY, space_before=None, space_after=None, page=1):
    return Element(page=page, bbox=(x0, top, x1, top + size * 1.15), text=text, size=size,
                   space_before=space_before, space_after=space_after)


# -- join_spans: spacing ----------------------------------------------------

def test_touching_spans_join_without_a_space():
    spans = [span("Given ", 113.4, 145.7), span("Lopas", 147.6, 177.0), span(", Miller J", 177.1, 224.5)]
    assert join_spans(spans) == "Given Lopas, Miller J"


def test_a_span_that_opens_a_bracket_joins_the_next_span_directly():
    spans = [span("[", 134.7, 138.0), span("Reekie ", 138.0, 167.2), span("(CA)].", 167.2, 198.5)]
    assert join_spans(spans) == "[Reekie (CA)]."


def test_a_real_gap_between_spans_becomes_a_space():
    assert join_spans([span("decision", 100.0, 140.0), span("in", 143.0, 152.0)]) == "decision in"


def test_a_space_the_extractor_stripped_is_restored_even_when_the_spans_touch():
    first = span("the Court of Appeal in", 113.4, 300.0, space_after=True)
    second = span("R v M", 300.0, 330.0)
    assert join_spans([first, second]) == "the Court of Appeal in R v M"


def test_space_before_on_the_second_span_also_counts():
    first = span("[2]", 113.4, 128.0)
    second = span("On 26 February", 128.0, 200.0, space_before=True)
    assert join_spans([first, second]) == "[2] On 26 February"


def test_whitespace_already_in_the_text_is_not_doubled():
    assert join_spans([span("in ", 100.0, 112.0, space_after=True), span("R", 112.0, 120.0)]) == "in R"


def test_a_single_span_is_returned_as_is():
    assert join_spans([span("alone", 100.0, 140.0)]) == "alone"


def test_no_spans_join_to_an_empty_string():
    assert join_spans([]) == ""


# -- join_spans: line breaks ------------------------------------------------

def test_a_span_on_a_lower_line_starts_a_new_line():
    spans = [span("first line", 100.0, 160.0, top=100.0), span("second line", 100.0, 170.0, top=114.0)]
    assert join_spans(spans) == "first line\nsecond line"


def test_a_span_on_a_new_page_starts_a_new_line():
    spans = [span("end of page", 100.0, 170.0, page=1), span("start of next", 100.0, 180.0, page=2)]
    assert join_spans(spans) == "end of page\nstart of next"


def test_a_wrapped_line_that_starts_to_the_right_still_starts_a_new_line():
    # Its vertical centre sits below the first line's box, so it is a new row.
    spans = [span("Heading first", 100.0, 160.0, top=100.0), span("second row", 200.0, 260.0, top=114.0)]
    assert join_spans(spans) == "Heading first\nsecond row"


def test_a_span_that_jumps_back_left_on_the_same_row_starts_a_new_line():
    spans = [span("right-hand column", 300.0, 380.0), span("left-hand column", 100.0, 180.0)]
    assert join_spans(spans) == "right-hand column\nleft-hand column"


def test_a_raised_marker_stays_on_its_own_row():
    marker = Element(page=1, bbox=(160.0, 99.0, 164.0, 107.0), text="1", size=8.0, superscript=True)
    spans = [span("text", 100.0, 160.0), marker]
    assert join_spans(spans) == "text1"


# -- dehyphenate -----------------------------------------------------------

def test_a_hyphen_at_a_line_end_is_kept_and_the_line_break_removed():
    assert dehyphenate("the air-\nconditioning") == "the air-conditioning"


def test_a_number_range_split_at_the_hyphen_is_rejoined():
    assert dehyphenate("paras 239-\n241") == "paras 239-241"


def test_spaces_after_the_hyphen_are_removed_too():
    assert dehyphenate("self-  \n  defence") == "self-defence"


def test_a_hyphen_mid_line_is_untouched():
    assert dehyphenate("Attorney-General v X") == "Attorney-General v X"


def test_a_line_break_with_no_hyphen_is_untouched():
    assert dehyphenate("one\ntwo") == "one\ntwo"
