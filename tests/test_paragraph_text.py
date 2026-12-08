from dataclasses import replace

from nzcaseparse.layout import Line
from nzcaseparse.paragraphs.paragraph_text import (
    append_line, line_size, members_boxes, members_text, merge_box, normalize_join, rebuild_geometry)
from nzcaseparse.paragraphs.records import MemberLine, Paragraph
from tests.factories import word


def _paragraph():
    return Paragraph(number="1", pages=[], boxes=[], text="")


def _line(text, top, page=1, x0=100.0, **kw):
    return Line(page=page, elements=[word(text, x0, top, page=page, width=len(text) * 6, **kw)])


def _member(text, page=1, bbox=(100.0, 100.0, 200.0, 114.0), elements=()):
    return MemberLine(page=page, text=text, bbox=bbox, char_start=0, elements=list(elements))


def test_normalize_join_keeps_a_hyphen_at_a_line_end_and_drops_the_break():
    assert normalize_join("air-\nconditioning") == "air-conditioning"


def test_normalize_join_collapses_whitespace_runs_but_does_not_strip():
    assert normalize_join("  a \n  b\t\tc ") == " a b c "


def test_members_text_joins_members_with_a_line_break_and_strips():
    assert members_text([_member(" first line "), _member("second")]) == "first line second"
    assert members_text([_member("end of line-"), _member("hyphenated")]) == "end of line-hyphenated"


def test_members_text_of_nothing_is_empty():
    assert members_text([]) == ""


def test_merge_box_starts_a_box_for_a_new_page_and_unions_on_the_same_page():
    boxes = []
    merge_box(boxes, 1, (10.0, 20.0, 30.0, 40.0))
    merge_box(boxes, 2, (1.0, 2.0, 3.0, 4.0))
    merge_box(boxes, 1, (5.0, 25.0, 50.0, 35.0))
    assert boxes == [{"page": 1, "bbox": (5.0, 20.0, 50.0, 40.0)}, {"page": 2, "bbox": (1.0, 2.0, 3.0, 4.0)}]


def test_members_boxes_gives_one_union_box_per_page_in_page_order():
    members = [_member("a", page=2, bbox=(1.0, 1.0, 2.0, 2.0)), _member("b", page=1, bbox=(5.0, 5.0, 6.0, 6.0)),
               _member("c", page=2, bbox=(0.0, 3.0, 4.0, 4.0))]
    assert members_boxes(members) == [{"page": 2, "bbox": (0.0, 1.0, 4.0, 4.0)},
                                      {"page": 1, "bbox": (5.0, 5.0, 6.0, 6.0)}]


def test_the_first_line_added_starts_at_character_zero_and_records_page_and_box():
    paragraph = _paragraph()
    line = _line("the first line", 100.0)
    append_line(paragraph, line, "the first line")
    assert [(m.char_start, m.text, m.page) for m in paragraph.members] == [(0, "the first line", 1)]
    assert paragraph.pages == [1] and paragraph.boxes == [{"page": 1, "bbox": line.bbox}]


def test_a_later_line_starts_after_the_raw_text_and_its_line_break():
    paragraph = _paragraph()
    append_line(paragraph, _line("abcd", 100.0), "abcd")
    append_line(paragraph, _line("efgh", 120.0), "efgh")
    append_line(paragraph, _line("ij", 140.0), "ij")
    assert [m.char_start for m in paragraph.members] == [0, 5, 10]


def test_nothing_is_added_for_empty_text():
    paragraph = _paragraph()
    append_line(paragraph, _line("[1]", 100.0), "")
    assert paragraph.members == [] and paragraph.pages == [] and paragraph.boxes == []


def test_the_member_keeps_every_span_of_the_line_though_its_text_is_cut():
    paragraph = _paragraph()
    line = Line(page=1, elements=[word("[1]", 100.0, 100.0, width=18.0), word("Text", 125.0, 100.0, width=24.0)])
    append_line(paragraph, line, "Text")
    assert paragraph.members[0].text == "Text" and len(paragraph.members[0].elements) == 2


def test_the_quote_heading_flag_is_recorded():
    paragraph = _paragraph()
    append_line(paragraph, _line("heading", 100.0), "heading", quote_heading=True)
    append_line(paragraph, _line("text", 120.0), "text")
    assert [m.quote_heading for m in paragraph.members] == [True, False]


def test_a_line_on_a_new_page_adds_the_page_once_and_its_own_box():
    paragraph = _paragraph()
    append_line(paragraph, _line("a", 100.0, page=1), "a")
    append_line(paragraph, _line("b", 120.0, page=1), "b")
    append_line(paragraph, _line("c", 100.0, page=2), "c")
    assert paragraph.pages == [1, 2] and [b["page"] for b in paragraph.boxes] == [1, 2]


def test_the_members_size_is_the_size_covering_most_characters():
    paragraph = _paragraph()
    line = Line(page=1, elements=[word("...", 100.0, 100.0, size=12.0),
                                  word("a quoted passage", 118.0, 100.0, size=11.04)])
    append_line(paragraph, line, "... a quoted passage")
    assert paragraph.members[0].size == 11.04


def test_line_size_counts_an_empty_span_as_one_character():
    elements = [word("", 100.0, 100.0, size=9.0, width=1.0), word("", 110.0, 100.0, size=9.0, width=1.0),
                word("a", 120.0, 100.0, size=12.0, width=6.0)]
    assert line_size(elements) == 9.0


def test_line_size_of_equal_weights_is_the_first_size_seen():
    assert line_size([word("ab", 100.0, 100.0, size=12.0), word("cd", 120.0, 100.0, size=10.0)]) == 12.0


def test_line_size_is_none_without_elements_or_sizes():
    assert line_size([]) is None
    assert line_size([replace(word("a", 100.0, 100.0), size=None)]) is None


def test_line_size_ignores_a_span_with_no_size():
    assert line_size([replace(word("abc", 100.0, 100.0), size=None), word("d", 120.0, 100.0, size=10.0)]) == 10.0


def test_raw_text_joins_member_texts_with_newlines():
    paragraph = _paragraph()
    paragraph.members = [_member("one"), _member("two")]
    assert paragraph.raw_text() == "one\ntwo"


def test_rebuild_geometry_recomputes_everything_from_the_remaining_members():
    paragraph = _paragraph()
    append_line(paragraph, _line("first line of text", 100.0, page=1), "first line of text")
    append_line(paragraph, _line("second", 100.0, page=2), "second")
    assert paragraph.pages == [1, 2]
    paragraph.members = paragraph.members[:1]
    rebuild_geometry(paragraph)
    assert paragraph.text == "first line of text" and paragraph.pages == [1]
    assert [b["page"] for b in paragraph.boxes] == [1]


def test_rebuild_geometry_keeps_pages_in_first_seen_order_without_repeats():
    paragraph = _paragraph()
    paragraph.members = [_member("a", page=2), _member("b", page=1), _member("c", page=2)]
    rebuild_geometry(paragraph)
    assert paragraph.pages == [2, 1]


def test_rebuild_geometry_finds_style_runs_in_the_finished_text():
    paragraph = _paragraph()
    line = Line(page=1, elements=[word("see ", 100.0, 100.0, width=24.0),
                                  word("Smith v Jones", 124.0, 100.0, italic=True, width=78.0),
                                  word(" and", 202.0, 100.0, bold=True, width=24.0)])
    append_line(paragraph, line, "see Smith v Jones and")
    rebuild_geometry(paragraph)
    assert [r["text"] for r in paragraph.italic_runs] == ["Smith v Jones"]
    assert [r["text"].strip() for r in paragraph.bold_runs] == ["and"]


def test_rebuild_geometry_of_no_members_empties_the_paragraph():
    paragraph = _paragraph()
    paragraph.text, paragraph.pages = "old", [3]
    rebuild_geometry(paragraph)
    assert (paragraph.text, paragraph.pages, paragraph.boxes, paragraph.italic_runs) == ("", [], [], [])
