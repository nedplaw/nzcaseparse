import pytest

from nzcaseparse.verify.geometry import TOLERANCE, centre_in, has_text_layer, provenance_boxes, spans_in, tokens
from tests.factories import make_doc, word


def test_tokens_split_on_punctuation_and_fold_ligatures():
    assert tokens("air-\nconditioning, [47] ﬁnal Kós") == ["air", "conditioning", "47", "final", "kós"]


def test_tokens_are_lower_case():
    assert tokens("The COURT") == ["the", "court"]


def test_an_underscore_is_not_part_of_a_token():
    assert tokens("a_b ____") == ["a", "b"]


def test_text_with_no_letters_or_digits_has_no_tokens():
    assert tokens("... -- []") == []


def test_centre_in_uses_span_centre_and_tolerance():
    e = word("hello", 100, 100)  # bbox 100..130 x 100..113.8
    assert centre_in(e, 1, [100, 100, 130, 114])
    assert centre_in(e, 1, [116.5, 100, 130, 114])  # centre x=115 is 1.5 pt outside: still in
    assert not centre_in(e, 1, [117, 100, 130, 114])
    assert not centre_in(e, 2, [100, 100, 130, 114])


def test_the_tolerance_is_one_and_a_half_points():
    assert TOLERANCE == 1.5


@pytest.mark.parametrize("box, inside", [
    ([116.5, 0, 200, 200], True), ([116.6, 0, 200, 200], False),      # right of the centre (x 115)
    ([0, 0, 113.5, 200], True), ([0, 0, 113.4, 200], False),          # left of the centre
    ([0, 108.3, 200, 200], True), ([0, 108.6, 200, 200], False),      # box starts below the centre (y 106.9)
    ([0, 0, 200, 105.5], True), ([0, 0, 200, 105.2], False),          # box ends above the centre
])
def test_each_side_of_the_box_gets_the_tolerance(box, inside):
    assert centre_in(word("hello", 100, 100), 1, box) is inside


def test_a_different_tolerance_can_be_given():
    e = word("hello", 100, 100)
    assert not centre_in(e, 1, [117, 100, 130, 114])
    assert centre_in(e, 1, [117, 100, 130, 114], tolerance=3.0)


def test_spans_in_keeps_engine_order():
    doc = make_doc({1: [word("b", 100, 200), word("a", 100, 100)]})
    assert [e.text for e in spans_in(doc, [(1, [0, 0, 600, 800])])] == ["b", "a"]


def test_spans_in_takes_a_span_inside_any_of_the_boxes_and_no_other():
    doc = make_doc({1: [word("a", 10, 10), word("b", 300, 300), word("c", 500, 500)]})
    assert [e.text for e in spans_in(doc, [(1, [0, 0, 50, 50]), (1, [290, 290, 340, 340])])] == ["a", "b"]


def test_spans_in_with_no_boxes_is_empty():
    assert spans_in(make_doc({1: [word("a", 10, 10)]}), []) == []


def test_spans_in_reads_the_page_of_the_box():
    doc = make_doc({1: [word("a", 10, 10)], 2: [word("b", 10, 10)]})
    assert [e.text for e in spans_in(doc, [(2, [0, 0, 50, 50])])] == ["b"]


def test_provenance_boxes_prefers_multi_box_list():
    assert provenance_boxes({"page": 1, "bbox": [1, 2, 3, 4]}) == [(1, [1, 2, 3, 4])]
    assert provenance_boxes({"page": 1, "bbox": [1, 2, 3, 4],
                             "boxes": [{"page": 1, "bbox": [1, 2, 3, 4]}, {"page": 2, "bbox": [5, 6, 7, 8]}]}) \
        == [(1, [1, 2, 3, 4]), (2, [5, 6, 7, 8])]


def test_provenance_boxes_with_an_empty_box_list_falls_back_to_the_first_box():
    assert provenance_boxes({"page": 3, "bbox": [1, 2, 3, 4], "boxes": []}) == [(3, [1, 2, 3, 4])]


def test_provenance_boxes_copies_the_box():
    entry = {"page": 1, "bbox": (1, 2, 3, 4)}
    assert provenance_boxes(entry)[0][1] == [1, 2, 3, 4]
    assert isinstance(provenance_boxes(entry)[0][1], list)


def test_has_text_layer():
    assert has_text_layer(make_doc({1: [word("x", 1, 1)]}))
    assert not has_text_layer(make_doc({1: [word("____", 1, 1)]}))


def test_a_document_with_no_spans_has_no_text_layer():
    assert not has_text_layer(make_doc({1: []}))


def test_one_span_of_text_among_blank_ones_is_a_text_layer():
    assert has_text_layer(make_doc({1: [word("--", 1, 1), word("a1", 1, 1)]}))


def test_provenance_boxes_copies_each_box_of_a_multi_box_entry():
    entry = {"page": 1, "bbox": (1, 2, 3, 4), "boxes": [{"page": 2, "bbox": (5, 6, 7, 8)}]}
    assert provenance_boxes(entry) == [(2, [5, 6, 7, 8])]
    assert isinstance(provenance_boxes(entry)[0][1], list)
