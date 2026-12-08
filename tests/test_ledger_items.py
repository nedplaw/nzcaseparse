from __future__ import annotations

from nzcaseparse.verify.ledger_items import Item, box_area, collect_items, resolve_owner, round_box, value_boxes


def _result(**over):
    base = {"footnote_markers": [], "paragraphs": [], "headings": [], "footnotes": [], "appendices": [],
            "metadata": {}}
    base.update(over)
    return base


def _para(number, **over):
    return {"number": number, "text": "t", "boxes": [{"page": 1, "bbox": [0, 0, 10, 10]}], **over}


def test_round_box_and_area():
    assert round_box([1.234, 2.0, 3.456, 4.0]) == [1.23, 2.0, 3.46, 4.0]
    assert box_area([0, 0, 4, 5]) == 20
    assert box_area([4, 0, 0, 5]) == 0 and box_area([0, 5, 4, 0]) == 0  # an inverted box has no area


def test_markers_without_a_box_are_skipped():
    items = collect_items(_result(footnote_markers=[{"id": "m1", "page": 2, "marker_bbox": [1, 2, 3, 4]},
                                                    {"id": "m2", "page": 2, "marker_bbox": None}]))
    assert [(i.key, i.kind, i.boxes) for i in items] == [("marker m1", "marker", [(2, [1, 2, 3, 4])])]


def test_paragraph_leading_token_is_printed_number_else_number():
    items = collect_items(_result(paragraphs=[_para("7"), _para("8", printed_number="3"), _para("9", synthetic=True),
                                              _para("10", printed_number="")]))
    assert [i.leading_token for i in items] == ["7", "3", None, "10"]


def test_footnote_leading_token_is_its_number_as_text():
    items = collect_items(_result(footnotes=[{"number": 12, "text": "x", "boxes": [{"page": 1, "bbox": [0, 0, 1, 1]}]}]))
    assert items[0].key == "footnote 12" and items[0].leading_token == "12"


def test_heading_owns_its_box_and_text():
    items = collect_items(_result(headings=[{"page": 3, "bbox": [1, 1, 2, 2], "text": "Intro"}]))
    assert items[0].key == "heading on page 3" and items[0].text == "Intro" and items[0].boxes == [(3, [1, 1, 2, 2])]


def test_preamble_blocks_are_numbered_from_one():
    block = {"text": "p", "boxes": [{"page": 1, "bbox": [0, 0, 1, 1]}]}
    assert [i.key for i in collect_items(_result(preamble=[block, block]))] == ["preamble 1", "preamble 2"]


def test_numbered_appendix_owns_nothing_and_unnumbered_owns_title_and_text():
    boxes = [{"page": 5, "bbox": [0, 0, 9, 9]}]
    items = collect_items(_result(appendices=[
        {"numbered": True, "title": "Appendix A", "text": "x", "boxes": boxes},
        {"numbered": False, "title": "Appendix B", "text": "body words", "boxes": boxes}]))
    assert [(i.key, i.text) for i in items] == [("appendix 2", "Appendix B body words")]


def test_item_order_is_markers_body_then_metadata():
    items = collect_items(_result(
        footnote_markers=[{"id": "m1", "page": 1, "marker_bbox": [0, 0, 1, 1]}],
        paragraphs=[_para("1")], headings=[{"page": 1, "bbox": [0, 0, 1, 1], "text": "H"}],
        metadata={"court": "X", "provenance": {"court": {"page": 1, "bbox": [0, 0, 1, 1]}}}))
    assert [i.kind for i in items] == ["marker", "body", "body", "metadata"]


def test_metadata_uses_provenance_boxes_and_boxes_inside_values():
    md = {"court": "X", "unverified": ["a"], "provenance": {"court": {"page": 1, "bbox": [0, 0, 5, 5]},
                                                              "gone": {"page": 2, "bbox": [1, 1, 2, 2]}},
          "table_of_contents": [{"page": 3, "bbox": [0, 0, 1, 1]}], "empty": []}
    items = collect_items(_result(metadata=md))
    keys = {i.key: i.boxes for i in items}
    assert keys["metadata court"] == [(1, [0, 0, 5, 5])]
    assert keys["metadata table_of_contents"] == [(3, [0, 0, 1, 1])]
    assert keys["metadata gone"] == [(2, [1, 1, 2, 2])]  # provenance with no value still claims its box
    assert "metadata empty" not in keys and "metadata unverified" not in keys and "metadata provenance" not in keys


def test_value_boxes_walks_nested_values_and_ignores_malformed_boxes():
    value = {"page": 1, "bbox": [0, 0, 1, 1], "inner": [{"page": 2, "bbox": (2, 2, 3, 3)}, {"page": "x", "bbox": [1, 2, 3, 4]},
                                                        {"page": 3, "bbox": [1, 2, 3]}]}
    assert value_boxes(value) == [(1, [0, 0, 1, 1]), (2, [2, 2, 3, 3])]
    assert value_boxes("text") == [] and value_boxes(None) == []


def _items(*kinds):
    return [Item(f"i{n}", kind, []) for n, kind in enumerate(kinds)]


def test_no_hits_means_no_owner():
    assert resolve_owner({}, _items("body")) == (None, False)


def test_marker_wins_over_everything_and_lowest_index_among_markers():
    items = _items("body", "marker", "marker")
    assert resolve_owner({0: 1.0, 1: 500.0, 2: 400.0}, items) == (1, False)


def test_tightest_box_owns_the_span():
    assert resolve_owner({0: 500.0, 1: 20.0}, _items("body", "body")) == (1, False)


def test_equal_boxes_of_two_body_items_are_claimed_twice():
    assert resolve_owner({0: 20.0, 1: 20.0}, _items("body", "body")) == (0, True)


def test_body_item_beats_a_metadata_field_of_equal_area_but_claims_twice():
    assert resolve_owner({0: 20.0, 1: 20.0}, _items("metadata", "body")) == (1, True)


def test_two_metadata_fields_of_equal_area_are_not_claimed_twice():
    assert resolve_owner({0: 20.0, 1: 20.0}, _items("metadata", "metadata")) == (0, False)


def test_areas_within_the_slack_tie():
    assert resolve_owner({0: 20.0, 1: 20.0000005}, _items("body", "body")) == (0, True)
    assert resolve_owner({0: 20.0, 1: 20.001}, _items("body", "body")) == (0, False)
