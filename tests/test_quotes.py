from nzcaseparse.calibrate import Thresholds
from nzcaseparse.paragraphs.quotes import detect_quotes
from nzcaseparse.paragraphs.records import MemberLine
from tests.factories import word

THRESHOLDS = Thresholds(body_size=12.0, apparatus_ceiling=11.04, superscript_ceiling=9.0)


def _member(text, size=12.0, quote_heading=False, top=100.0, elements=()):
    return MemberLine(page=1, text=text, bbox=(100.0, top, 300.0, top + 14.0), char_start=0, size=size,
                      quote_heading=quote_heading, elements=list(elements))


def test_body_size_lines_are_not_a_quote():
    assert detect_quotes([_member("body"), _member("more body")], THRESHOLDS) == []


def test_a_run_of_lines_at_the_ceiling_is_one_quote_with_its_text_and_box():
    quotes = detect_quotes([_member("body"), _member("quoted one", 11.04, top=120.0),
                            _member("quoted two", 10.0, top=134.0), _member("body again", top=150.0)], THRESHOLDS)
    assert len(quotes) == 1
    assert quotes[0]["text"] == "quoted one quoted two"
    assert quotes[0]["boxes"] == [{"page": 1, "bbox": (100.0, 120.0, 300.0, 148.0)}]
    assert quotes[0]["italic_runs"] == [] and quotes[0]["bold_runs"] == []


def test_a_line_just_over_the_ceiling_is_body():
    assert detect_quotes([_member("body", 11.05)], THRESHOLDS) == []


def test_two_runs_split_by_a_body_line_are_two_quotes():
    members = [_member("q1", 10.0), _member("body"), _member("q2", 10.0)]
    assert [q["text"] for q in detect_quotes(members, THRESHOLDS)] == ["q1", "q2"]


def test_a_run_at_the_end_of_the_paragraph_is_kept():
    members = [_member("body"), _member("tail quote", 10.0)]
    assert [q["text"] for q in detect_quotes(members, THRESHOLDS)] == ["tail quote"]


def test_a_quote_heading_at_body_size_joins_the_adjacent_quote():
    members = [_member("5ZN Purpose", 12.0, quote_heading=True), _member("quoted text", 11.04)]
    assert [q["text"] for q in detect_quotes(members, THRESHOLDS)] == ["5ZN Purpose quoted text"]


def test_a_lone_quote_heading_is_its_own_quote():
    members = [_member("heading", 12.0, quote_heading=True), _member("body")]
    assert [q["text"] for q in detect_quotes(members, THRESHOLDS)] == ["heading"]


def test_a_line_with_no_size_is_body_unless_it_is_a_quote_heading():
    assert detect_quotes([_member("no size", None)], THRESHOLDS) == []
    assert len(detect_quotes([_member("no size", None, quote_heading=True)], THRESHOLDS)) == 1


def test_style_runs_are_found_in_the_quote_text():
    elements = [word("see ", 100.0, 100.0, size=11.04, width=24.0),
                word("Smith v Jones", 124.0, 100.0, size=11.04, italic=True, width=78.0),
                word(" and", 202.0, 100.0, size=11.04, bold=True, width=24.0)]
    quotes = detect_quotes([_member("see Smith v Jones and", 11.04, elements=elements)], THRESHOLDS)
    assert [r["text"] for r in quotes[0]["italic_runs"]] == ["Smith v Jones"]
    assert [r["text"].strip() for r in quotes[0]["bold_runs"]] == ["and"]


def test_no_members_give_no_quotes():
    assert detect_quotes([], THRESHOLDS) == []
