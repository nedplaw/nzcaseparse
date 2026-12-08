import pytest

from nzcaseparse.calibrate import Thresholds
from nzcaseparse.layout import Line
from nzcaseparse.paragraphs.paragraph_text import append_line
from nzcaseparse.paragraphs.records import Paragraph
from nzcaseparse.sign_off import split_judge_sign_off
from tests.factories import APPARATUS, make_doc, word

THRESHOLDS = Thresholds(body_size=12.0, apparatus_ceiling=11.04, superscript_ceiling=9.0)
RULE = "_" * 20


def _line(text, top, x0=100.0, page=1, size=12.0):
    return Line(page=page, elements=[word(text, x0, top, size=size, width=len(text) * 6, page=page)])


def _paragraph(*texts, number="9", size=12.0):
    paragraph = Paragraph(number=number, pages=[], boxes=[], text="")
    for n, text in enumerate(texts):
        append_line(paragraph, _line(text, 100 + 14 * n, size=size), text)
    return paragraph


def _split(paragraphs, headings=None, doc=None):
    doc = doc or make_doc({1: []})
    return split_judge_sign_off(paragraphs, headings if headings is not None else [], doc, THRESHOLDS)


# ── from the last paragraph ──

def test_a_rule_then_a_name_at_the_end_of_the_last_paragraph_is_taken_off_it():
    paragraph = _paragraph("The appeal is allowed.", "Costs follow.", RULE, "Hinton J")
    name, lines = _split([paragraph])
    assert name == "Hinton J"
    assert [line.text for line in lines] == [RULE, "Hinton J"]
    assert [member.text for member in paragraph.members] == ["The appeal is allowed.", "Costs follow."]
    assert paragraph.text == "The appeal is allowed. Costs follow."


def test_a_rule_and_name_on_one_line_is_taken_off_the_last_paragraph():
    paragraph = _paragraph("The appeal is allowed.", RULE + "  Hinton J")
    name, lines = _split([paragraph])
    assert name == "Hinton J"
    assert [line.text for line in lines] == [RULE + "  Hinton J"]
    assert paragraph.text == "The appeal is allowed."


def test_taking_the_sign_off_rebuilds_the_paragraphs_boxes_and_pages():
    paragraph = _paragraph("The appeal is allowed.", "Costs follow.", RULE, "Hinton J")
    _split([paragraph])
    assert paragraph.pages == [1]
    assert len(paragraph.boxes) == 1
    assert paragraph.boxes[0]["bbox"][3] < 100 + 14 * 2 + 13.8 + 0.01


def test_taking_the_sign_off_finds_the_quotes_again():
    paragraph = _paragraph("The Act says", "a quoted line", RULE, "Hinton J")
    paragraph.members[1].size = APPARATUS
    paragraph.quotes = ["stale"]
    _split([paragraph])
    assert paragraph.quotes != ["stale"]
    assert len(paragraph.quotes) == 1


def test_a_name_with_no_rule_above_it_stays_in_the_paragraph():
    paragraph = _paragraph("The appeal is allowed.", "Costs follow.", "Tipping J")
    assert _split([paragraph]) is None
    assert len(paragraph.members) == 3


def test_a_rule_then_a_name_that_are_the_only_members_stay_put():
    paragraph = _paragraph(RULE, "Hinton J")
    assert _split([paragraph]) is None
    assert len(paragraph.members) == 2


def test_a_rule_and_name_line_needs_a_second_member_above_it():
    paragraph = _paragraph(RULE + " Hinton J")
    assert _split([paragraph]) is None


def test_a_short_rule_is_not_a_rule():
    paragraph = _paragraph("Text.", "Text.", "____", "Hinton J")
    assert _split([paragraph]) is None


def test_a_rule_and_name_line_is_taken_with_a_five_underscore_rule():
    paragraph = _paragraph("Text.", "_____ Hinton J")
    assert _split([paragraph])[0] == "Hinton J"


def test_a_member_with_no_spans_gives_no_line():
    paragraph = _paragraph("Text.", "Text.", RULE, "Hinton J")
    paragraph.members[-1].elements = []
    name, lines = _split([paragraph])
    assert name == "Hinton J"
    assert [line.text for line in lines] == [RULE]


@pytest.mark.parametrize("name", [
    "Hinton J", "Dobson CJ", "Winkelmann CJ", "Ellen France J", "Moore P", "Smith AJ", "Smith ACJ", "Hinton JJ",
    "A B Smith J", "A. B. Smith J", "O'Regan J", "Associate Judge Smith", "Associate Judge Van Der Berg",
    "Mc Kenzie J", "Smith-Jones J", "Van Der Berg J",
])
def test_the_printed_forms_of_a_judges_name_are_taken(name):
    paragraph = _paragraph("Text.", "Text.", RULE, name)
    assert _split([paragraph])[0] == name


@pytest.mark.parametrize("text", [
    "Hinton", "hinton J", "Hinton Judge", "The court J", "J", "Hinton J.", "Hinton J and others", "Hinton J 2", "Associate JudgeSmith",
])
def test_other_last_lines_are_not_names(text):
    paragraph = _paragraph("Text.", "Text.", RULE, text)
    assert _split([paragraph]) is None


def test_a_rule_alone_before_the_name_with_text_between_is_not_a_sign_off():
    paragraph = _paragraph("Text.", RULE, "Further text.", "Hinton J")
    assert _split([paragraph]) is None


def test_only_the_last_paragraph_is_read():
    first = _paragraph("Text.", "Text.", RULE, "Hinton J")
    last = _paragraph("Plain end.", number="10")
    assert _split([first, last]) is None
    assert len(first.members) == 4


def test_no_paragraphs_gives_none():
    assert _split([]) is None


def test_a_synthetic_last_paragraph_is_never_read():
    paragraph = _paragraph("Text.", "Text.", RULE, "Hinton J")
    paragraph.synthetic = True
    assert _split([paragraph]) is None
    assert len(paragraph.members) == 4


# ── from a heading after the last paragraph ──

def _heading(text, top, page=1, before=None, x0=100.0):
    return {"text": text, "page": page, "bbox": (x0, top, x0 + len(text) * 6, top + 13.8), "before_paragraph": before}


def test_a_name_read_as_a_heading_after_the_last_paragraph_is_removed_from_the_headings():
    paragraph = _paragraph("The appeal is allowed.")
    headings = [_heading("Hinton J", 200.0)]
    doc = make_doc({1: [word("Hinton J", 100.0, 200.0, width=48.0), word("elsewhere", 300.0, 400.0)]})
    name, lines = _split([paragraph], headings, doc)
    assert name == "Hinton J"
    assert headings == []
    assert [line.text for line in lines] == ["Hinton J"]
    assert lines[0].page == 1


def test_the_headings_lines_are_the_page_elements_whose_centre_is_inside_its_box():
    paragraph = _paragraph("The appeal is allowed.")
    headings = [_heading("Hinton J", 200.0)]
    doc = make_doc({1: [word("Hinton J", 100.0, 200.0, width=48.0), word("above", 100.0, 150.0),
                        word("other", 100.0, 300.0), word("right", 400.0, 200.0)]})
    _, lines = _split([paragraph], headings, doc)
    assert [element.text for element in lines[0].elements] == ["Hinton J"]


def test_a_heading_with_no_elements_under_it_gives_the_name_and_no_lines():
    paragraph = _paragraph("The appeal is allowed.")
    headings = [_heading("Hinton J", 200.0)]
    name, lines = _split([paragraph], headings, make_doc({1: []}))
    assert (name, lines) == ("Hinton J", [])


def test_a_name_heading_on_a_later_page_counts_as_after_the_paragraph():
    paragraph = _paragraph("The appeal is allowed.")
    headings = [_heading("Hinton J", 50.0, page=2)]
    doc = make_doc({1: [], 2: [word("Hinton J", 100.0, 50.0, width=48.0)]})
    assert _split([paragraph], headings, doc)[0] == "Hinton J"


def test_a_name_heading_above_the_last_paragraph_is_left_alone():
    paragraph = _paragraph("The appeal is allowed.", "More.", "End.")
    headings = [_heading("Hinton J", 90.0)]
    assert _split([paragraph], headings) is None
    assert len(headings) == 1


def test_a_heading_level_with_the_top_of_the_last_paragraphs_last_box_is_left_alone():
    paragraph = _paragraph("The appeal is allowed.")
    headings = [_heading("Hinton J", 100.0)]
    assert _split([paragraph], headings) is None


def test_a_name_heading_that_precedes_a_paragraph_is_left_alone():
    paragraph = _paragraph("The appeal is allowed.")
    headings = [_heading("Hinton J", 300.0, before="10")]
    assert _split([paragraph], headings) is None
    assert len(headings) == 1


def test_a_trailing_heading_that_is_not_a_name_is_passed_over_for_an_earlier_name():
    paragraph = _paragraph("The appeal is allowed.")
    headings = [_heading("Hinton J", 200.0), _heading("Result", 300.0)]
    name, _ = _split([paragraph], headings, make_doc({1: []}))
    assert name == "Hinton J"
    assert [heading["text"] for heading in headings] == ["Result"]


def test_the_search_stops_at_a_heading_that_belongs_to_a_paragraph():
    paragraph = _paragraph("The appeal is allowed.")
    headings = [_heading("Hinton J", 200.0), _heading("Result", 300.0, before="10")]
    assert _split([paragraph], headings) is None
    assert len(headings) == 2


def test_only_the_last_matching_heading_is_taken():
    paragraph = _paragraph("The appeal is allowed.")
    headings = [_heading("Smith J", 200.0), _heading("Hinton J", 300.0)]
    name, _ = _split([paragraph], headings, make_doc({1: []}))
    assert name == "Hinton J"
    assert [heading["text"] for heading in headings] == ["Smith J"]


def test_the_last_paragraph_is_read_before_the_headings():
    paragraph = _paragraph("Text.", "Text.", RULE, "Hinton J")
    headings = [_heading("Smith J", 400.0)]
    assert _split([paragraph], headings)[0] == "Hinton J"
    assert len(headings) == 1


def test_a_last_paragraph_with_no_box_gives_no_heading_sign_off():
    paragraph = Paragraph(number="9", pages=[], boxes=[], text="")
    assert _split([paragraph], [_heading("Hinton J", 200.0)]) is None


def test_the_end_of_the_last_paragraph_is_the_top_of_its_box_on_its_last_page():
    paragraph = _paragraph("The appeal is allowed.", "More.", "End.")
    headings = [_heading("Hinton J", 110.0)]
    assert _split([paragraph], headings, make_doc({1: []}))[0] == "Hinton J"


def test_a_paragraph_running_over_a_page_ends_at_its_last_page_box():
    paragraph = _paragraph("The appeal is allowed.")
    append_line(paragraph, _line("Carried over.", 60.0, page=2), "Carried over.")
    on_page_one = [_heading("Hinton J", 500.0, page=1)]
    on_page_two = [_heading("Hinton J", 70.0, page=2)]
    assert _split([paragraph], on_page_one) is None
    assert _split([paragraph], on_page_two, make_doc({1: [], 2: []}))[0] == "Hinton J"


def test_a_rule_followed_by_more_text_before_the_name_is_not_a_rule():
    paragraph = _paragraph("Text.", "Text.", RULE + " and more", "Hinton J")
    assert _split([paragraph]) is None


def test_a_rule_and_name_need_no_space_between_them():
    paragraph = _paragraph("Text.", RULE + "Hinton J")
    assert _split([paragraph])[0] == "Hinton J"


def test_a_name_just_before_a_rule_and_name_line_does_not_make_a_second_match():
    paragraph = _paragraph("Text.", "Some prose " + RULE + " Hinton J")
    assert _split([paragraph]) is None


def test_a_synthetic_first_paragraph_does_not_stop_the_last_being_read():
    first = _paragraph("Text.")
    first.synthetic = True
    last = _paragraph("Text.", "Text.", RULE, "Hinton J", number="10")
    assert _split([first, last])[0] == "Hinton J"


def test_the_headings_are_read_against_the_last_paragraph_not_the_first():
    first = _paragraph("Text.")
    last = Paragraph(number="10", pages=[], boxes=[], text="")
    append_line(last, _line("Last.", 300.0), "Last.")
    assert _split([first, last], [_heading("Hinton J", 200.0)]) is None


def test_the_sign_off_lines_keep_the_page_of_the_member_they_came_from():
    paragraph = _paragraph("Text.")
    append_line(paragraph, _line("Text.", 60.0, page=2), "Text.")
    append_line(paragraph, _line(RULE, 80.0, page=2), RULE)
    append_line(paragraph, _line("Hinton J", 100.0, page=2), "Hinton J")
    _, lines = _split([paragraph])
    assert [line.page for line in lines] == [2, 2]


def test_a_headings_elements_are_read_from_its_own_page():
    paragraph = _paragraph("The appeal is allowed.")
    headings = [_heading("Hinton J", 50.0, page=2)]
    doc = make_doc({1: [word("decoy", 100.0, 50.0, width=48.0)], 2: [word("Hinton J", 100.0, 50.0, width=48.0)]})
    _, lines = _split([paragraph], headings, doc)
    assert lines[0].page == 2
    assert [element.text for element in lines[0].elements] == ["Hinton J"]


def test_an_element_centred_just_outside_the_headings_box_is_still_its_own():
    paragraph = _paragraph("The appeal is allowed.")
    headings = [_heading("Hinton J", 200.0)]  # box 100..148, 200..213.8
    doc = make_doc({1: [word("a", 148.2, 200.0, width=1.0), word("b", 99.0, 200.0, width=1.0)]})
    _, lines = _split([paragraph], headings, doc)
    assert sorted(element.text for element in lines[0].elements) == ["a", "b"]


def test_an_element_centred_left_of_the_headings_box_is_not_its_own():
    paragraph = _paragraph("The appeal is allowed.")
    headings = [_heading("Hinton J", 200.0)]
    doc = make_doc({1: [word("far", 20.0, 200.0, width=10.0)]})
    assert _split([paragraph], headings, doc)[1] == []


def test_a_rule_and_name_line_with_more_text_after_the_name_is_not_a_sign_off():
    paragraph = _paragraph("Text.", RULE + " Hinton J and more")
    assert _split([paragraph]) is None
