from nzcaseparse.style_runs import bold_runs_json, italic_runs_json
from tests.factories import word


def _it(text, x0, top, page=1, size=12.0, **kw):
    return word(text, x0, top, size=size, italic=True, page=page, width=len(text) * 6, **kw)


def _plain(text, x0, top, page=1):
    return word(text, x0, top, page=page, width=len(text) * 6)


def test_no_elements_give_no_runs():
    assert italic_runs_json([], "text") == []


def test_no_italic_elements_give_no_runs():
    assert italic_runs_json([_plain("plain", 100, 100)], "plain") == []


def test_an_italic_element_is_located_in_the_final_text_with_its_box():
    runs = italic_runs_json([_plain("see", 100, 100), _it("Smith", 130, 100)], "see Smith")
    assert runs == [{"start": 4, "end": 9, "text": "Smith", "boxes": [{"page": 1, "bbox": (130, 100, 160, 113.8)}]}]


def test_consecutive_italic_elements_merge_into_one_run_with_the_gap_as_a_space():
    elements = [_it("Attorney-General", 100, 100), _it("v", 200, 100), _it("Smith", 215, 100)]
    runs = italic_runs_json(elements, "see Attorney-General v Smith here")
    assert [r["text"] for r in runs] == ["Attorney-General v Smith"]
    assert runs[0]["boxes"] == [{"page": 1, "bbox": (100, 100, 245, 113.8)}]


def test_a_plain_element_between_two_italic_ones_splits_the_run():
    runs = italic_runs_json([_it("A", 100, 100), _plain("and", 120, 100), _it("B", 150, 100)], "A and B")
    assert [(r["start"], r["text"]) for r in runs] == [(0, "A"), (6, "B")]


def test_a_run_over_two_printed_lines_has_one_box_per_line():
    elements = [_it("Smith", 100, 100), _it("v Jones", 100, 114)]
    (run,) = italic_runs_json(elements, "Smith v Jones")
    assert [b["bbox"][1] for b in run["boxes"]] == [100, 114] and run["text"] == "Smith v Jones"


def test_a_run_over_two_pages_has_a_box_on_each_page():
    elements = [_it("Smith", 100, 700, page=1), _it("v Jones", 100, 100, page=2)]
    (run,) = italic_runs_json(elements, "Smith v Jones")
    assert [b["page"] for b in run["boxes"]] == [1, 2]


def test_boxes_are_rounded_to_two_places():
    (run,) = italic_runs_json([_it("Smith", 100.123456, 100.987654)], "Smith")
    assert run["boxes"][0]["bbox"][0] == 100.12 and run["boxes"][0]["bbox"][1] == 100.99


def test_a_box_is_a_tuple_so_it_matches_a_fields_own_boxes():
    (run,) = italic_runs_json([_it("Smith", 100, 100)], "Smith")
    assert isinstance(run["boxes"][0]["bbox"], tuple)


def test_a_hyphen_at_a_line_end_is_dehyphenated_so_the_run_is_found():
    elements = [_it("Attorney-", 100, 100), _it("General", 100, 114)]
    (run,) = italic_runs_json(elements, "see Attorney-General here")
    assert run["text"] == "Attorney-General" and run["start"] == 4


def test_a_double_space_inside_a_run_is_collapsed_so_the_run_is_found():
    (run,) = italic_runs_json([_it("Protect  Aotea", 100, 100)], "see Protect Aotea here")
    assert run["text"] == "Protect Aotea" and run["start"] == 4


def test_a_case_cited_twice_finds_each_occurrence_in_turn():
    elements = [_it("Smith", 100, 100), _plain("and", 140, 100), _it("Smith", 170, 100)]
    runs = italic_runs_json(elements, "Smith and Smith")
    assert [(r["start"], r["end"]) for r in runs] == [(0, 5), (10, 15)]


def test_a_run_that_is_not_in_the_final_text_keeps_its_text_and_boxes_with_no_offsets():
    (run,) = italic_runs_json([_it("Missing", 100, 100)], "something else")
    assert run == {"text": "Missing", "boxes": [{"page": 1, "bbox": (100, 100, 142, 113.8)}]}


def test_a_run_not_found_does_not_move_the_search_start():
    elements = [_it("A", 100, 100), _plain("x", 120, 100), _it("Missing", 140, 100), _plain("y", 200, 100),
                _it("B", 220, 100)]
    runs = italic_runs_json(elements, "A x y B")
    assert [r.get("start") for r in runs] == [0, None, 6]


def test_the_search_starts_after_the_end_of_the_last_run_found():
    elements = [_it("ab", 100, 100), _it("b", 120, 100)]
    runs = italic_runs_json([elements[0], _plain("c", 112, 100), elements[1]], "ab c b")
    assert [(r["start"], r["end"]) for r in runs] == [(0, 2), (5, 6)]


def test_elements_are_read_in_the_order_given():
    runs = italic_runs_json([_it("B", 200, 100), _it("A", 100, 100)], "B A")
    assert len(runs) == 1 and runs[0]["text"] == "B A"


def test_bold_runs_are_found_the_same_way():
    elements = [word("ORDER", 100, 100, bold=True, width=30), _plain("text", 140, 100)]
    assert bold_runs_json(elements, "ORDER text") == [
        {"start": 0, "end": 5, "text": "ORDER", "boxes": [{"page": 1, "bbox": (100, 100, 130, 113.8)}]}]


def test_italic_elements_are_not_bold_runs_and_the_other_way_round():
    assert bold_runs_json([_it("Smith", 100, 100)], "Smith") == []
    assert italic_runs_json([word("ORDER", 100, 100, bold=True, width=30)], "ORDER") == []


def test_a_bold_italic_element_is_a_run_of_each_kind():
    element = word("Smith", 100, 100, bold=True, italic=True, width=30)
    assert len(italic_runs_json([element], "Smith")) == 1 and len(bold_runs_json([element], "Smith")) == 1


def test_an_abbreviated_italic_font_name_counts():
    from dataclasses import replace
    element = replace(_it("Smith", 100, 100), font="TimesNewRomanPS-BoldItal")
    assert len(italic_runs_json([element], "Smith")) == 1


def test_a_run_that_starts_right_where_the_last_ended_is_found():
    runs = italic_runs_json([_it("a", 100, 100), _plain("x", 120, 100), _it("b", 140, 100)], "ab")
    assert [(r["start"], r["end"]) for r in runs] == [(0, 1), (1, 2)]
