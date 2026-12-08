import pytest

from nzcaseparse.calibrate import FOOTNOTE_SIZE_RATIO, SUPERSCRIPT_SIZE_RATIO, calibrate, modal_body_size
from nzcaseparse.elements import Element
from tests.factories import make_doc, word


# -- modal_body_size --------------------------------------------------------

def test_the_most_common_size_is_the_body_size():
    assert modal_body_size([12.0] * 10 + [10.0] * 3 + [8.0] * 2) == 12.0


def test_no_sizes_gives_zero():
    assert modal_body_size([]) == 0.0


def test_zero_sizes_are_ignored():
    assert modal_body_size([0] * 10 + [12.0] * 2) == 12.0


def test_sizes_are_grouped_to_one_decimal_place():
    assert modal_body_size([12.04, 11.96, 12.0, 10.0]) == 12.0


def test_block_quotes_that_outnumber_the_body_do_not_become_the_body_size():
    # 114 spans at 11pt (quotes) against 79 at 12pt (prose): 79 is over 30% of 114.
    assert modal_body_size([11.0] * 114 + [12.0] * 79) == 12.0


def test_a_larger_size_under_30_percent_of_the_commonest_is_not_body():
    assert modal_body_size([10.0] * 100 + [12.0] * 29) == 10.0
    assert modal_body_size([10.0] * 100 + [12.0] * 30) == 12.0


# -- calibrate --------------------------------------------------------------

def test_thresholds_are_fixed_ratios_of_the_body_size():
    doc = make_doc({1: [word(f"w{i}", 100 + i * 30, 100) for i in range(10)]})
    th = calibrate(doc)
    assert th.body_size == 12.0
    assert th.apparatus_ceiling == pytest.approx(12.0 * FOOTNOTE_SIZE_RATIO)
    assert th.superscript_ceiling == pytest.approx(12.0 * SUPERSCRIPT_SIZE_RATIO)


def test_the_ratios_give_11_04_and_9_for_twelve_point_body():
    th = calibrate(make_doc({1: [word("w", 100, 100)]}))
    assert (round(th.apparatus_ceiling, 2), round(th.superscript_ceiling, 2)) == (11.04, 9.0)


def test_a_document_in_another_body_size_scales_its_thresholds():
    doc = make_doc({1: [word(f"w{i}", 100 + i * 30, 100, size=10.0) for i in range(10)]})
    th = calibrate(doc)
    assert th.body_size == 10.0
    assert th.apparatus_ceiling == pytest.approx(9.2)


def test_spans_with_no_size_are_ignored():
    doc = make_doc({1: [word("a", 100, 100), Element(page=1, bbox=(0, 0, 1, 1), text="x", size=None)]})
    assert calibrate(doc).body_size == 12.0
