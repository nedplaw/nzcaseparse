from nzcaseparse.layout import Line
from nzcaseparse.metadata.parties import parse_parties
from tests.factories import word

KEYWORD_X = 181.0
NAME_X = 250.0


def _lines(*rows, size=12.0, pitch=14.0):
    """Lines from rows: a text (at the name column), a (text, x0) pair, a (text, x0, page) triple, or None for
    a blank line's worth of space. A row on a new page starts at the top of it."""
    lines, top, current_page = [], 100.0, 1
    for row in rows:
        if row is None:
            top += pitch
            continue
        text, x0, page = (row, NAME_X, 1) if isinstance(row, str) else (row if len(row) == 3 else (*row, 1))
        if page != current_page:
            current_page, top = page, 60.0
        lines.append(Line(page=page, elements=[word(text, x0, top, size=size, width=len(text) * 6, page=page)]))
        top += pitch
    return lines


def _kw(text):
    return (text, KEYWORD_X)


def _parse(*rows, **kwargs):
    return parse_parties(_lines(*rows, **kwargs))


def _pairs(scan):
    return [(p["name"], p["role"]) for p in scan.parties]


# -- BETWEEN / AND blocks --------------------------------------------------------

def test_a_between_block_gives_each_party_its_role():
    scan = _parse(_kw("BETWEEN KHOI VAN NGUYEN"), "Appellant", _kw("AND"), "THE MINISTER OF IMMIGRATION", "Respondent")
    assert _pairs(scan) == [("KHOI VAN NGUYEN", "Appellant"), ("THE MINISTER OF IMMIGRATION", "Respondent")]


def test_the_name_may_start_on_the_line_after_the_keyword():
    scan = _parse(_kw("BETWEEN"), "KHOI VAN NGUYEN", "Appellant")
    assert _pairs(scan) == [("KHOI VAN NGUYEN", "Appellant")]


def test_a_name_that_wraps_over_lines_is_one_name():
    scan = _parse(_kw("BETWEEN"), "THE ATTORNEY-GENERAL ON BEHALF", "OF THE POLICE", "Respondent")
    assert _pairs(scan) == [("THE ATTORNEY-GENERAL ON BEHALF OF THE POLICE", "Respondent")]


def test_and_between_opens_the_chain_like_between():
    scan = _parse(_kw("AND BETWEEN ALPHA LIMITED"), "Appellant", _kw("AND"), "BETA LIMITED", "Respondent")
    assert _pairs(scan) == [("ALPHA LIMITED", "Appellant"), ("BETA LIMITED", "Respondent")]


def test_the_lines_that_made_the_parties_are_returned_names_then_role():
    scan = _parse(_kw("BETWEEN ALPHA LIMITED"), "Appellant", _kw("AND BETA LIMITED"), "Respondent")
    assert [line.text for line in scan.lines] == ["ALPHA LIMITED", "Appellant", "BETA LIMITED", "Respondent"]


def test_the_boxes_of_a_party_that_wraps_are_the_lines_it_was_read_from():
    rows = _lines(_kw("BETWEEN"), "THE ATTORNEY-GENERAL", "OF NEW ZEALAND", "Respondent")
    scan = parse_parties(rows)
    assert scan.lines == rows[1:]


def test_an_and_far_right_of_the_keyword_column_is_part_of_a_name():
    scan = _parse(_kw("BETWEEN SMITH"), ("AND JONES", 316.0), "Appellant")
    assert _pairs(scan) == [("SMITH AND JONES", "Appellant")]


def test_an_and_before_any_between_does_not_open_a_block():
    scan = _parse(_kw("AND ELEVEN OF THE FAMILY COURT ACT"), _kw("BETWEEN ALPHA LIMITED"), "Appellant")
    assert _pairs(scan) == [("ALPHA LIMITED", "Appellant")]


def test_the_keyword_column_is_measured_from_between_not_from_a_later_and():
    scan = _parse(_kw("BETWEEN ALPHA LIMITED"), "Appellant", ("AND BETA LIMITED", KEYWORD_X + 15.0), "Respondent",
                  ("AND GAMMA LIMITED", KEYWORD_X + 30.0), "Respondent")
    assert _pairs(scan) == [("ALPHA LIMITED", "Appellant"), ("BETA LIMITED", "Respondent"),
                            ("AND GAMMA LIMITED", "Respondent")]


def test_a_between_block_wins_over_an_earlier_re_block():
    scan = _parse(_kw("RE SOMEONE ELSE"), "Applicant", _kw("BETWEEN ALPHA LIMITED"), "Appellant")
    assert _pairs(scan) == [("ALPHA LIMITED", "Appellant")]


def test_a_consolidated_appeal_lists_a_repeated_party_once():
    scan = _parse(_kw("BETWEEN ALPHA LIMITED"), "Appellant", _kw("AND BETA LIMITED"), "Respondent",
                  _kw("BETWEEN ALPHA LIMITED"), "Appellant", _kw("AND BETA LIMITED"), "Respondent")
    assert _pairs(scan) == [("ALPHA LIMITED", "Appellant"), ("BETA LIMITED", "Respondent")]


def test_a_party_repeated_with_other_punctuation_is_the_same_party():
    scan = _parse(_kw("BETWEEN ALPHA, LIMITED"), "Appellant", _kw("BETWEEN ALPHA LIMITED"), "Appellant")
    assert _pairs(scan) == [("ALPHA, LIMITED", "Appellant")]


# -- Re blocks -------------------------------------------------------------------

def test_a_re_block_names_a_single_applicant():
    scan = _parse(("RE SANDY ZHUJUN DAI", KEYWORD_X), "Applicant")
    assert _pairs(scan) == [("SANDY ZHUJUN DAI", "Applicant")]


def test_text_before_any_keyword_is_not_a_party():
    scan = _parse("SOME BANNER TEXT", "More text", _kw("BETWEEN ALPHA LIMITED"), "Appellant")
    assert _pairs(scan) == [("ALPHA LIMITED", "Appellant")]


def test_no_lines_give_no_parties():
    scan = parse_parties([])
    assert (scan.parties, scan.lines, scan.pending_group) == ([], [], [])


# -- roles -----------------------------------------------------------------------

def test_an_ordinal_role_is_kept_as_printed():
    scan = _parse(_kw("BETWEEN ALPHA LIMITED"), "First Appellant", _kw("AND BETA LIMITED"), "Second Appellant")
    assert _pairs(scan) == [("ALPHA LIMITED", "First Appellant"), ("BETA LIMITED", "Second Appellant")]


def test_a_compound_role_gives_each_name_its_own_ordinal():
    scan = _parse(_kw("BETWEEN ALPHA LIMITED"), None, "BETA LIMITED", "Second and Third Appellants")
    assert _pairs(scan) == [("ALPHA LIMITED", "Second Appellant"), ("BETA LIMITED", "Third Appellant")]


def test_a_compound_role_over_one_fused_name_splits_it_at_and():
    scan = _parse(_kw("BETWEEN ALPHA LIMITED AND BETA LIMITED"), "Second and Third Respondents")
    assert _pairs(scan) == [("ALPHA LIMITED", "Second Respondent"), ("BETA LIMITED", "Third Respondent")]


def test_a_fused_name_split_into_two_parties_is_one_line_read_once():
    scan = _parse(_kw("BETWEEN ALPHA LIMITED AND BETA LIMITED"), "Second and Third Respondents")
    assert [line.text for line in scan.lines] == ["ALPHA LIMITED AND BETA LIMITED", "Second and Third Respondents"]


def test_a_compound_role_over_two_names_is_never_split_into_a_third():
    scan = _parse(_kw("BETWEEN A LTD, B LTD, C LTD"), None, "D LTD", "Second, Third and Fourth Appellants")
    assert _pairs(scan) == [("A LTD, B LTD, C LTD", "Second, Third and Fourth Appellants"),
                            ("D LTD", "Second, Third and Fourth Appellants")]


def test_a_compound_role_that_does_not_fit_the_names_is_kept_whole():
    scan = _parse(_kw("BETWEEN ALPHA LIMITED"), "Second and Third Respondents")
    assert _pairs(scan) == [("ALPHA LIMITED", "Second and Third Respondents")]


def test_one_shared_role_label_closes_every_name_in_the_block():
    scan = _parse(_kw("BETWEEN ALPHA LIMITED"), None, "BETA LIMITED", None, "GAMMA LIMITED", "Applicants")
    assert _pairs(scan) == [("ALPHA LIMITED", "Applicants"), ("BETA LIMITED", "Applicants"), ("GAMMA LIMITED", "Applicants")]


def test_a_new_page_starts_a_new_name():
    scan = _parse(_kw("BETWEEN ALPHA LIMITED"), ("BETA LIMITED", NAME_X, 2), ("Applicants", NAME_X, 2))
    assert _pairs(scan) == [("ALPHA LIMITED", "Applicants"), ("BETA LIMITED", "Applicants")]


def test_the_gap_between_names_is_measured_against_font_size():
    scan = _parse(_kw("BETWEEN ALPHA LIMITED"), "BETA LIMITED", "Respondent", size=12.0, pitch=13.0)
    assert _pairs(scan) == [("ALPHA LIMITED BETA LIMITED", "Respondent")]


def test_an_ordinal_list_wrapped_onto_its_own_line_is_held_for_the_noun():
    scan = _parse(_kw("BETWEEN ALPHA LIMITED"), None, "BETA LIMITED", "Second, Third", "Respondents")
    assert _pairs(scan) == [("ALPHA LIMITED", "Second Respondent"), ("BETA LIMITED", "Third Respondent")]


def test_an_ordinal_list_with_no_noun_after_it_is_part_of_the_name():
    scan = _parse(_kw("BETWEEN ALPHA LIMITED"), "Second, Third", "BETA LIMITED", "Respondent")
    assert _pairs(scan) == [("ALPHA LIMITED Second, Third BETA LIMITED", "Respondent")]


def test_a_role_that_wraps_before_its_last_noun_is_joined():
    scan = _parse(_kw("BETWEEN ALPHA LIMITED"), "Second Plaintiff/Second Counterclaim", "Defendant")
    assert _pairs(scan) == [("ALPHA LIMITED", "Second Plaintiff/Second Counterclaim Defendant")]
    assert [line.text for line in scan.lines] == ["ALPHA LIMITED", "Second Plaintiff/Second Counterclaim", "Defendant"]


def test_a_first_half_is_joined_to_the_next_line_only_when_that_line_is_a_bare_noun():
    scan = _parse(_kw("BETWEEN ALPHA LIMITED"), "Second", "Appellant in CP17/01")
    assert _pairs(scan) == [("ALPHA LIMITED Second", "Appellant in CP17/01")]


def test_a_qualifier_tail_is_not_read_again_as_a_name():
    scan = _parse(_kw("BETWEEN ALPHA LIMITED"), "Appellants/Respondents in strike out", "application", "Respondent")
    assert _pairs(scan) == [("ALPHA LIMITED", "Appellants/Respondents in strike out application")]


def test_a_role_ending_in_and_is_not_joined_to_a_line_that_is_no_role():
    scan = _parse(_kw("BETWEEN ALPHA LIMITED"), "First Applicant in SC 42/2025 and", "Hearing: 3 May 2013")
    assert _pairs(scan) == [("ALPHA LIMITED", "First Applicant in SC 42/2025 and")]


def test_a_role_line_with_no_name_before_it_is_not_one_of_the_lines_read():
    scan = _parse(_kw("BETWEEN ALPHA LIMITED"), "Appellant", "Appellant")
    assert [line.text for line in scan.lines] == ["ALPHA LIMITED", "Appellant"]


def test_the_second_line_of_a_wrapped_role_is_not_taken_for_a_name():
    scan = _parse(_kw("BETWEEN ALPHA LIMITED"), "Second Plaintiff/Second Counterclaim", "Defendant", _kw("AND BETA LIMITED"), "Respondent")
    assert _pairs(scan)[1] == ("BETA LIMITED", "Respondent")


def test_a_role_qualifier_that_wraps_is_joined():
    scan = _parse(_kw("BETWEEN ALPHA LIMITED"), "Appellants/Respondents in strike out", "application")
    assert _pairs(scan) == [("ALPHA LIMITED", "Appellants/Respondents in strike out application")]


def test_a_role_ending_in_and_takes_the_role_on_the_next_line():
    scan = _parse(_kw("BETWEEN ALPHA LIMITED"), "First Applicant in SC 42/2025 and", "Second Applicant in SC 49/2025")
    assert _pairs(scan) == [("ALPHA LIMITED", "First Applicant in SC 42/2025 and Second Applicant in SC 49/2025")]


# -- what ends or interrupts a block -----------------------------------------------

def test_a_label_ends_the_party_block():
    scan = _parse(_kw("BETWEEN ALPHA LIMITED"), "Appellant", "Hearing: 3 May 2013", _kw("AND BETA LIMITED"), "Respondent")
    assert _pairs(scan) == [("ALPHA LIMITED", "Appellant")]


def test_a_decision_on_the_papers_note_is_never_a_name():
    scan = _parse(_kw("BETWEEN ALPHA LIMITED"), "On the papers", "Appellant")
    assert _pairs(scan) == [("ALPHA LIMITED", "Appellant")]


def test_a_line_well_left_of_the_keyword_column_is_not_party_text():
    scan = _parse(_kw("BETWEEN ALPHA LIMITED"), ("RUNNING FOOTER TEXT", 113.0), "Appellant")
    assert _pairs(scan) == [("ALPHA LIMITED", "Appellant")]


def test_a_line_a_little_left_of_the_keyword_column_is_still_a_name_line():
    scan = _parse(_kw("BETWEEN ALPHA"), ("LIMITED", KEYWORD_X - 9.0), "Appellant")
    assert _pairs(scan) == [("ALPHA LIMITED", "Appellant")]


def test_an_under_line_is_not_a_name():
    scan = _parse(("IN THE MATTER OF AN APPLICATION BY ALPHA LIMITED", KEYWORD_X), ("UNDER THE COMPANIES ACT 1993", KEYWORD_X),
                  _kw("BETWEEN BETA LIMITED"), "Appellant")
    assert _pairs(scan) == [("BETA LIMITED", "Appellant")]


def test_an_under_line_inside_a_name_still_waiting_for_its_role_is_part_of_it():
    scan = _parse(_kw("BETWEEN SELECTION BODY ESTABLISHED"), "UNDER THE LOCAL GOVERNMENT", "ACT 2009", "Respondent")
    assert _pairs(scan) == [("SELECTION BODY ESTABLISHED UNDER THE LOCAL GOVERNMENT ACT 2009", "Respondent")]


# -- IN THE MATTER and IN THE ESTATE clauses -----------------------------------------

def test_an_in_the_matter_clause_opens_a_block_closed_by_a_role():
    scan = _parse(_kw("IN THE MATTER OF SOLICITOR-GENERAL'S REFERENCE (NO 1 OF 2024)"), "Referrer")
    assert _pairs(scan) == [("SOLICITOR-GENERAL'S REFERENCE (NO 1 OF 2024)", "Referrer")]


def test_a_lower_case_subject_is_dropped_when_an_applicant_is_named_after_it():
    scan = _parse(_kw("IN THE MATTER of a solicitor's undertaking"), None, "JANE SMITH", "Applicant")
    assert _pairs(scan) == [("JANE SMITH", "Applicant")]


def test_a_lower_case_subject_stays_when_nothing_else_is_named():
    scan = _parse(_kw("IN THE MATTER of a solicitor's undertaking"), "Applicant")
    assert _pairs(scan) == [("a solicitor's undertaking", "Applicant")]


def test_an_in_the_estate_clause_is_a_subject_too():
    scan = _parse(_kw("IN THE ESTATE OF THE LATE JOHN BROWN"), None, "JANE SMITH", "Applicant")
    assert _pairs(scan) == [("JANE SMITH", "Applicant")]


def test_application_by_boilerplate_is_cut_from_the_name():
    scan = _parse(_kw("IN THE MATTER OF an application by RAEWYN WELLS for an order that"), "Applicant")
    assert _pairs(scan) == [("RAEWYN WELLS", "Applicant")]


def test_the_applicant_is_the_capitals_after_by_wherever_the_by_comes():
    scan = _parse(_kw("IN THE MATTER OF the application for a declaration"), "of validity by LYNDA SMART and", "OTHERS", "Applicants")
    assert _pairs(scan)[0][1] == "Applicants"
    assert _pairs(scan)[0][0].startswith("LYNDA SMART")


def test_a_second_in_the_matter_clause_restarts_the_block():
    scan = _parse(_kw("IN THE MATTER OF THE TRUSTS ACT 2019"), _kw("AND IN THE MATTER OF AN APPLICATION BY JANE SMITH"), "Applicant")
    assert _pairs(scan) == [("JANE SMITH", "Applicant")]


def test_a_clause_inside_a_between_chain_opens_a_block_only_after_the_last_party_has_closed():
    scan = _parse(_kw("BETWEEN ALPHA LIMITED"), "Appellant", _kw("IN THE MATTER OF BETA LIMITED"), "Respondent")
    assert _pairs(scan) == [("ALPHA LIMITED", "Appellant"), ("BETA LIMITED", "Respondent")]


def test_a_clause_while_a_between_name_is_still_open_is_part_of_the_name():
    scan = _parse(_kw("BETWEEN ALPHA LIMITED"), _kw("IN THE MATTER OF BETA LIMITED"), "Respondent")
    assert _pairs(scan) == [("ALPHA LIMITED IN THE MATTER OF BETA LIMITED", "Respondent")]


def test_an_and_at_the_clause_column_joins_names_when_there_is_no_between():
    scan = _parse(_kw("IN THE ESTATE OF BJE (deceased)"), _kw("AND BRA and GLL"), "Applicants")
    assert _pairs(scan) == [("BRA and GLL", "Applicants")]


def test_an_and_in_the_name_column_after_a_clause_is_part_of_the_clause():
    scan = _parse(_kw("IN THE MATTER OF THE FILM ACT"), ("and Publications Classification Act 1993", NAME_X), "Applicant")
    assert _pairs(scan)[0][1] == "Applicant"
    assert "Publications" in _pairs(scan)[0][0]


def test_ex_parte_names_the_applicant_and_drops_the_subject():
    scan = _parse(_kw("IN THE MATTER of a solicitor's undertaking"), _kw("EX PARTE RICHARD SPROTT"), "Applicant")
    assert _pairs(scan) == [("RICHARD SPROTT", "Applicant")]


def test_ex_parte_on_its_own_line_takes_the_name_from_the_next_line():
    scan = _parse(_kw("IN THE MATTER of a solicitor's undertaking"), _kw("EX PARTE"), "RICHARD SPROTT", "Applicant")
    assert _pairs(scan) == [("RICHARD SPROTT", "Applicant")]


def test_ex_parte_is_not_a_keyword_inside_a_between_chain():
    scan = _parse(_kw("BETWEEN ALPHA LIMITED"), _kw("EX PARTE BETA LIMITED"), "Respondent")
    assert _pairs(scan) == [("ALPHA LIMITED EX PARTE BETA LIMITED", "Respondent")]


# -- a block no role closes ---------------------------------------------------------------

def test_a_re_block_with_no_role_is_returned_as_a_pending_group():
    scan = _parse(_kw("RE SANDY ZHUJUN DAI"), "Hearing: 3 May 2013")
    assert scan.parties == []
    assert [line.text for line in scan.pending_group] == ["SANDY ZHUJUN DAI"]


def test_the_pending_group_stops_at_the_first_line_with_no_capitals():
    scan = _parse(_kw("IN THE MATTER OF Application by VINCENT ROSS SIEMER"), "to vary suppression orders", "Hearing: 3 May 2013")
    assert [line.text for line in scan.pending_group] == ["VINCENT ROSS SIEMER"]


def test_a_pending_group_with_a_lower_case_connector_keeps_both_halves_of_the_name():
    scan = _parse(_kw("RE NOTTINGHAM"), "and ROBERT EARLE", "Hearing: 3 May 2013")
    assert [line.text for line in scan.pending_group] == ["NOTTINGHAM", "and ROBERT EARLE"]


def test_an_application_by_block_with_no_role_gives_the_applicant_as_one_boxed_line():
    scan = _parse(_kw("IN THE MATTER OF an application by"), "TREVOR DOUGLAS WALSH and", "CHRISTOPHER JOHN", "SIMPSON for an order", "Hearing: 3 May 2013")
    assert [line.text for line in scan.pending_group] == ["TREVOR DOUGLAS WALSH and CHRISTOPHER JOHN SIMPSON"]


def test_a_between_block_with_no_role_is_never_a_pending_group():
    scan = _parse(_kw("BETWEEN ALPHA LIMITED"), "Hearing: 3 May 2013")
    assert scan.pending_group == []
    assert scan.parties == []


def test_a_block_that_a_role_closes_has_no_pending_group():
    scan = _parse(_kw("RE SANDY ZHUJUN DAI"), "Applicant")
    assert scan.pending_group == []


def test_an_in_the_matter_line_after_the_labels_does_not_open_a_block():
    scan = _parse(_kw("BETWEEN ALPHA LIMITED"), "Appellant", "Hearing: 3 May 2013", _kw("IN THE MATTER OF BETA LIMITED"), "Respondent")
    assert _pairs(scan) == [("ALPHA LIMITED", "Appellant")]


def test_a_lower_case_and_at_the_clause_column_is_part_of_the_clause():
    scan = _parse(_kw("IN THE MATTER OF THE FILM ACT"), _kw("and Publications Classification Act 1993"), "Applicant")
    assert _pairs(scan) == [("THE FILM ACT and Publications Classification Act 1993", "Applicant")]


def test_a_capitalised_and_in_the_name_column_is_part_of_the_clause():
    scan = _parse(_kw("IN THE MATTER OF THE FILM ACT"), ("AND PUBLICATIONS ACT", NAME_X), "Applicant")
    assert _pairs(scan) == [("THE FILM ACT AND PUBLICATIONS ACT", "Applicant")]


def test_ex_parte_drops_a_capitalised_clause_that_came_before_it():
    scan = _parse(_kw("IN THE MATTER OF ROCKY PEAKS CONTRACTING LIMITED"), _kw("EX PARTE RICHARD SPROTT"), "Applicant")
    assert _pairs(scan) == [("RICHARD SPROTT", "Applicant")]


def test_an_applicant_after_by_is_cut_at_for_when_the_clause_is_only_one_line():
    scan = _parse(_kw("IN THE MATTER OF an application by TREVOR DOUGLAS WALSH for an order that"), "Hearing: 3 May 2013")
    assert [line.text for line in scan.pending_group] == ["TREVOR DOUGLAS WALSH"]


def test_an_applicant_name_that_ends_in_a_number_is_not_taken_as_the_applicant():
    scan = _parse(_kw("IN THE MATTER OF an application by ACME LIMITED"), "65", "Hearing: 3 May 2013")
    assert [line.text for line in scan.pending_group] == ["ACME LIMITED"]


def test_a_subject_is_dropped_from_the_pending_group_when_an_applicant_follows_it():
    scan = _parse(_kw("IN THE MATTER of a solicitor's undertaking"), None, "JANE SMITH", "Hearing: 3 May 2013")
    assert [line.text for line in scan.pending_group] == ["JANE SMITH"]


def test_the_pending_group_stops_at_a_line_with_letters_but_no_capitals():
    scan = _parse(_kw("RE SANDY ZHUJUN DAI"), "to vary suppression orders", "Hearing: 3 May 2013")
    assert [line.text for line in scan.pending_group] == ["SANDY ZHUJUN DAI"]

