import pytest

from nzcaseparse.layout import Line
from nzcaseparse.metadata.label_blocks import scan_labels
from tests.factories import word

LABEL_X = 113.0
VALUE_X = 300.0


def _lines(*rows, pitch=14.0, size=12.0):
    """Lines from rows: a text at the label column, a (text, x0) pair, a (text, x0, page) triple, or None for a
    blank line's worth of space. A row on a new page starts at the top of it."""
    lines, top, current_page = [], 100.0, 1
    for row in rows:
        if row is None:
            top += pitch
            continue
        text, x0, page = (row, LABEL_X, 1) if isinstance(row, str) else (row if len(row) == 3 else (*row, 1))
        if page != current_page:
            current_page, top = page, 60.0
        lines.append(Line(page=page, elements=[word(text, x0, top, size=size, width=len(text) * 6, page=page)]))
        top += pitch
    return lines


def _scan(*rows, **kwargs):
    return scan_labels(_lines(*rows, **kwargs))


def _values(scan):
    return {key: block.values for key, block in scan.blocks.items()}


def _secondary(scan):
    return [(entry.label, entry.values) for entry in scan.secondary]


# -- the primary labels --------------------------------------------------------------

def test_each_primary_label_collects_its_value():
    scan = _scan("Hearing: 14 May 2015", "Court: Elias CJ, Tipping J", "Counsel: A for the Appellant", "Judgment: 3 June 2015")
    assert _values(scan) == {"hearing": ["14 May 2015"], "court": ["Elias CJ, Tipping J"],
                             "counsel": ["A for the Appellant"], "judgment": ["3 June 2015"]}


def test_a_value_runs_over_the_lines_under_its_label_and_keeps_each_line():
    scan = _scan("Counsel:", ("A for X", VALUE_X), ("B for Y", VALUE_X), "Judgment: 3 May 2015")
    assert scan.blocks["counsel"].values == ["A for X", "B for Y"]
    assert [line.text for line in scan.blocks["counsel"].lines] == ["A for X", "B for Y"]


def test_a_value_printed_a_little_above_its_label_is_still_that_labels_value():
    lines = _lines("Hearing: 14 May 2015", None)
    above = Line(page=1, elements=[word("A for X", VALUE_X, 129.0, width=40)])
    label = Line(page=1, elements=[word("Counsel:", LABEL_X, 133.0, width=48)])
    assert scan_labels(lines + [above, label]).blocks["counsel"].values == ["A for X"]


@pytest.mark.parametrize("printed, key", [
    ("Hearings:", "hearing"), ("Leave Hearing:", "hearing"), ("Teleconference:", "hearing"),
    ("Appearances:", "counsel"), ("Appearance:", "counsel"), ("Representation:", "counsel"), ("Parties:", "counsel"),
    ("Coram:", "court"), ("Bench:", "court"),
    ("Date of Judgment:", "judgment"), ("Interim Judgment:", "judgment"), ("Judgement:", "judgment"),
])
def test_label_variants_are_filed_under_one_key(printed, key):
    scan = _scan(f"{printed} some value")
    assert _values(scan) == {key: ["some value"]}


def test_a_judgment_label_on_the_papers_is_filed_as_judgment_and_flagged():
    scan = _scan("Judgment (On the papers): 3 May 2015")
    assert _values(scan) == {"judgment": ["3 May 2015"]}
    assert scan.papers_in_judgment_label is True


def test_an_ordinary_judgment_label_is_not_flagged():
    assert _scan("Judgment: 3 May 2015").papers_in_judgment_label is False


def test_text_before_the_first_label_is_not_a_value():
    scan = _scan("NOTE: publication of names is prohibited", "ALPHA v BETA", "Hearing: 14 May 2015")
    assert _values(scan) == {"hearing": ["14 May 2015"]}
    assert scan.secondary == []


def test_a_label_with_no_value_gives_no_block():
    assert _scan("Hearing:", "Judgment: 3 May 2015").blocks.keys() == {"judgment"}


# -- where the label block ends --------------------------------------------------------

def test_the_block_ends_at_a_boundary_heading():
    scan = _scan("Counsel: A for X", "JUDGMENT OF THE COURT", "Hearing: 14 May 2015")
    assert _values(scan) == {"counsel": ["A for X"]}


def test_the_block_ends_at_a_paragraph_marker():
    scan = _scan("Counsel: A for X", "[1] The appeal is allowed.", "Judgment: 3 May 2015")
    assert _values(scan) == {"counsel": ["A for X"]}


# -- a label with no colon --------------------------------------------------------------

def test_a_counsel_label_alone_on_its_line_opens_the_counsel_block_once_a_block_is_open():
    scan = _scan("Court: Elias CJ", "Counsel", ("A for X", VALUE_X))
    assert _values(scan) == {"court": ["Elias CJ"], "counsel": ["A for X"]}


def test_counsel_sharing_its_line_with_the_first_entry_opens_counsel_after_the_court_panel():
    scan = _scan("Court: Elias CJ", "Counsel A J Bailey for the Applicant", ("B for the Respondent", VALUE_X))
    assert scan.blocks["counsel"].values == ["A J Bailey for the Applicant", "B for the Respondent"]


def test_counsel_sharing_its_line_opens_counsel_after_a_hearing_too():
    scan = _scan("Hearing: On the papers", "Counsel G A Paine for Appellant")
    assert scan.blocks["counsel"].values == ["G A Paine for Appellant"]


def test_counsel_for_the_crown_inside_a_counsel_block_is_a_value_and_not_a_label():
    scan = _scan("Counsel: A for X", "Counsel for the Crown", "Judgment: 3 May 2015")
    assert scan.blocks["counsel"].values == ["A for X", "Counsel for the Crown"]


def test_a_counsel_line_with_a_value_is_not_a_label_after_a_judgment_label():
    scan = _scan("Judgment: 3 May 2015", "Counsel for the Crown")
    assert _values(scan) == {"judgment": ["3 May 2015", "Counsel for the Crown"]}


def test_appearance_alone_inside_an_open_counsel_block_is_a_wrapped_word():
    scan = _scan("Counsel: A for X, notices of", "Appearance", "Judgment: 3 May 2015")
    assert scan.blocks["counsel"].values == ["A for X, notices of", "Appearance"]


def test_a_judgment_label_with_a_date_and_no_colon_opens_judgment_once_a_block_is_open():
    scan = _scan("Court: Elias CJ", "Judgment 2 July 2013")
    assert _values(scan) == {"court": ["Elias CJ"], "judgment": ["2 July 2013"]}


def test_a_dated_hearing_label_with_no_colon_can_open_the_block():
    scan = _scan("ALPHA v BETA", "Hearing 14 May 2015", "Court: Elias CJ")
    assert _values(scan) == {"hearing": ["14 May 2015"], "court": ["Elias CJ"]}


def test_a_dated_label_with_no_colon_before_a_block_files_hearing_of_recall_as_hearing():
    assert _values(_scan("Hearing of recall 8 December 2014")) == {"hearing": ["8 December 2014"]}


def test_a_bare_label_before_any_block_is_not_a_label():
    assert _scan("Counsel", "Hearing: 14 May 2015").blocks.keys() == {"hearing"}


def test_the_rest_of_a_wrapped_hearing_label_is_not_part_of_the_date():
    scan = _scan("Hearing 14 May 2015", "(via tele", "conference):", "Court: Elias CJ")
    assert scan.blocks["hearing"].values == ["14 May 2015"]


def test_a_wrapped_hearing_tail_is_a_value_outside_a_hearing_block():
    scan = _scan("Court: Elias CJ", "application:")
    assert scan.blocks["court"].values == ["Elias CJ", "application:"]


# -- the running footer of the older templates ---------------------------------------------

def test_a_registry_number_footer_inside_a_block_is_not_a_value():
    scan = _scan("Counsel: A for X", "SMITH v JONES SC 92/2011 [16 October 2012]", "Judgment: 3 May 2015")
    assert scan.blocks["counsel"].values == ["A for X"]


def test_a_footer_that_wraps_with_the_registry_number_on_its_second_line_is_not_a_value():
    scan = _scan("Counsel: A for X", "A LONG CASE NAME v ANOTHER LONG CASE NAME", "SC 92/2011 [16 October 2012]", "Judgment: 3 May 2015")
    assert scan.blocks["counsel"].values == ["A for X"]


def test_a_registry_number_line_before_any_block_is_left_to_the_pre_block_rule():
    scan = _scan("SMITH v JONES SC 92/2011 [16 October 2012]", "Hearing: 14 May 2015")
    assert _values(scan) == {"hearing": ["14 May 2015"]}


# -- the same label twice ------------------------------------------------------------------

def test_counsel_then_appearance_are_one_list_of_appearances():
    scan = _scan("Counsel: A for X", "Appearance: B for Y")
    assert scan.blocks["counsel"].values == ["A for X", "B for Y"]
    assert scan.secondary == []


def test_appearance_with_no_value_after_counsel_adds_nothing():
    scan = _scan("Counsel: A for X", "Appearance:", "Judgment: 3 May 2015")
    assert scan.blocks["counsel"].values == ["A for X"]


def test_the_same_label_twice_keeps_the_first_block_as_a_secondary_entry():
    scan = _scan("Counsel: A for X", "Counsel: B for Y")
    assert scan.blocks["counsel"].values == ["B for Y"]
    assert _secondary(scan) == [("Counsel (repeated)", ["A for X"])]


def test_a_repeated_label_is_named_by_the_parenthesis_that_opens_its_first_value():
    scan = _scan("Counsel:", ("(open hearing)", VALUE_X), ("A for X", VALUE_X), "Counsel: B for Y")
    assert _secondary(scan) == [("Counsel (open hearing)", ["(open hearing)", "A for X"])]
    assert scan.blocks["counsel"].values == ["B for Y"]


def test_a_repeated_label_with_no_value_in_between_is_not_a_repeat():
    scan = _scan("Counsel:", "Counsel: B for Y")
    assert scan.secondary == []
    assert scan.blocks["counsel"].values == ["B for Y"]


def test_a_label_repeated_after_another_label_overwrites_the_first_block():
    scan = _scan("Hearing: 1 May 2015", "Judgment: 3 May 2015", "Hearing: 2 May 2015")
    assert scan.blocks["hearing"].values == ["2 May 2015"]
    assert scan.secondary == []


# -- secondary labels ----------------------------------------------------------------------

def test_a_secondary_label_opens_its_own_entry_and_ends_the_value_before_it():
    scan = _scan("Hearing: 14 May 2015", "Judgment (No 1): 3 June 2015", "Court: Elias CJ")
    assert _values(scan) == {"hearing": ["14 May 2015"], "court": ["Elias CJ"]}
    assert _secondary(scan) == [("Judgment (No 1)", ["3 June 2015"])]


def test_a_secondary_label_with_no_value_on_its_line_takes_the_lines_under_it():
    scan = _scan("Hearing: 14 May 2015", "Reissued:", "3 June 2015", "See the recall judgment")
    assert _secondary(scan) == [("Reissued", ["3 June 2015", "See the recall judgment"])]


def test_the_lines_of_a_secondary_entry_are_kept():
    scan = _scan("Hearing: 14 May 2015", "Reissued: 3 June 2015", "See the recall judgment")
    assert [line.text for line in scan.secondary[0].lines] == ["Reissued: 3 June 2015", "See the recall judgment"]


def test_a_label_that_wraps_over_two_lines_is_one_secondary_label():
    scan = _scan("Hearing: 1 November 2023", "Further", "Submissions: 1 May 2024")
    assert _secondary(scan) == [("Further Submissions", ["1 May 2024"])]
    assert [line.text for line in scan.secondary[0].lines] == ["Further", "Submissions: 1 May 2024"]
    assert scan.blocks["hearing"].values == ["1 November 2023"]


def test_the_second_half_of_a_wrapped_label_may_start_lower_case():
    scan = _scan("Hearing: 1 November 2023", "Further", "submissions: 1 May 2024")
    assert _secondary(scan) == [("Further submissions", ["1 May 2024"])]


def test_a_wrapped_label_after_a_secondary_entry_does_not_join_that_entrys_value():
    scan = _scan("Hearing: 1 May 2015", "Judgment (No 1): 3 May 2015", "Further", "Submissions: 1 June 2015")
    assert _secondary(scan) == [("Judgment (No 1)", ["3 May 2015"]), ("Further Submissions", ["1 June 2015"])]


def test_a_fragment_followed_by_a_primary_label_is_a_value_and_not_a_wrapped_label():
    scan = _scan("Court: Elias CJ", "Smith J", "Judgment: 3 May 2015")
    assert scan.blocks["court"].values == ["Elias CJ", "Smith J"]


def test_a_wrapped_label_fragment_nothing_completes_is_folded_into_the_open_entrys_value():
    scan = _scan("Hearing: 1 May 2015", "Reissued: 3 May 2015", "Further", "application:")
    assert _secondary(scan) == [("Reissued", ["3 May 2015", "Further"])]


def test_a_wrapped_label_fragment_at_the_start_of_a_block_goes_to_the_next_secondary_label_and_not_the_open_date():
    scan = _scan("Hearing: 1 November 2023", "Further", "Submissions: 1 May 2024")
    assert scan.blocks["hearing"].values == ["1 November 2023"]


# -- a dated label above the first primary label ------------------------------------------------

def test_a_dated_label_under_the_parties_is_a_secondary_entry():
    scan = _scan("ALPHA v BETA", "Sentencing: 21 June 2018", "Counsel: A for X")
    assert _secondary(scan) == [("Sentencing", ["21 June 2018"])]
    assert _values(scan) == {"counsel": ["A for X"]}


def test_a_dated_label_after_a_primary_block_has_been_read_is_a_generic_label_instead():
    scan = _scan("Counsel: A for X", "Judgment: 3 May 2015", "Date: 20 November 2012")
    assert _secondary(scan) == [("Date", ["20 November 2012"])]


# -- where a value ends -------------------------------------------------------------------------------

def test_a_date_value_ends_where_its_printed_lines_end():
    scan = _scan("Hearing: 14 May 2015", None, "A stray line below")
    assert scan.blocks["hearing"].values == ["14 May 2015"]


def test_a_date_value_that_wraps_at_single_pitch_continues():
    scan = _scan("Hearing: 14 May 2015", "and 15 May 2015")
    assert scan.blocks["hearing"].values == ["14 May 2015", "and 15 May 2015"]


def test_a_date_value_does_not_run_on_to_the_next_page():
    scan = _scan("Judgment: 14 May 2015", ("A stray line", LABEL_X, 2))
    assert scan.blocks["judgment"].values == ["14 May 2015"]


def test_a_counsel_block_can_carry_on_after_a_blank_line_and_over_a_page():
    scan = _scan("Counsel: A for X", None, "B for Y", ("C for Z", LABEL_X, 2))
    assert scan.blocks["counsel"].values == ["A for X", "B for Y", "C for Z"]


def test_a_secondary_value_ends_where_its_printed_lines_end():
    scan = _scan("Hearing: 14 May 2015", "Reissued: 3 June 2015", None, "A stray line below")
    assert _secondary(scan) == [("Reissued", ["3 June 2015"])]


def test_a_wrapped_label_fragment_may_follow_a_blank_line():
    scan = _scan("Hearing: 14 May 2015", "Reissued: 3 June 2015", None, "Further", "Submissions: 1 May 2024")
    assert [label for label, _ in _secondary(scan)] == ["Reissued", "Further Submissions"]


# -- cases that pin the scan's state -----------------------------------------------------------

def test_a_line_before_a_registry_footer_without_a_v_in_it_is_still_a_value():
    scan = _scan("Counsel: A for X", "B for Y", "SMITH v JONES SC 92/2011 [16 October 2012]")
    assert scan.blocks["counsel"].values == ["A for X", "B for Y"]


def test_appearance_alone_straight_after_an_empty_counsel_label_is_a_label_and_not_a_value():
    scan = _scan("Counsel:", "Appearance", ("A for X", VALUE_X))
    assert scan.blocks["counsel"].values == ["A for X"]


def test_appearance_alone_inside_another_block_opens_the_counsel_block():
    scan = _scan("Court: Elias CJ", "Appearance", ("A for X", VALUE_X))
    assert _values(scan) == {"court": ["Elias CJ"], "counsel": ["A for X"]}


def test_representation_alone_inside_an_open_counsel_block_is_a_wrapped_word_too():
    scan = _scan("Counsel: A for X", "Representation")
    assert scan.blocks["counsel"].values == ["A for X", "Representation"]


def test_a_second_appearance_label_with_no_value_before_it_still_counts_as_the_appearance_word():
    scan = _scan("Counsel:", "Appearance: B for Y", "Counsel: C for Z")
    assert scan.blocks["counsel"].values == ["B for Y", "C for Z"]
    assert scan.secondary == []


def test_counsel_after_appearances_is_one_list_because_the_words_differ():
    scan = _scan("Appearances: A for X", "Counsel: B for Y")
    assert scan.blocks["counsel"].values == ["A for X", "B for Y"]
    assert scan.secondary == []


def test_a_primary_label_closes_the_secondary_entry_that_was_open():
    scan = _scan("Hearing: 1 May 2015", "Reissued: 3 May 2015", "Court: Elias CJ", "Tipping J")
    assert scan.blocks["court"].values == ["Elias CJ", "Tipping J"]
    assert _secondary(scan) == [("Reissued", ["3 May 2015"])]


def test_a_wrapped_label_fragment_folded_in_is_not_added_to_the_next_secondary_label():
    scan = _scan("Hearing: 1 May 2015", "Reissued: 3 May 2015", "Further", "application:", "Court: Elias CJ", "Seen: x")
    assert _secondary(scan) == [("Reissued", ["3 May 2015", "Further"]), ("Seen", ["x"])]


def test_value_lines_after_a_pending_fragment_wait_with_it_and_are_folded_in_after_it():
    scan = _scan("Hearing: 1 May 2015", "Reissued: 3 May 2015", "Further", "application:", "tail value", pitch=9.0)
    assert _secondary(scan) == [("Reissued", ["3 May 2015", "Further", "tail value"])]


def test_a_date_value_on_the_lines_under_an_empty_label_is_taken():
    assert _scan("Hearing:", ("14 May 2015", VALUE_X)).blocks["hearing"].values == ["14 May 2015"]


def test_a_value_of_more_than_three_words_before_a_label_is_not_a_wrapped_label():
    scan = _scan("Court: Elias CJ", "Elias CJ, Tipping J and Blanchard J", "Reissued: 3 May 2015")
    assert scan.blocks["court"].values == ["Elias CJ", "Elias CJ, Tipping J and Blanchard J"]
    assert _secondary(scan) == [("Reissued", ["3 May 2015"])]
