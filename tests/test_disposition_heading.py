import pytest

from nzcaseparse.layout import group_lines
from nzcaseparse.metadata.disposition_heading import find_disposition_heading, set_disposition_heading
from nzcaseparse.metadata.headings import DISPOSITION_HEADING
from nzcaseparse.metadata.model import Metadata
from tests.factories import make_doc, word

HEIGHT = 12 * 1.15


def _w(text, top, bold=True, x0=113.0):
    return word(text, x0, top, width=len(text) * 6, bold=bold)


def _lines(*words):
    doc = make_doc({1: list(words)})
    return group_lines(doc.page_elements(1))


# The pattern


@pytest.mark.parametrize("text", [
    "JUDGMENT OF THE COURT",
    "JUDGMENT OF WILLIAMS J",
    "REASONS OF THE COURT",
    "REASONS FOR JUDGMENT OF THE COURT",
    "JUDGMENT OF THE COURT ON ADJOURNMENT APPLICATION",
    "JUDGMENT FOR THE COURT",
    "JUDGMENT FOR THE COURT ON COSTS",
    "JUDGMENT AS TO COSTS",
    "JUDGMENT ON COSTS",
    "INTERIM JUDGMENT OF THE COURT",
    "JUDGMENT (NO 2) OF THE COURT",
    "SENTENCING NOTES OF KATZ J",
    "SENTENCING OF COOKE J",
    "judgment of the court",
])
def test_a_disposition_heading_matches(text):
    assert DISPOSITION_HEADING.match(text)


@pytest.mark.parametrize("text", [
    "JUDGMENT",
    "REASONS",
    "JUDGMENT OF",
    "JUDGMENTS FOR THE COURT",
    "Introduction",
    "The judgment of the Court was delivered",
    "AN APPEAL AGAINST THE JUDGMENT OF JUDGE SMITH",
    "JUDGMENT FOR",
    "JUDGMENT ON",
    "JUDGMENT AS TO",
])
def test_other_text_does_not_match(text):
    assert not DISPOSITION_HEADING.match(text)


# Finding the heading


def test_the_first_heading_is_found_with_the_index_after_it():
    lines = _lines(_w("NOTE", 40), _w("JUDGMENT OF THE COURT", 100), _w("A The appeal is dismissed.", 140))
    found = find_disposition_heading(lines)
    assert found.line.text == "JUDGMENT OF THE COURT"
    assert found.next_index == 2


def test_no_heading_gives_none():
    assert find_disposition_heading(_lines(_w("Introduction", 40), _w("The appeal.", 80))) is None


def test_an_empty_page_gives_none():
    assert find_disposition_heading([]) is None


def test_only_the_first_heading_counts():
    lines = _lines(_w("JUDGMENT OF THE COURT", 40), _w("REASONS OF THE COURT", 100))
    found = find_disposition_heading(lines)
    assert found.line.text == "JUDGMENT OF THE COURT"
    assert found.next_index == 1


def test_a_heading_with_leading_or_trailing_space_in_its_text_is_still_found():
    assert find_disposition_heading(_lines(_w("  JUDGMENT OF THE COURT  ", 40))) is not None


def test_a_heading_that_wraps_onto_a_touching_line_is_joined():
    lines = _lines(_w("JUDGMENT OF THE COURT -- APPLICATION FOR STAY,", 40),
                   _w("OUT OR DECLARATION OF INCONSISTENCY", 40 + HEIGHT + 0.5),
                   _w("A The application is dismissed.", 120))
    found = find_disposition_heading(lines)
    assert found.line.text == "JUDGMENT OF THE COURT -- APPLICATION FOR STAY, OUT OR DECLARATION OF INCONSISTENCY"
    assert found.next_index == 2


def test_the_joined_heading_is_boxed_over_both_lines():
    lines = _lines(_w("JUDGMENT OF THE COURT -- STAY,", 40), _w("STRIKING OUT", 40 + HEIGHT + 0.5))
    found = find_disposition_heading(lines)
    assert (found.line.bbox[1], found.line.bbox[3]) == (40, 40 + HEIGHT + 0.5 + HEIGHT)


def test_a_line_a_blank_line_below_is_the_order_and_not_a_wrap():
    lines = _lines(_w("JUDGMENT OF THE COURT", 40), _w("A The appeal is dismissed.", 40 + 2 * HEIGHT))
    found = find_disposition_heading(lines)
    assert found.line.text == "JUDGMENT OF THE COURT"
    assert found.next_index == 1


def test_a_gap_of_exactly_half_a_line_height_is_still_a_wrap():
    lines = _lines(_w("JUDGMENT OF THE COURT -- STAY,", 40), _w("STRIKING OUT", 40 + HEIGHT + HEIGHT * 0.5))
    assert find_disposition_heading(lines).next_index == 2


def test_a_gap_just_over_half_a_line_height_is_not_a_wrap():
    lines = _lines(_w("JUDGMENT OF THE COURT -- STAY,", 40), _w("STRIKING OUT", 40 + HEIGHT + HEIGHT * 0.5 + 0.5))
    assert find_disposition_heading(lines).next_index == 1


def test_a_touching_line_in_a_different_style_is_not_a_wrap():
    lines = _lines(_w("JUDGMENT OF THE COURT", 40), _w("The appeal is dismissed.", 40 + HEIGHT + 0.5, bold=False))
    assert find_disposition_heading(lines).next_index == 1


def test_a_heading_on_the_last_line_has_nothing_to_join():
    found = find_disposition_heading(_lines(_w("JUDGMENT OF THE COURT", 40)))
    assert found.next_index == 1


def test_a_non_bold_heading_wraps_onto_a_non_bold_line():
    lines = _lines(_w("JUDGMENT OF THE COURT -- STAY,", 40, bold=False), _w("STRIKING OUT", 40 + HEIGHT + 0.5, bold=False))
    assert find_disposition_heading(lines).next_index == 2


# Setting the field


def _heading_line(top=40):
    return _lines(_w("JUDGMENT OF THE COURT", top))[0]


def test_no_heading_marks_the_field_unverified():
    md = Metadata()
    set_disposition_heading(md, None)
    assert md.unverified == ["disposition_heading"]
    assert "disposition_heading" not in md.fields


def test_a_heading_is_set_with_its_box():
    md = Metadata()
    line = _heading_line()
    set_disposition_heading(md, line)
    field = md.fields["disposition_heading"]
    assert field.value == "JUDGMENT OF THE COURT"
    assert (field.page, field.bbox) == (1, line.bbox)


def test_a_heading_already_boxed_as_given_by_has_a_value_and_no_box():
    md = Metadata()
    line = _heading_line()
    md.set("given_by", "the Court", [line])
    set_disposition_heading(md, line)
    field = md.fields["disposition_heading"]
    assert field.value == "JUDGMENT OF THE COURT"
    assert field.bbox is None and field.boxes == []


def test_a_heading_on_another_line_from_given_by_keeps_its_box():
    md = Metadata()
    md.set("given_by", "the Court", [_heading_line(top=300)])
    set_disposition_heading(md, _heading_line(top=40))
    assert md.fields["disposition_heading"].bbox is not None


def test_a_given_by_box_on_another_page_is_not_a_duplicate():
    md = Metadata()
    line = _heading_line()
    other_page = make_doc({2: [_w("JUDGMENT OF THE COURT", 40)]})
    md.set("given_by", "the Court", group_lines(other_page.page_elements(2)))
    set_disposition_heading(md, line)
    assert md.fields["disposition_heading"].bbox is not None


def test_the_heading_text_is_stripped():
    md = Metadata()
    set_disposition_heading(md, _lines(_w("  JUDGMENT OF THE COURT ", 40))[0])
    assert md.fields["disposition_heading"].value == "JUDGMENT OF THE COURT"


def test_a_heading_clause_must_run_to_the_end_of_the_line():
    assert not DISPOSITION_HEADING.match("JUDGMENT ON COSTS ARE RESERVED")
    assert not DISPOSITION_HEADING.match("JUDGMENT AS TO COSTS ARE RESERVED")


def test_for_the_court_is_a_whole_word():
    assert not DISPOSITION_HEADING.match("JUDGMENT FOR THE COURTESY")


def test_of_must_be_followed_by_something():
    assert not DISPOSITION_HEADING.match("JUDGMENT OF ")


def test_the_wrap_gap_is_measured_against_the_heading_height_and_not_the_next_lines():
    big = word("JUDGMENT OF THE COURT -- STAY,", 113.0, 40, size=20, bold=True, width=200)
    top = 40 + 20 * 1.15 + 0.4 * 20 * 1.15  # 0.4 of the heading's height, over 0.5 of the 12pt line's
    small = word("STRIKING OUT", 113.0, top, bold=True, width=70)
    assert find_disposition_heading(_lines(big, small)).next_index == 2


def test_a_given_by_with_boxes_on_two_pages_matches_the_heading_on_either():
    md = Metadata()
    line = _heading_line()
    page_two = make_doc({2: [_w("(Given by X J)", 40)]})
    md.set("given_by", "X J", [line] + group_lines(page_two.page_elements(2)))
    set_disposition_heading(md, line)
    assert md.fields["disposition_heading"].bbox is None
