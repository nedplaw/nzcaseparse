from nzcaseparse.layout import Line
from nzcaseparse.metadata.matter import set_matter
from nzcaseparse.metadata.model import Field, Metadata
from tests.factories import word

SUPREME = "IN THE SUPREME COURT OF NEW ZEALAND"


def _line(text, top, page=1, x0=113.0):
    return Line(page=page, elements=[word(text, x0, top, width=len(text) * 6, page=page)])


def _lines(*rows, pitch=14.0):
    """Lines from rows: a text, or a (text, page) pair. A blank line's worth of space is a None row."""
    lines, top = [], 100.0
    for row in rows:
        if row is None:
            top += pitch
            continue
        text, page = (row, 1) if isinstance(row, str) else row
        lines.append(_line(text, top, page))
        top += pitch
    return lines


def _md(court=SUPREME, party_names=None):
    md = Metadata()
    if court:
        md.set("court", court)
    if party_names is not None:
        md.fields["parties"] = Field(value=[{"name": n, "role": "Applicant"} for n in party_names])
    return md


def _matter(lines, party_lines=(), **kwargs):
    md = _md(**kwargs)
    set_matter(md, lines, list(party_lines))
    return md


# -- when it applies ------------------------------------------------------------

def test_only_the_supreme_court_keeps_the_clause_here():
    for court in ("IN THE HIGH COURT OF NEW ZEALAND", "IN THE COURT OF APPEAL OF NEW ZEALAND", None):
        md = _matter(_lines("IN THE MATTER OF an application"), court=court)
        assert "matter" not in md.fields and md.unverified == []


def test_the_court_is_matched_in_any_case():
    md = _matter(_lines("IN THE MATTER OF an application"), court="In the Supreme Court of New Zealand")
    assert md.fields["matter"].value == "IN THE MATTER OF an application"


def test_with_no_clause_the_field_is_absent_and_not_unverified():
    md = _matter(_lines("Some heading", "Another line"))
    assert "matter" not in md.fields and md.unverified == []


def test_a_clause_the_party_parser_took_is_skipped():
    lines = _lines("IN THE MATTER OF an application")
    md = _matter(lines, party_lines=lines)
    assert "matter" not in md.fields


def test_the_first_clause_the_party_parser_did_not_take_is_used():
    lines = _lines("IN THE MATTER OF the first", None, "IN THE MATTER OF the second")
    md = _matter(lines, party_lines=lines[:1])
    assert md.fields["matter"].value == "IN THE MATTER OF the second"


def test_the_estate_and_and_in_the_matter_forms_are_clauses_too():
    for first in ("IN THE ESTATE OF A SMITH", "AND IN THE MATTER OF an application"):
        assert _matter(_lines(first)).fields["matter"].value == first


# -- where the clause ends -------------------------------------------------------

def test_the_clause_runs_over_its_wrapped_lines_joined_with_single_spaces():
    lines = _lines("IN THE MATTER OF", "An application by ROBERT ERWOOD", "for a review of the decision")
    md = _matter(lines)
    assert md.fields["matter"].value == "IN THE MATTER OF An application by ROBERT ERWOOD for a review of the decision"


def test_spaces_inside_the_text_are_collapsed():
    md = _matter(_lines("IN THE MATTER OF   an   application"))
    assert md.fields["matter"].value == "IN THE MATTER OF an application"


def test_the_box_is_the_union_of_the_clauses_lines():
    lines = _lines("IN THE MATTER OF", "an application", "for review")
    field = _matter(lines).fields["matter"]
    assert field.page == 1
    assert (field.bbox[1], field.bbox[3]) == (lines[0].bbox[1], lines[2].bbox[3])


def test_the_clause_stops_at_a_line_the_party_parser_took():
    lines = _lines("IN THE MATTER OF an application", "AND SOMEONE")
    md = _matter(lines, party_lines=lines[1:])
    assert md.fields["matter"].value == "IN THE MATTER OF an application"


def test_the_clause_stops_at_a_page_break():
    md = _matter(_lines("IN THE MATTER OF an application", ("on the next page", 2)))
    assert md.fields["matter"].value == "IN THE MATTER OF an application"


def test_the_clause_stops_at_a_blank_line():
    md = _matter(_lines("IN THE MATTER OF an application", None, "some other text"))
    assert md.fields["matter"].value == "IN THE MATTER OF an application"


def test_a_gap_over_nine_tenths_of_the_previous_lines_height_ends_the_clause():
    first, second = _line("IN THE MATTER OF an application", 100.0), _line("some other text", 100.0 + 13.8 + 13.0)
    md = _matter([first, second])
    assert md.fields["matter"].value == "IN THE MATTER OF an application"


def test_a_gap_under_nine_tenths_of_the_previous_lines_height_does_not():
    first, second = _line("IN THE MATTER OF an application", 100.0), _line("some other text", 100.0 + 13.8 + 12.0)
    md = _matter([first, second])
    assert md.fields["matter"].value == "IN THE MATTER OF an application some other text"


def test_the_clause_stops_at_a_label():
    md = _matter(_lines("IN THE MATTER OF an application", "Hearing: 1 May 2020"))
    assert md.fields["matter"].value == "IN THE MATTER OF an application"


def test_the_clause_stops_at_a_role_line():
    md = _matter(_lines("IN THE MATTER OF an application", "Applicant"))
    assert md.fields["matter"].value == "IN THE MATTER OF an application"


def test_the_clause_stops_at_a_lone_and_or_between_in_any_case():
    for word_ in ("AND", "and", "BETWEEN", "Between"):
        md = _matter(_lines("IN THE MATTER OF an application", word_))
        assert md.fields["matter"].value == "IN THE MATTER OF an application"


def test_a_line_that_only_starts_with_and_does_not_stop_the_clause():
    md = _matter(_lines("IN THE MATTER OF an application", "AND ANOTHER"))
    assert md.fields["matter"].value == "IN THE MATTER OF an application AND ANOTHER"


def test_a_line_that_only_starts_like_a_label_word_does_not_stop_the_clause():
    md = _matter(_lines("IN THE MATTER OF an application", "for a Counsel review"))
    assert md.fields["matter"].value == "IN THE MATTER OF an application for a Counsel review"


# -- a clause the party parser already holds -------------------------------------

def test_a_clause_already_held_as_a_partys_name_is_left_out():
    md = _matter(_lines("IN THE MATTER OF AN APPLICATION BY SMITH"), party_names=["an application by smith"])
    assert "matter" not in md.fields


def test_the_comparison_ignores_case_and_looks_inside_the_name():
    md = _matter(_lines("IN THE MATTER OF Smith"), party_names=["THE ESTATE OF SMITH AND JONES"])
    assert "matter" not in md.fields


def test_a_clause_that_is_not_in_any_partys_name_is_kept():
    md = _matter(_lines("IN THE MATTER OF an application"), party_names=["ROBERT ERWOOD"])
    assert md.fields["matter"].value == "IN THE MATTER OF an application"


def test_a_clause_with_nothing_after_the_opening_words_is_kept_whatever_the_parties_are():
    md = _matter(_lines("IN THE MATTER OF"), party_names=["ROBERT ERWOOD"])
    assert md.fields["matter"].value == "IN THE MATTER OF"


def test_with_no_parties_field_or_an_empty_one_the_clause_is_kept():
    for md in (_md(), _md(party_names=[])):
        set_matter(md, _lines("IN THE MATTER OF an application"), [])
        assert md.fields["matter"].value == "IN THE MATTER OF an application"


def test_a_party_with_no_name_does_not_stop_the_clause():
    md = _md()
    md.fields["parties"] = Field(value=[{"role": "Applicant"}, {"name": None, "role": "Applicant"}])
    set_matter(md, _lines("IN THE MATTER OF an application"), [])
    assert md.fields["matter"].value == "IN THE MATTER OF an application"
