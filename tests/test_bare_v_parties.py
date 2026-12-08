from nzcaseparse.layout import Line
from nzcaseparse.metadata.bare_v_parties import BARE_V_LINE, last_heading_line_index, parse_bare_v_parties
from tests.factories import word

COURT = "IN THE SUPREME COURT OF NEW ZEALAND"
CITATION = "[2005] NZSC 1"


def _lines(*rows, size=12.0, pitch=14.0):
    """Lines from rows, each a text at the name column or None for a blank line's worth of space."""
    lines, top = [], 100.0
    for row in rows:
        if row is None:
            top += pitch
            continue
        lines.append(Line(page=1, elements=[word(row, 250.0, top, size=size, width=len(row) * 6)]))
        top += pitch
    return lines


def _parse(*rows):
    return parse_bare_v_parties(_lines(*rows))


def _pairs(result):
    return [(p["name"], p["role"]) for p in result.parties]


# -- the lone "v" line ------------------------------------------------------------

def test_a_lone_v_with_or_without_a_full_stop_is_the_bare_v_line():
    assert all(BARE_V_LINE.match(text) for text in ("v", "V", "v.", "V."))


def test_a_v_inside_text_is_not_the_bare_v_line():
    assert not any(BARE_V_LINE.match(text) for text in ("v Smith", "vs", "versus", "Smith v", ""))


# -- the last heading line --------------------------------------------------------

def test_the_last_heading_line_is_the_last_court_citation_or_file_number_line_before_the_limit():
    lines = _lines(COURT, "SC 12/2005", CITATION, "ALPHA", "v", "BETA")
    assert last_heading_line_index(lines, 4) == 2


def test_a_te_reo_court_name_between_the_court_and_the_citation_is_skipped_by_position():
    lines = _lines(COURT, "I TE KŌTI MANA NUI O AOTEAROA", CITATION, "ALPHA", "v", "BETA")
    assert last_heading_line_index(lines, 4) == 2


def test_a_lower_court_citation_is_a_heading_line():
    assert last_heading_line_index(_lines("IN THE DISTRICT COURT", "[2024] NZDC 12", "ALPHA", "v"), 3) == 1


def test_a_file_number_after_the_citation_is_the_last_heading_line():
    assert last_heading_line_index(_lines(COURT, CITATION, "SC 12/2005", "ALPHA", "v"), 4) == 2


def test_a_misprinted_citation_line_is_a_heading_line():
    assert last_heading_line_index(_lines("2005 NZSC 63", "ALPHA", "v"), 2) == 0


def test_an_initial_with_an_earlier_registry_number_is_a_name_and_not_a_heading_line():
    assert last_heading_line_index(_lines(COURT, "K (CA 644/2008)", "v"), 2) == 0


def test_with_no_heading_line_the_index_is_minus_one():
    assert last_heading_line_index(_lines("ALPHA", "v", "BETA"), 1) == -1


def test_lines_from_the_limit_on_are_not_looked_at():
    assert last_heading_line_index(_lines("ALPHA", "v", CITATION), 2) == -1


# -- the parties ------------------------------------------------------------------

def test_a_name_a_v_line_and_a_name_give_two_parties_with_no_role():
    result = _parse(COURT, CITATION, "ALPHA LIMITED", "v", "BETA COUNCIL", "Counsel: A for Appellant")
    assert _pairs(result) == [("ALPHA LIMITED", ""), ("BETA COUNCIL", "")]
    assert (result.side_one_count, result.side_one_role_missing, result.side_two_role_missing) == (1, True, True)


def test_the_names_start_after_the_last_heading_line():
    result = _parse(COURT, "I TE KŌTI MANA NUI O AOTEAROA", "SC 12/2005", CITATION, "ALPHA", "v", "BETA")
    assert _pairs(result) == [("ALPHA", ""), ("BETA", "")]
    assert [line.text for line in result.lines] == ["ALPHA", "BETA"]


def test_a_name_that_wraps_over_lines_is_one_name():
    result = _parse(CITATION, "THE ATTORNEY-GENERAL", "OF NEW ZEALAND", "v", "ALPHA")
    assert _pairs(result) == [("THE ATTORNEY-GENERAL OF NEW ZEALAND", ""), ("ALPHA", "")]
    assert result.side_one_count == 1


def test_names_set_apart_by_a_blank_line_are_separate_parties_on_the_same_side():
    result = _parse(CITATION, "ALPHA", None, "GAMMA", "v", "BETA")
    assert _pairs(result) == [("ALPHA", ""), ("GAMMA", ""), ("BETA", "")]
    assert result.side_one_count == 2


def test_names_stacked_with_no_blank_line_fuse_into_one_party():
    result = _parse(CITATION, "ALPHA", "GAMMA", "v", "BETA")
    assert _pairs(result) == [("ALPHA GAMMA", ""), ("BETA", "")]


def test_a_role_line_under_each_name_gives_both_sides_a_role():
    result = _parse(CITATION, "ALPHA", "Applicant", "v", "BETA", "Respondent", "Counsel: x")
    assert _pairs(result) == [("ALPHA", "Applicant"), ("BETA", "Respondent")]
    assert (result.side_one_role_missing, result.side_two_role_missing) == (False, False)
    assert [line.text for line in result.lines] == ["ALPHA", "BETA", "Applicant", "Respondent"]


def test_only_the_side_with_a_role_line_is_filled_in():
    result = _parse(CITATION, "ALPHA", "Applicant", "v", "BETA", "Counsel: x")
    assert _pairs(result) == [("ALPHA", "Applicant"), ("BETA", "")]
    assert (result.side_one_role_missing, result.side_two_role_missing) == (False, True)


def test_a_role_shared_by_two_names_on_a_side_goes_to_each():
    result = _parse(CITATION, "ALPHA", None, "GAMMA", "Appellants", "v", "BETA")
    assert _pairs(result) == [("ALPHA", "Appellants"), ("GAMMA", "Appellants"), ("BETA", "")]


def test_a_name_with_an_earlier_registry_number_is_a_party():
    result = _parse(COURT, "K (CA 644/2008)", "v", "THE QUEEN")
    assert _pairs(result) == [("K (CA 644/2008)", ""), ("THE QUEEN", "")]


# -- where the second side ends ------------------------------------------------------

def test_the_second_side_ends_at_a_primary_label():
    result = _parse(CITATION, "ALPHA", "v", "BETA", "Hearing: 3 May 2005", "NOT A PARTY")
    assert _pairs(result) == [("ALPHA", ""), ("BETA", "")]


def test_a_label_in_any_case_ends_the_second_side():
    result = _parse(CITATION, "ALPHA", "v", "BETA", "counsel: A for Appellant")
    assert _pairs(result) == [("ALPHA", ""), ("BETA", "")]


def test_the_second_side_ends_at_a_decision_on_the_papers_note():
    result = _parse(CITATION, "ALPHA", "v", "BETA", "On the papers")
    assert _pairs(result) == [("ALPHA", ""), ("BETA", "")]


def test_the_second_side_ends_at_any_other_word_and_colon_label():
    result = _parse(CITATION, "ALPHA", "v", "BETA", "Sentencing: 4 November 2022")
    assert _pairs(result) == [("ALPHA", ""), ("BETA", "")]


# -- no bare-v block ------------------------------------------------------------------

def test_with_no_v_line_there_are_no_parties():
    assert _parse(COURT, CITATION, "ALPHA", "BETA").parties == []


def test_with_nothing_between_the_heading_and_the_v_line_there_are_no_parties():
    assert _parse(COURT, CITATION, "v", "BETA").parties == []


def test_a_first_side_that_is_only_a_role_line_gives_no_parties():
    assert _parse(CITATION, "Applicant", "v", "BETA").parties == []


def test_a_v_line_with_no_second_side_gives_no_parties():
    result = _parse(CITATION, "ALPHA", "v", "Counsel: A for Appellant")
    assert (result.parties, result.lines, result.side_one_count) == ([], [], 0)


def test_the_first_v_line_is_the_split():
    result = _parse(CITATION, "ALPHA", "v", "BETA", None, "v", "GAMMA")
    assert _pairs(result)[0] == ("ALPHA", "")


def test_parties_read_from_a_bare_v_layout_record_that_the_connector_was_v():
    result = _parse("ALPHA LIMITED", None, "v", None, "BETA LIMITED")
    assert [p["connector"] for p in result.parties] == ["v", "v"]
