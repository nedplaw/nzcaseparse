from nzcaseparse.footnote_markers import Marker
from nzcaseparse.paragraphs.records import Paragraph
from nzcaseparse.paragraphs.renumber import renumber_repeated_block


def _paragraphs(*numbers):
    return [Paragraph(number=str(n), pages=[], boxes=[], text="") for n in numbers]


def _numbers(paragraphs):
    return [p.number for p in paragraphs]


def test_a_repeated_block_and_what_follows_are_renumbered():
    paragraphs = _paragraphs(8, 9, 10, 9, 10, 11, 12)
    records = renumber_repeated_block(paragraphs, [])
    assert _numbers(paragraphs) == ["8", "9", "10", "11", "12", "13", "14"]
    assert [p.printed_number for p in paragraphs] == [None, None, None, "9", "10", "11", "12"]
    assert records == [{"printed": [9, 10], "renumbered": [11, 12], "after": 4}]


def test_a_straight_run_is_untouched():
    paragraphs = _paragraphs(1, 2, 3, 4)
    assert renumber_repeated_block(paragraphs, []) == []
    assert _numbers(paragraphs) == ["1", "2", "3", "4"]
    assert all(p.printed_number is None for p in paragraphs)


def test_a_jump_forward_is_left_for_the_sequence_check():
    paragraphs = _paragraphs(1, 2, 5, 6)
    assert renumber_repeated_block(paragraphs, []) == []
    assert _numbers(paragraphs) == ["1", "2", "5", "6"]


def test_a_restart_that_does_not_repeat_the_block_before_it_is_left_alone():
    paragraphs = _paragraphs(1, 2, 3, 1, 2, 3)
    assert renumber_repeated_block(paragraphs, [])
    paragraphs = _paragraphs(1, 2, 3, 4, 2, 3, 7)
    assert renumber_repeated_block(paragraphs, []) == []
    assert _numbers(paragraphs) == ["1", "2", "3", "4", "2", "3", "7"]


def test_a_number_seen_once_before_that_drops_back_but_does_not_end_the_earlier_block_is_left_alone():
    paragraphs = _paragraphs(5, 6, 7, 6)
    assert renumber_repeated_block(paragraphs, []) == []
    assert _numbers(paragraphs) == ["5", "6", "7", "6"]


def test_the_renumbered_run_stops_at_a_jump():
    paragraphs = _paragraphs(1, 2, 3, 2, 3, 4, 9)
    records = renumber_repeated_block(paragraphs, [])
    assert _numbers(paragraphs) == ["1", "2", "3", "4", "5", "6", "9"]
    assert records[0]["after"] == 3


def test_non_numeric_paragraph_numbers_are_not_touched():
    paragraphs = _paragraphs(1, 2, 3, 2, 3)
    paragraphs[1].number = "2A"
    assert renumber_repeated_block(paragraphs, []) == []
    assert _numbers(paragraphs) == ["1", "2A", "3", "2", "3"]


def test_markers_follow_their_paragraph_to_its_new_number():
    paragraphs = _paragraphs(1, 2, 1, 2)
    paragraphs[2].marker_ids = ["m1"]
    paragraphs[0].marker_ids = ["m0"]
    moved = Marker(id="m1", number=1, page=1, marker_bbox=(0, 0, 1, 1), anchor_bbox=None, paragraph="1")
    stayed = Marker(id="m0", number=1, page=1, marker_bbox=(0, 0, 1, 1), anchor_bbox=None, paragraph="1")
    renumber_repeated_block(paragraphs, [moved, stayed])
    assert moved.paragraph == "3" and stayed.paragraph == "1"


def test_empty_and_single_paragraph_lists_give_nothing():
    assert renumber_repeated_block([], []) == []
    assert renumber_repeated_block(_paragraphs(4), []) == []


def test_two_separate_repeated_blocks_are_each_recorded():
    paragraphs = _paragraphs(1, 2, 1, 2, 3, 4, 3, 4)
    records = renumber_repeated_block(paragraphs, [])
    assert len(records) == 2
    # the second block's offset is read from the printed number before it (4), not the renumbered one (6)
    assert _numbers(paragraphs) == ["1", "2", "3", "4", "5", "6", "5", "6"]


def test_a_block_that_repeats_the_one_straight_after_the_first_number_is_found():
    paragraphs = _paragraphs(5, 5, 6)
    assert renumber_repeated_block(paragraphs, [])
    assert _numbers(paragraphs) == ["5", "6", "7"]


def test_a_restart_that_never_appeared_before_is_left_alone():
    paragraphs = _paragraphs(5, 6, 7, 3, 4)
    assert renumber_repeated_block(paragraphs, []) == []
    assert _numbers(paragraphs) == ["5", "6", "7", "3", "4"]


def test_a_block_whose_numbers_do_not_rise_is_not_a_repeat():
    paragraphs = _paragraphs(2, 1, 2, 1)
    assert renumber_repeated_block(paragraphs, []) == []


def test_the_latest_earlier_copy_of_the_number_is_the_one_compared():
    paragraphs = _paragraphs(5, 6, 5, 6, 5, 6)
    renumber_repeated_block(paragraphs, [])
    assert _numbers(paragraphs) == ["5", "6", "7", "8", "7", "8"]


def test_a_block_repeated_more_than_once_does_not_run_past_the_block_before_it():
    paragraphs = _paragraphs(1, 2, 1, 2, 1, 2)
    records = renumber_repeated_block(paragraphs, [])
    assert [r["printed"] for r in records] == [[1, 2], [1, 2]]


def test_a_marker_on_the_last_renumbered_paragraph_moves_too():
    paragraphs = _paragraphs(1, 2, 1, 2)
    paragraphs[3].marker_ids = ["m1"]
    marker = Marker(id="m1", number=1, page=1, marker_bbox=(0, 0, 1, 1), anchor_bbox=None, paragraph="2")
    renumber_repeated_block(paragraphs, [marker])
    assert marker.paragraph == "4"


def test_a_marker_before_the_repeated_block_is_not_touched():
    paragraphs = _paragraphs(1, 2, 1, 2)
    paragraphs[0].marker_ids = ["m1"]
    marker = Marker(id="m1", number=1, page=1, marker_bbox=(0, 0, 1, 1), anchor_bbox=None, paragraph="elsewhere")
    renumber_repeated_block(paragraphs, [marker])
    assert marker.paragraph == "elsewhere"


def test_the_renumbering_stops_at_a_jump_straight_after_the_block():
    paragraphs = _paragraphs(8, 9, 10, 9, 10, 20)
    renumber_repeated_block(paragraphs, [])
    assert _numbers(paragraphs) == ["8", "9", "10", "11", "12", "20"]


def test_numbers_inside_the_repeated_block_need_not_be_consecutive():
    paragraphs = _paragraphs(1, 3, 5, 3, 5, 6)
    records = renumber_repeated_block(paragraphs, [])
    assert _numbers(paragraphs) == ["1", "3", "5", "6", "8", "9"]
    assert records[0]["after"] == 3
