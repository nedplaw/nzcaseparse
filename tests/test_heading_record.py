from nzcaseparse.layout import Line
from nzcaseparse.paragraphs.heading_record import heading_record
from nzcaseparse.paragraphs.records import MemberLine
from tests.factories import word


def _line(text, top, page=1, **style):
    return Line(page=page, elements=[word(text, 100.0, top, page=page, width=200.0, **style)])


def test_one_line_gives_its_text_page_and_box():
    record = heading_record([_line("Background", 100)], "7")
    assert record["text"] == "Background"
    assert record["page"] == 1
    assert record["bbox"] == (100.0, 100, 300.0, 113.8)
    assert record["before_paragraph"] == "7"


def test_lines_are_joined_with_single_spaces_and_one_box_covers_them():
    record = heading_record([_line("Second ground", 100), _line("of appeal", 114)], None)
    assert record["text"] == "Second ground of appeal"
    assert record["bbox"][1] == 100 and record["bbox"][3] == 114 + 13.8
    assert record["before_paragraph"] is None


def test_runs_of_whitespace_collapse_and_the_ends_are_stripped():
    member = MemberLine(page=2, text="  The  first \u00a0 element ", bbox=(1, 2, 3, 4), char_start=0,
                        elements=[word("The first element", 100.0, 100)])
    assert heading_record([member], "1")["text"] == "The first element"


def test_the_page_is_the_first_lines():
    assert heading_record([_line("a", 100, page=2), _line("b", 50, page=3)], None)["page"] == 2


def test_italic_and_bold_runs_are_located_in_the_text():
    record = heading_record([_line("Background", 100, italic=True)], None)
    assert record["italic_runs"][0]["text"] == "Background"
    assert record["bold_runs"] == []
    record = heading_record([_line("Background", 100, bold=True)], None)
    assert record["bold_runs"][0]["text"] == "Background"
    assert record["italic_runs"] == []


def test_runs_are_found_on_every_line_not_just_the_first():
    record = heading_record([_line("Plain", 100), _line("italic part", 114, italic=True)], None)
    assert [run["text"] for run in record["italic_runs"]] == ["italic part"]
