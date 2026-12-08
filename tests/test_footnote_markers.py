from nzcaseparse.calibrate import Thresholds, calibrate
from nzcaseparse.footnote_markers import detect_markers
from tests.factories import BODY, MARKER, filler_body_words, make_doc, word

THRESHOLDS = Thresholds(body_size=12.0, apparatus_ceiling=11.04, superscript_ceiling=9.0)


def _detect(elements, page_two=None):
    pages = {1: elements + filler_body_words()}
    if page_two is not None:
        pages[2] = page_two
    doc = make_doc(pages)
    return detect_markers(doc, THRESHOLDS)


def _sentence(text="the court held", top=200.0):
    return word(text, 100.0, top, width=len(text) * 6)


def _raised(digits, x0, top=198.5, size=MARKER):
    return word(digits, x0, top, size=size, superscript=True, width=len(digits) * 4)


def test_a_raised_number_after_a_word_is_a_marker_with_its_anchor():
    markers = _detect([_sentence(), _raised("3", 190.0)])
    assert len(markers) == 1
    marker = markers[0]
    assert marker.id == "m1" and marker.number == 3 and marker.page == 1
    assert marker.anchor_text == "the court held" and marker.anchor_bbox[0] == 100.0
    assert marker.marker_bbox[0] == 190.0 and marker.paragraph is None and marker.char_offset is None


def test_ids_run_on_across_pages_in_reading_order():
    markers = _detect([_sentence(), _raised("1", 190.0)], page_two=[_sentence(), _raised("2", 190.0)])
    assert [(m.id, m.number, m.page) for m in markers] == [("m1", 1, 1), ("m2", 2, 2)]


def test_a_number_at_body_size_in_the_line_is_not_a_marker():
    assert _detect([_sentence(), word("3", 190.0, 200.0, size=BODY)]) == []


def test_a_marker_sized_number_that_is_not_raised_is_not_a_marker():
    assert _detect([_sentence(), word("3", 190.0, 204.6, size=MARKER)]) == []


def test_a_number_not_flagged_superscript_but_clearly_above_the_baseline_is_a_marker():
    markers = _detect([_sentence(), word("3", 190.0, 199.0, size=MARKER)])
    assert [m.number for m in markers] == [3]


def test_zero_is_a_subscript_and_never_a_marker():
    assert _detect([_sentence(), _raised("0", 190.0)]) == []


def test_a_four_digit_year_is_not_a_marker_but_other_four_digit_numbers_are():
    assert _detect([_sentence(), _raised("2015", 190.0)]) == []
    assert [m.number for m in _detect([_sentence(), _raised("1234", 190.0)])] == [1234]


def test_a_raised_number_with_a_full_stop_fused_to_it_is_a_marker():
    markers = _detect([_sentence(), _raised(".71", 190.0)])
    assert [m.number for m in markers] == [71]


def test_a_fused_number_only_counts_when_the_span_is_flagged_superscript():
    fused = word(".71", 190.0, 192.0, size=MARKER, width=12.0)
    assert _detect([_sentence(), fused]) == []


def test_a_bracketed_raised_number_after_a_word_is_a_marker():
    markers = _detect([_sentence("document:"), _raised("[59]", 160.0)])
    assert [m.number for m in markers] == [59]


def test_a_bracketed_number_opening_its_line_is_not_a_marker():
    assert _detect([_raised("[44]", 100.0)]) == []


def test_a_squared_unit_is_not_a_marker():
    for anchor in ("a farm of 12 m", "about 3,500.5 km", "$73 per M", "(m", "$/m", "5 million m", "m"):
        assert _detect([_sentence(anchor), _raised("2", 190.0)]) == [], anchor
        assert _detect([_sentence(anchor), _raised("3", 190.0)]) == [], anchor


def test_other_numbers_after_a_unit_letter_are_markers():
    assert [m.number for m in _detect([_sentence("a farm of 12 m"), _raised("4", 190.0)])] == [4]


def test_a_two_after_a_word_ending_in_m_is_a_marker():
    assert [m.number for m in _detect([_sentence("the system"), _raised("2", 190.0)])] == [2]


def test_a_fraction_numerator_or_denominator_is_not_a_marker():
    assert _detect([_sentence("33"), _raised("1", 190.0), word("/3%", 195.0, 200.0, width=20.0)]) == []
    assert _detect([_sentence("33 1/"), _raised("3", 190.0)]) == []
    assert _detect([_sentence("33 1⁄"), _raised("3", 190.0)]) == []


def test_a_marker_opening_its_line_follows_the_last_word_of_the_line_above():
    first = word("a sentence that wraps", 100.0, 200.0, width=126.0)
    second = _raised("5", 100.0, top=214.0)
    second_text = word("onto the next", 110.0, 214.0, width=78.0)
    markers = _detect([first, second_text, second])
    assert [m.number for m in markers] == [5]
    assert markers[0].anchor_text == "a sentence that wraps"


def test_a_lone_marker_sized_number_on_its_own_row_under_a_body_line_is_a_marker():
    lone = word("312", 190.0, 200.0 + 13.8 + 1.0, size=MARKER, width=12.0)
    assert [m.number for m in _detect([_sentence(), lone, _sentence("more text", 260.0)])] == [312]


def test_a_lone_number_row_far_below_the_line_above_is_not_a_marker():
    far = word("312", 190.0, 200.0 + 13.8 + 20.0, size=MARKER, width=12.0)
    assert _detect([_sentence(), far, _sentence("more text", 260.0)]) == []


def test_a_lone_number_row_as_tall_as_the_line_above_is_not_a_marker():
    tall = word("312", 190.0, 200.0 + 13.8, size=BODY, width=12.0)
    assert _detect([_sentence(), tall, _sentence("more text", 260.0)]) == []


def test_a_leading_line_of_only_raised_numbers_is_markers_with_no_anchor():
    leading = [word("121", 100.0, 20.0, size=MARKER, superscript=True, width=12.0),
               word("122", 130.0, 20.0, size=MARKER, superscript=True, width=12.0)]
    markers = _detect(leading + [_sentence()])
    assert [(m.number, m.anchor_bbox, m.anchor_text) for m in markers] == [(121, None, None), (122, None, None)]


def test_a_leading_line_with_other_text_gives_no_markers():
    leading = [word("121", 100.0, 20.0, size=MARKER, superscript=True, width=12.0),
               word("words", 130.0, 20.0, size=MARKER, width=30.0)]
    assert _detect(leading + [_sentence()]) == []


def test_calibrated_thresholds_work_on_a_real_document_shape():
    doc = make_doc({1: [_sentence(), _raised("3", 190.0)] + filler_body_words(30)})
    assert [m.number for m in detect_markers(doc, calibrate(doc))] == [3]
