import pytest

from nzcaseparse.metadata.model import Metadata
from nzcaseparse.metadata.reasons_index import match_bare_name_index_entry, set_reasons_index
from tests.factories import make_doc, word

PANEL = ["Elias CJ", "McGrath", "William Young", "Glazebrook", "Arnold JJ"]


def _line(text, top, x0=113.0):
    return word(text, x0, top, width=len(text) * 6)


def _run(pages, coram=None):
    doc = make_doc(pages)
    md = Metadata()
    if coram:
        md.set("coram", coram)
    set_reasons_index(doc, md)
    return md


def _index(md):
    field = md.fields.get("reasons_index")
    return field.value if field else None


def _rows(*texts, top=100.0, step=20.0):
    return [_line(text, top + i * step) for i, text in enumerate(texts)]


# the rows


def test_each_row_of_the_index_is_an_entry_with_its_judges_and_first_paragraph():
    md = _run({1: _rows("Winkelmann CJ, Ellen France and Williams JJ [1]", "Glazebrook J [183]")})
    assert [(e["judges"], e["start_paragraph"]) for e in _index(md)] == [
        (["Winkelmann CJ", "Ellen France", "Williams JJ"], "1"), (["Glazebrook J"], "183")]


def test_an_entry_has_the_page_and_a_box_rounded_to_two_places():
    md = _run({1: [_line("Glazebrook J [1]", 100.1234)]})
    entry = _index(md)[0]
    assert entry["page"] == 1
    assert entry["bbox"] == (113.0, 100.12, 209.0, 113.92)


def test_the_field_is_boxed_on_the_rows():
    md = _run({1: _rows("Glazebrook J [1]", "Williams J [60]")})
    field = md.fields["reasons_index"]
    assert field.bbox == (113.0, 100.0, 113.0 + 16 * 6, 120.0 + 12 * 1.15)


def test_a_summary_of_reasons_row_is_an_entry():
    md = _run({1: _rows("Summary of Reasons [1]", "Glazebrook J [20]")})
    assert [e["judges"] for e in _index(md)] == [["Summary of Reasons"], ["Glazebrook J"]]


def test_a_range_row_gives_its_first_paragraph():
    assert _index(_run({1: _rows("Glazebrook J [1]-[64]")}))[0]["start_paragraph"] == "1"


def test_a_page_with_no_row_leaves_the_field_unverified():
    md = _run({1: _rows("An ordinary line", "Another line")})
    assert _index(md) is None
    assert "reasons_index" in md.unverified


# where a run starts and ends


def test_lines_before_the_first_row_are_passed_over():
    md = _run({1: _rows("REASONS", "Para No", "Introduction [1]", "Glazebrook J [1]", "Williams J [60]")})
    assert [e["judges"] for e in _index(md)] == [["Glazebrook J"], ["Williams J"]]


def test_the_first_line_that_is_not_a_row_ends_the_run():
    md = _run({1: _rows("Glazebrook J [1]", "Williams J [60]", "Some other line", "Arnold J [90]")})
    assert [e["judges"] for e in _index(md)] == [["Glazebrook J"], ["Williams J"]]


def test_the_run_does_not_carry_on_to_the_next_page():
    md = _run({1: _rows("Glazebrook J [1]"), 2: _rows("Williams J [60]")})
    assert [e["judges"] for e in _index(md)] == [["Glazebrook J"]]


def test_the_first_page_that_has_a_row_is_the_only_one_read():
    md = _run({1: _rows("A plain page"), 2: _rows("Glazebrook J [1]"), 3: _rows("Williams J [60]")})
    assert [(e["page"], e["judges"]) for e in _index(md)] == [(2, ["Glazebrook J"])]


def test_only_the_first_five_pages_are_read():
    pages = {n: _rows("A plain page") for n in range(1, 6)}
    pages[6] = _rows("Glazebrook J [1]")
    assert _index(_run(pages)) is None


def test_a_pinpoint_a_few_points_off_its_judges_is_merged_into_the_row():
    elements = [_line("Glazebrook J", 100.0), word("[1]", 500.0, 103.0, width=24)]
    assert [e["judges"] for e in _index(_run({1: elements}))] == [["Glazebrook J"]]


# a row with no judge suffix, inside a running index


def test_a_bare_name_on_the_panel_is_a_row_once_the_index_is_running():
    md = _run({1: _rows("Elias CJ [1]", "William Young [110]")}, coram=PANEL)
    assert [(e["judges"], e["start_paragraph"]) for e in _index(md)] == [(["Elias CJ"], "1"), (["William Young"], "110")]


def test_a_bare_name_does_not_open_an_index():
    assert _index(_run({1: _rows("William Young [110]")}, coram=PANEL)) is None


def test_a_bare_name_is_not_a_row_on_the_page_after_the_run_broke():
    md = _run({1: _rows("Elias CJ [1]", "A break", "William Young [110]")}, coram=PANEL)
    assert [e["judges"] for e in _index(md)] == [["Elias CJ"]]


def test_a_bare_name_is_not_a_row_when_the_run_has_not_started_on_its_own_page():
    md = _run({1: _rows("William Young [110]", "Elias CJ [1]")}, coram=PANEL)
    assert [e["judges"] for e in _index(md)] == [["Elias CJ"]]


def test_a_bare_name_is_not_a_row_with_no_coram():
    md = _run({1: _rows("Elias CJ [1]", "William Young [110]")})
    assert [e["judges"] for e in _index(md)] == [["Elias CJ"]]


# match_bare_name_index_entry


@pytest.mark.parametrize("text, expected", [
    ("William Young [110]", (["William Young"], "110")),
    ("william young [110]", (["william young"], "110")),
    ("McGrath and Glazebrook [5]", (["McGrath", "Glazebrook"], "5")),
    ("McGrath, Glazebrook and Elias [5]", (["McGrath", "Glazebrook", "Elias"], "5")),
    ("Elias [1234]", (["Elias"], "1234")),
])
def test_a_row_naming_only_panel_members_is_a_bare_name_row(text, expected):
    assert match_bare_name_index_entry(text, PANEL) == expected


@pytest.mark.parametrize("text", [
    "Introduction [1]", "William Young and Someone Else [110]", "William Young", "William Young [12345]",
    "William Young [110] more", " [110]"])
def test_other_rows_are_not_bare_name_rows(text):
    assert match_bare_name_index_entry(text, PANEL) is None


def test_no_coram_means_no_bare_name_row():
    assert match_bare_name_index_entry("William Young [110]", None) is None
    assert match_bare_name_index_entry("William Young [110]", []) is None


def test_a_panel_entry_loses_its_judge_suffix_whatever_its_case():
    assert match_bare_name_index_entry("Arnold [1]", ["arnold jj"]) == (["Arnold"], "1")
    assert match_bare_name_index_entry("Arnold [1]", ["Arnold CJ"]) == (["Arnold"], "1")
    assert match_bare_name_index_entry("Arnold [1]", ["Arnold J"]) == (["Arnold"], "1")
    assert match_bare_name_index_entry("Arnold [1]", ["Arnold P"]) is None


# survivors of the first mutation run


def test_a_bare_name_row_may_have_no_space_before_its_bracket():
    assert match_bare_name_index_entry("William Young[110]", PANEL) == (["William Young"], "110")


def test_the_word_and_between_names_may_be_in_capitals():
    assert match_bare_name_index_entry("McGrath AND Glazebrook [5]", PANEL) == (["McGrath", "Glazebrook"], "5")


def test_the_word_and_inside_a_name_does_not_split_it():
    assert match_bare_name_index_entry("Anderson [5]", ["Anderson J"]) == (["Anderson"], "5")


def test_a_name_that_only_ends_in_the_letter_j_keeps_it():
    assert match_bare_name_index_entry("Raj [1]", ["Raj"]) == (["Raj"], "1")


def test_a_panel_member_with_a_capital_j_inside_the_name_is_matched_whole():
    assert match_bare_name_index_entry("William Jones [1]", ["William Jones J"]) == (["William Jones"], "1")


def test_a_row_and_a_panel_member_with_spaces_round_them_are_matched():
    assert match_bare_name_index_entry("  William Young [110]  ", ["William Young J "]) == (["William Young"], "110")


def test_an_empty_name_in_a_row_is_dropped_and_not_looked_up():
    assert match_bare_name_index_entry("William Young, [110]", PANEL) == (["William Young"], "110")


def test_the_fifth_page_is_read():
    pages = {n: _rows("A plain page") for n in range(1, 5)}
    pages[5] = _rows("Glazebrook J [1]")
    assert _index(_run(pages))[0]["page"] == 5


def test_a_blank_line_inside_the_index_does_not_end_the_run():
    elements = _rows("Glazebrook J [1]") + [_line("", 120.0)] + _rows("Williams J [60]", top=140.0)
    assert [e["judges"] for e in _index(_run({1: elements}))] == [["Glazebrook J"], ["Williams J"]]


def test_each_entry_keeps_its_row_as_printed():
    md = _run({2: _rows("Winkelmann CJ, O'Regan, Williams and Kós JJ [1]", "Glazebrook J [271]")})
    assert [e["text"] for e in _index(md)] == ["Winkelmann CJ, O'Regan, Williams and Kós JJ [1]", "Glazebrook J [271]"]


def test_the_printed_heading_lines_above_the_first_row_are_kept_on_the_first_entry_only():
    md = _run({2: _rows("REASONS", "Para No", "Smith J [1]", "Jones J [9]")})
    first, second = _index(md)
    assert first["heading"] == ["REASONS", "Para No"] and "heading" not in second


def test_an_index_with_no_printed_heading_has_none_recorded():
    md = _run({2: _rows("Table of Contents", "Smith J [1]", "Jones J [9]")})
    assert "heading" not in _index(md)[0]
