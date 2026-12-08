from nzcaseparse.layout import group_lines
from nzcaseparse.source_check import is_court_issued
from tests.factories import make_doc, word


def _lines(*texts):
    elements = [word(text, 100.0, 50.0 + 20 * i, width=len(text) * 6) for i, text in enumerate(texts)]
    return group_lines(make_doc({1: elements}).elements)


def test_a_court_line_makes_it_court_issued():
    assert is_court_issued(_lines("IN THE SUPREME COURT OF NEW ZEALAND", "SC 1/2020"))


def test_a_lower_court_line_with_no_new_zealand_is_court_issued():
    assert is_court_issued(_lines("IN THE DISTRICT COURT", "AT ROTORUA"))


def test_a_court_line_beyond_the_twelfth_line_is_not_seen():
    filler = [f"line {i}" for i in range(12)]
    assert is_court_issued(_lines(*filler, "IN THE SUPREME COURT OF NEW ZEALAND"))  # nothing report-shaped either


def test_a_registry_and_citation_line_marks_a_law_report():
    assert not is_court_issued(_lines("Supreme Court of New Zealand", "Wellington; [1990] NZCA 12"))


def test_a_registry_line_beyond_the_sixth_line_is_not_seen():
    assert is_court_issued(_lines("a", "b", "c", "d", "e", "f", "Wellington; [1990] NZCA 12"))


def test_a_court_name_followed_by_a_catchword_dash_marks_a_law_report():
    assert not is_court_issued(_lines("Court of Appeal", "Contract – formation – offer"))


def test_a_spaced_hyphen_is_a_catchword_dash_too():
    assert not is_court_issued(_lines("High Court", "Contract - formation"))


def test_a_court_name_with_no_catchword_is_taken_as_court_issued():
    assert is_court_issued(_lines("Court of Appeal", "plain line", "another line"))


def test_a_catchword_dash_six_lines_after_the_court_name_is_too_far():
    assert is_court_issued(_lines("Court of Appeal", "a", "b", "c", "d", "e", "x – y"))


def test_a_court_name_followed_by_of_is_not_a_report_head():
    assert is_court_issued(_lines("High Court of Somewhere", "x – y"))


def test_no_lines_is_court_issued():
    assert is_court_issued([])


def test_the_twelfth_line_is_searched_for_a_court_line_and_the_thirteenth_is_not():
    report = ["Supreme Court of New Zealand", "Wellington; [1990] NZCA 12"]
    court = "IN THE SUPREME COURT OF NEW ZEALAND"
    assert is_court_issued(_lines(*report, *["x"] * 9, court))      # the court line is the twelfth line
    assert not is_court_issued(_lines(*report, *["x"] * 10, court))  # the thirteenth


def test_the_sixth_line_is_searched_for_a_registry_and_citation_line():
    assert not is_court_issued(_lines("a", "b", "c", "d", "e", "Wellington; [1990] NZCA 12"))


def test_a_catchword_dash_on_the_fifth_line_after_the_court_name_counts():
    assert not is_court_issued(_lines("Court of Appeal", "a", "b", "c", "d", "x – y"))
