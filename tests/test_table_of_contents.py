import pytest

from nzcaseparse.calibrate import Thresholds
from nzcaseparse.metadata.model import Metadata
from nzcaseparse.metadata.table_of_contents import set_table_of_contents
from tests.factories import APPARATUS, PAGE_W, make_doc, word

THRESHOLDS = Thresholds(body_size=12.0, apparatus_ceiling=11.04, superscript_ceiling=9.0)
PINPOINT_X = 500.0
STEP = 20.0  # one printed line to the next: tops closer than the 1.8-size continuation limit


def _heading(text, top, x0=113.0, **style):
    return word(text, x0, top, width=len(text) * 6, **style)


def _pinpoint(text, top, x0=PINPOINT_X):
    return word(text, x0, top, width=24)


def _row(heading, pinpoint, top, **style):
    return [_heading(heading, top, **style), _pinpoint(pinpoint, top)]


def _md(court="IN THE SUPREME COURT OF NEW ZEALAND"):
    md = Metadata()
    if court:
        md.set("court", court)
    return md


def _run(pages, court="IN THE SUPREME COURT OF NEW ZEALAND", rules=None):
    doc = make_doc(pages)
    for number, rule_top in (rules or {}).items():
        doc.page(number).footnote_rule_top = rule_top
    md = _md(court)
    set_table_of_contents(doc, md, THRESHOLDS)
    return md


def _entries(md):
    field = md.fields.get("table_of_contents")
    return field.value if field else None


def _simple(*rows, top=100.0, intro="Table of Contents"):
    """A heading then one line per (heading, pinpoint), STEP apart."""
    elements = [_heading(intro, top)] if intro else []
    for i, (heading, pinpoint) in enumerate(rows, start=1):
        elements += _row(heading, pinpoint, top + i * STEP)
    return elements


# rows become entries


def test_each_row_under_the_heading_is_an_entry_with_its_paragraph():
    md = _run({1: _simple(("Introduction", "[1]"), ("The appeal", "[12]"), ("Result", "[40]"))})
    assert [(e["heading"], e["paragraph"]) for e in _entries(md)] == [
        ("Introduction", "1"), ("The appeal", "12"), ("Result", "40")]


def test_the_heading_line_itself_is_not_an_entry():
    md = _run({1: _simple(("Introduction", "[1]"))})
    assert "Table of Contents" not in [e["heading"] for e in _entries(md)]


def test_an_entry_is_boxed_on_its_own_row_including_the_pinpoint():
    md = _run({1: _simple(("Introduction", "[1]"))})
    entry = _entries(md)[0]
    assert entry["page"] == 1
    assert entry["bbox"] == (113.0, 120.0, 524.0, 120.0 + 12 * 1.15)


def test_a_document_with_no_table_of_contents_is_unverified():
    md = _run({1: [_heading("An ordinary line", 100.0)]})
    assert _entries(md) is None
    assert "table_of_contents" in md.unverified


def test_a_heading_with_no_rows_under_it_is_unverified():
    md = _run({1: [_heading("Table of Contents", 100.0)]})
    assert "table_of_contents" in md.unverified


def test_the_field_is_boxed_on_the_rows_of_the_first_page_only():
    md = _run({1: _simple(("Introduction", "[1]"), ("The appeal", "[12]")), 2: _simple(("Result", "[40]"), intro=None)})
    field = md.fields["table_of_contents"]
    assert [b["page"] for b in field.boxes] == [1]
    assert field.bbox == (113.0, 120.0, 524.0, 140.0 + 12 * 1.15)


# a row's pinpoint


def test_a_row_set_as_one_span_with_a_dot_leader_gives_its_heading_and_pinpoint():
    md = _run({1: [_heading("Table of Contents", 100.0), _heading("Introduction ........ [31]", 120.0)]})
    assert [(e["heading"], e["paragraph"]) for e in _entries(md)] == [("Introduction", "31")]


def test_a_dot_leader_in_its_own_span_is_dropped_from_the_heading():
    row = [_heading("Introduction", 120.0), _heading("………….", 120.0, x0=300.0), _pinpoint("[31]", 120.0)]
    md = _run({1: [_heading("Table of Contents", 100.0)] + row})
    assert _entries(md)[0]["heading"] == "Introduction"


def test_a_lettered_pinpoint_is_recorded_as_its_number():
    md = _run({1: _simple(("Costs", "[88](a)"))})
    assert _entries(md)[0]["paragraph"] == "88"


# a wrapped heading


def test_a_heading_that_wraps_is_one_entry_closed_by_the_pinpoint_on_its_last_line():
    elements = [_heading("Table of Contents", 100.0),
                _heading("Second ground of appeal: did the decision maker give adequate", 120.0),
                *_row("consideration to the principles of the Treaty?", "[108]", 140.0)]
    md = _run({1: elements})
    assert [(e["heading"], e["paragraph"]) for e in _entries(md)] == [
        ("Second ground of appeal: did the decision maker give adequate consideration to the principles of the Treaty?", "108")]
    assert _entries(md)[0]["bbox"][1] == 120.0  # boxed on both printed lines


def test_a_heading_wrapped_over_a_page_break_is_boxed_on_the_closing_page_only():
    page1 = [_heading("Table of Contents", 100.0), _heading("A long heading that starts here and", 700.0)]
    page2 = _row("carries on to the next page", "[101]", 60.0)
    md = _run({1: page1, 2: page2})
    entry = _entries(md)[0]
    assert entry["heading"] == "A long heading that starts here and carries on to the next page"
    assert entry["page"] == 2
    assert entry["bbox"] == (113.0, 60.0, 524.0, 60.0 + 12 * 1.15)  # the second page's line only


def test_a_pinpoint_on_the_first_line_absorbs_a_lower_case_continuation_below_it():
    elements = [_heading("Table of Contents", 100.0), *_row("Continuity: substantial", "[175]", 120.0),
                _heading("interruption", 134.0), *_row("Next row", "[180]", 160.0)]
    md = _run({1: elements})
    assert [(e["heading"], e["paragraph"]) for e in _entries(md)] == [
        ("Continuity: substantial interruption", "175"), ("Next row", "180")]


def test_a_title_case_line_below_a_pinpointed_row_is_the_next_entrys_first_line():
    elements = [_heading("Table of Contents", 100.0), *_row("Introduction", "[1]", 120.0),
                _heading("The statutory context", 134.0), *_row("of the case", "[9]", 148.0)]
    md = _run({1: elements})
    assert [e["heading"] for e in _entries(md)] == ["Introduction", "The statutory context of the case"]


def test_a_lower_case_line_too_far_below_is_not_absorbed():
    elements = [_heading("Table of Contents", 100.0), *_row("Introduction", "[1]", 120.0),
                _heading("lower case stray", 160.0), *_row("Next row", "[9]", 190.0)]
    md = _run({1: elements})
    assert [e["heading"] for e in _entries(md)] == ["Introduction", "lower case stray Next row"]


def test_a_lower_case_line_that_closes_on_its_own_pinpoint_is_its_own_entry():
    elements = [_heading("Table of Contents", 100.0), *_row("Introduction", "[1]", 120.0),
                *_row("(a) a sub-item", "[2]", 134.0)]
    md = _run({1: elements})
    assert [e["heading"] for e in _entries(md)] == ["Introduction", "(a) a sub-item"]


def test_a_line_that_closes_a_bracket_the_row_left_open_is_absorbed():
    elements = [_heading("Table of Contents", 100.0), *_row("Reasons of Arnold JJ (given by", "[1]", 120.0),
                _heading("Glazebrook J)", 134.0)]
    md = _run({1: elements})
    assert _entries(md)[0]["heading"] == "Reasons of Arnold JJ (given by Glazebrook J)"


# a part heading over its first row


def test_a_capitals_part_heading_is_its_own_entry_pointing_at_the_first_row_below_it():
    elements = [_heading("Table of Contents", 100.0), _heading("INTRODUCTION", 120.0),
                *_row("A brief outline of the cases", "[1]", 140.0)]
    md = _run({1: elements})
    assert [(e["heading"], e["paragraph"]) for e in _entries(md)] == [
        ("INTRODUCTION", "1"), ("A brief outline of the cases", "1")]


def test_a_part_heading_set_in_another_style_from_its_row_is_its_own_entry():
    elements = [_heading("Table of Contents", 100.0), _heading("The statutory context", 120.0, bold=True),
                *_row("The Act of 2000", "[9]", 140.0, italic=True)]
    md = _run({1: elements})
    assert [e["heading"] for e in _entries(md)] == ["The statutory context", "The Act of 2000"]


def test_a_wrapped_heading_in_one_style_is_not_split():
    elements = [_heading("Table of Contents", 100.0), _heading("The statutory context of the", 120.0),
                *_row("Public Health Act", "[9]", 140.0)]
    md = _run({1: elements})
    assert [e["heading"] for e in _entries(md)] == ["The statutory context of the Public Health Act"]


# a pinpoint on a line of its own


def test_a_pinpoint_alone_on_the_line_below_a_wrapped_heading_closes_it():
    elements = [_heading("Table of Contents", 100.0), _heading("A heading that wraps over two", 120.0),
                _heading("printed lines", 140.0), _pinpoint("[108]", 160.0)]
    md = _run({1: elements})
    assert [(e["heading"], e["paragraph"]) for e in _entries(md)] == [("A heading that wraps over two printed lines", "108")]


def test_a_pinpoint_printed_above_its_heading_is_read_with_it():
    elements = [_heading("Contents", 100.0), _pinpoint("[1]", 120.0), _heading("Introduction", 140.0)]
    md = _run({1: elements})
    assert [(e["heading"], e["paragraph"]) for e in _entries(md)] == [("Introduction", "1")]


# what is not a row


def test_a_para_no_column_header_is_skipped():
    elements = [_heading("Table of Contents", 100.0), _heading("Para No", 120.0), *_row("Introduction", "[1]", 140.0)]
    assert [e["heading"] for e in _entries(_run({1: elements}))] == ["Introduction"]


def test_a_bare_column_header_row_is_skipped_once_the_table_has_opened():
    elements = [_heading("Table of Contents", 100.0), _heading("Para", 120.0), _heading("No", 134.0),
                *_row("Introduction", "[1]", 160.0)]
    assert [e["heading"] for e in _entries(_run({1: elements}))] == ["Introduction"]


def test_a_running_footer_between_rows_is_skipped():
    elements = [_heading("Table of Contents", 100.0), *_row("Introduction", "[1]", 120.0),
                _heading("SMITH v JONES [2020] NZSC 18", 400.0), *_row("Result", "[40]", 450.0)]
    assert [e["heading"] for e in _entries(_run({1: elements}))] == ["Introduction", "Result"]


def test_the_date_fragment_of_a_wrapped_footer_is_skipped():
    elements = [_heading("Table of Contents", 100.0), *_row("Introduction", "[1]", 120.0),
                _heading("[19 December 2025]", 400.0), *_row("Result", "[40]", 450.0)]
    assert [e["heading"] for e in _entries(_run({1: elements}))] == ["Introduction", "Result"]


def test_a_line_that_is_only_a_page_number_is_skipped():
    elements = [_heading("Table of Contents", 100.0), *_row("Introduction", "[1]", 120.0),
                _heading("12", 300.0, x0=300.0), *_row("Result", "[40]", 450.0)]
    assert [e["heading"] for e in _entries(_run({1: elements}))] == ["Introduction", "Result"]


def test_a_page_number_between_the_lines_of_a_wrapped_entry_is_skipped():
    elements = [_heading("Table of Contents", 100.0), *_row("Introduction", "[1]", 120.0),
                _heading("12", 130.0, x0=300.0), _heading("continued here", 134.0), *_row("Result", "[40]", 160.0)]
    assert _entries(_run({1: elements}))[0]["heading"] == "Introduction continued here"


# where the table ends and where it starts again


def test_the_first_numbered_paragraph_ends_the_table():
    elements = _simple(("Introduction", "[1]")) + [_heading("[1] This appeal concerns a trust.", 160.0)] + \
        _row("Not an entry", "[9]", 180.0)
    assert [e["heading"] for e in _entries(_run({1: elements}))] == ["Introduction"]


def test_a_later_heading_opens_a_second_table_whose_entries_join_the_first():
    first = _simple(("Introduction", "[1]")) + [_heading("[1] First reasons.", 160.0)]
    second = _simple(("The second reasons", "[60]"), top=300.0)
    md = _run({1: first + second})
    assert [e["heading"] for e in _entries(md)] == ["Introduction", "The second reasons"]


def test_unnumbered_appendix_rows_at_the_end_of_the_table_are_entries_with_no_paragraph():
    elements = _simple(("Introduction", "[1]")) + [_heading("Appendix", 160.0), _heading("Annexure 1", 180.0),
                                                   _heading("[1] First paragraph.", 220.0)]
    assert [(e["heading"], e["paragraph"]) for e in _entries(_run({1: elements}))] == [
        ("Introduction", "1"), ("Appendix", None), ("Annexure 1", None)]


def test_an_unnumbered_row_that_is_not_an_appendix_is_dropped_when_the_table_ends():
    elements = _simple(("Introduction", "[1]")) + [_heading("A heading in the body", 160.0),
                                                   _heading("[1] First paragraph.", 200.0)]
    assert [e["heading"] for e in _entries(_run({1: elements}))] == ["Introduction"]


def test_unnumbered_rows_held_when_a_table_ends_with_no_entries_are_dropped():
    elements = [_heading("Table of Contents", 100.0), _heading("Appendix", 120.0), _heading("[1] First paragraph.", 160.0)]
    assert _entries(_run({1: elements})) is None


# a headless table


def test_a_high_court_table_with_no_heading_opens_on_a_one_row_followed_by_a_higher_one():
    elements = [*_row("Introduction", "[1]", 100.0), *_row("The appeal", "[12]", 120.0)]
    md = _run({1: elements}, court="IN THE HIGH COURT OF NEW ZEALAND")
    assert [e["heading"] for e in _entries(md)] == ["Introduction", "The appeal"]


def test_the_same_page_in_the_supreme_court_is_not_a_table():
    elements = [*_row("Introduction", "[1]", 100.0), *_row("The appeal", "[12]", 120.0)]
    assert _entries(_run({1: elements})) is None


def test_a_high_court_body_paragraph_before_the_rows_stops_a_headless_table_opening():
    elements = [_heading("[1] Opening paragraph.", 80.0), *_row("Introduction", "[1]", 100.0),
                *_row("The appeal", "[12]", 120.0)]
    assert _entries(_run({1: elements}, court="IN THE HIGH COURT OF NEW ZEALAND")) is None


# which lines of a page are read


def test_footnotes_under_the_rule_are_not_read_as_rows():
    elements = _simple(("Introduction", "[1]")) + [
        word("See the judgment at [12]", 113.0, 700.0, size=APPARATUS, width=150),
        word("[12]", PINPOINT_X, 700.0, size=APPARATUS, width=24)]
    md = _run({1: elements}, rules={1: 690.0})
    assert [e["heading"] for e in _entries(md)] == ["Introduction"]


def test_a_page_with_no_rule_whose_small_rows_end_in_pinpoints_is_read_whole():
    small = [word("Table of Contents", 113.0, 100.0, size=APPARATUS, width=100)]
    for i, (heading, pinpoint) in enumerate([("Introduction", "[1]"), ("The appeal", "[12]")], start=1):
        small += [word(heading, 113.0, 100.0 + i * STEP, size=APPARATUS, width=70),
                  word(pinpoint, PINPOINT_X, 100.0 + i * STEP, size=APPARATUS, width=24)]
    md = _run({1: small + [word("Body line", 113.0, 60.0, width=60)]})
    assert [e["heading"] for e in _entries(md)] == ["Introduction", "The appeal"]


def test_a_stray_pinpoint_a_few_points_off_its_heading_is_merged_back_into_the_row():
    elements = [_heading("Table of Contents", 100.0), _heading("Introduction", 120.0), _pinpoint("[1]", 123.0)]
    assert [(e["heading"], e["paragraph"]) for e in _entries(_run({1: elements}))] == [("Introduction", "1")]


# italic and bold runs


def test_an_italic_case_name_in_a_heading_is_a_run_located_in_the_heading():
    elements = [_heading("Table of Contents", 100.0), _heading("The rule in", 120.0), _heading("Smith v Jones", 120.0, x0=190.0, italic=True),
                _pinpoint("[5]", 120.0)]
    entry = _entries(_run({1: elements}))[0]
    assert entry["heading"] == "The rule in Smith v Jones"
    assert [(r["text"], r["start"], r["end"]) for r in entry["italic_runs"]] == [("Smith v Jones", 12, 25)]
    assert entry["bold_runs"] == []


def test_a_bold_heading_has_a_bold_run():
    md = _run({1: _simple(("Introduction", "[1]"))[:1] + _row("Introduction", "[1]", 120.0, bold=True)})
    assert [r["text"] for r in _entries(md)[0]["bold_runs"]] == ["Introduction"]


def test_a_part_heading_carries_its_own_runs():
    elements = [_heading("Table of Contents", 100.0), _heading("INTRODUCTION", 120.0, bold=True),
                *_row("A brief outline", "[1]", 140.0, bold=True)]
    md = _run({1: elements})
    assert [r["text"] for r in _entries(md)[0]["bold_runs"]] == ["INTRODUCTION"]


def test_an_unnumbered_appendix_row_carries_its_own_runs():
    elements = _simple(("Introduction", "[1]")) + [_heading("Appendix", 160.0, italic=True), _heading("[1] First.", 200.0)]
    md = _run({1: elements})
    assert [r["text"] for r in _entries(md)[1]["italic_runs"]] == ["Appendix"]


# more on the line reader

HIGH_COURT = "IN THE HIGH COURT OF NEW ZEALAND"


def test_a_pinpoint_alone_in_the_right_hand_column_is_not_a_body_paragraph_before_a_headless_table():
    elements = [_pinpoint("[1]", 100.0), *_row("Introduction", "[1]", 140.0), *_row("The appeal", "[12]", 160.0)]
    md = _run({1: elements}, court=HIGH_COURT)
    assert [e["heading"] for e in _entries(md)] == ["Introduction", "The appeal"]


def test_a_paragraph_that_ends_a_table_with_no_entries_stops_a_headless_table_opening_after_it():
    elements = [_heading("Table of Contents", 100.0), _heading("[1] Opening paragraph.", 120.0),
                *_row("Introduction", "[1]", 160.0), *_row("The appeal", "[12]", 180.0)]
    assert _entries(_run({1: elements}, court=HIGH_COURT)) is None


def test_a_line_held_when_one_table_ends_does_not_join_the_next_table():
    first = _simple(("Introduction", "[1]")) + [_heading("A heading in the body", 160.0),
                                               _heading("[1] First paragraph.", 200.0)]
    second = _simple(("Result", "[40]"), top=300.0)
    assert [e["heading"] for e in _entries(_run({1: first + second}))] == ["Introduction", "Result"]


def test_a_pinpoint_alone_after_a_heading_held_on_the_page_before_belongs_to_the_next_heading():
    page1 = [_heading("Table of Contents", 100.0), _heading("A long heading that starts here and", 700.0)]
    page2 = [_pinpoint("[5]", 60.0), _heading("Next heading", 100.0)]
    md = _run({1: page1, 2: page2})
    assert [(e["heading"], e["paragraph"]) for e in _entries(md)] == [
        ("A long heading that starts here and Next heading", "5")]


def test_a_pinpoint_alone_above_a_row_that_has_its_own_pinpoint_is_a_paragraph_marker():
    elements = [_heading("Contents", 100.0), _pinpoint("[1]", 120.0), *_row("Introduction", "[2]", 140.0)]
    assert _entries(_run({1: elements})) is None


def test_a_pinpoint_alone_on_the_last_line_of_the_page_is_a_paragraph_marker():
    elements = _simple(("Introduction", "[1]")) + [_pinpoint("[9]", 160.0)]
    assert [e["heading"] for e in _entries(_run({1: elements}))] == ["Introduction"]


def test_a_pinpoint_in_the_left_hand_column_is_not_a_lone_pinpoint():
    elements = _simple(("Introduction", "[1]")) + [_heading("A wrapped heading", 160.0), _heading("[5]", 180.0)]
    assert [e["heading"] for e in _entries(_run({1: elements}))] == ["Introduction"]


def test_the_appendix_rows_of_a_table_widen_its_field_box():
    elements = _simple(("Introduction", "[1]")) + [_heading("Appendix", 160.0), _heading("[1] First paragraph.", 200.0)]
    assert _run({1: elements}).fields["table_of_contents"].bbox[3] == 160.0 + 12 * 1.15


def test_a_table_on_a_later_page_is_read():
    pages = {1: [_heading("Body", 100.0)], 2: [_heading("Body", 100.0)], 3: [_heading("Body", 100.0)],
             4: _simple(("Introduction", "[1]"))}
    assert [e["heading"] for e in _entries(_run(pages))] == ["Introduction"]


# part headings, wrapped headings and runs in more detail


def test_a_part_heading_over_two_lines_is_one_entry_boxed_on_both():
    elements = [_heading("Table of Contents", 100.0), _heading("THE FIRST", 120.0), _heading("PART", 134.0),
                *_row("A brief outline", "[1]", 154.0)]
    md = _run({1: elements})
    assert [(e["heading"], e["paragraph"]) for e in _entries(md)] == [("THE FIRST PART", "1"), ("A brief outline", "1")]
    assert md.fields["table_of_contents"].bbox[1] == 120.0


def test_the_last_held_line_decides_whether_the_held_lines_are_a_part_heading():
    elements = [_heading("Table of Contents", 100.0), _heading("Background", 120.0), _heading("THE APPEAL", 134.0),
                *_row("A brief outline", "[1]", 154.0)]
    assert [e["heading"] for e in _entries(_run({1: elements}))] == ["Background THE APPEAL", "A brief outline"]


def test_a_part_heading_over_a_page_break_is_filed_on_its_first_page():
    page1 = [_heading("Table of Contents", 100.0), _heading("INTRODUCTION", 700.0)]
    page2 = [_heading("AND SUMMARY", 60.0), *_row("A brief outline", "[1]", 80.0)]
    entry = _entries(_run({1: page1, 2: page2}))[0]
    assert (entry["heading"], entry["page"], entry["bbox"][1]) == ("INTRODUCTION AND SUMMARY", 1, 700.0)


def test_the_field_box_keeps_to_the_first_page_when_a_heading_wraps_over_a_page_break():
    page1 = _simple(("Introduction", "[1]")) + [_heading("A long heading that starts here and", 700.0)]
    page2 = _row("carries on to the next page", "[101]", 60.0)
    assert [b["page"] for b in _run({1: page1, 2: page2}).fields["table_of_contents"].boxes] == [1]


def test_the_field_box_covers_only_the_closing_line_of_a_wrapped_heading():
    elements = [_heading("Table of Contents", 100.0), _heading("A heading that wraps over", 120.0),
                *_row("two printed lines", "[9]", 140.0)]
    assert _run({1: elements}).fields["table_of_contents"].bbox[1] == 140.0


def test_a_wrapped_row_with_lines_held_does_not_absorb_the_line_below_it():
    elements = [_heading("Table of Contents", 100.0), _heading("A heading that wraps over", 120.0),
                *_row("two printed lines", "[9]", 134.0), _heading("lower case line", 148.0),
                *_row("Next row", "[20]", 162.0)]
    assert [e["heading"] for e in _entries(_run({1: elements}))] == [
        "A heading that wraps over two printed lines", "lower case line Next row"]


def test_a_continuation_is_measured_from_the_last_line_taken():
    elements = [_heading("Table of Contents", 100.0), *_row("Continuity: substantial", "[175]", 120.0),
                _heading("interruption of", 134.0), _heading("the period", 148.0), _heading("of occupation", 162.0)]
    assert _entries(_run({1: elements}))[0]["heading"] == "Continuity: substantial interruption of the period of occupation"


def test_a_page_number_between_continuations_does_not_stop_them():
    elements = [_heading("Table of Contents", 100.0), *_row("Continuity: substantial", "[175]", 120.0),
                _heading("12", 128.0, x0=300.0), _heading("interruption", 134.0)]
    assert _entries(_run({1: elements}))[0]["heading"] == "Continuity: substantial interruption"


def test_a_paragraph_marker_below_a_row_is_not_its_continuation():
    elements = _simple(("Introduction", "[1]")) + [_heading("[2] and so on", 134.0 + 6.0)]
    assert [e["heading"] for e in _entries(_run({1: elements}))] == ["Introduction"]


def test_a_lower_case_footer_below_a_row_is_not_its_continuation():
    elements = _simple(("Introduction", "[1]")) + [_heading("smith v jones [2020] NZSC 18", 134.0 + 6.0)]
    assert [e["heading"] for e in _entries(_run({1: elements}))] == ["Introduction"]


def test_a_lower_case_line_that_closes_on_a_pinpoint_of_its_own_is_the_next_entry():
    elements = [_heading("Table of Contents", 100.0), *_row("Introduction", "[1]", 120.0),
                *_row("the second part", "[2]", 134.0)]
    assert [e["heading"] for e in _entries(_run({1: elements}))] == ["Introduction", "the second part"]


def test_a_line_with_no_words_does_not_stop_a_row_absorbing_its_continuation():
    elements = [_heading("Table of Contents", 100.0), _heading("", 130.0), *_row("Introduction", "[1]", 150.0),
                _heading("more", 164.0)]
    assert _entries(_run({1: elements}))[0]["heading"] == "Introduction more"


def test_a_row_set_as_one_span_that_has_only_a_leader_before_its_pinpoint_is_no_entry():
    elements = _simple(("Introduction", "[1]")) + [_heading("........ [5]", 160.0, x0=300.0)]
    assert [e["heading"] for e in _entries(_run({1: elements}))] == ["Introduction"]


def test_whitespace_inside_a_heading_is_collapsed():
    assert _entries(_run({1: _simple(("Wide  gap  here", "[1]"))}))[0]["heading"] == "Wide gap here"


def test_a_bold_pinpoint_is_not_part_of_the_heading_run():
    elements = [_heading("Table of Contents", 100.0), _heading("Introduction", 120.0, bold=True),
                word("[1]", 500.0, 120.0, width=24, bold=True)]
    assert [r["text"] for r in _entries(_run({1: elements}))[0]["bold_runs"]] == ["Introduction"]


def test_an_italic_run_on_the_second_line_of_a_wrapped_heading_is_found():
    elements = [_heading("Table of Contents", 100.0), _heading("The rule in", 120.0),
                _heading("and also", 134.0), _heading("Smith v Jones", 134.0, x0=190.0, italic=True),
                _pinpoint("[5]", 134.0)]
    entry = _entries(_run({1: elements}))[0]
    assert [(r["text"], r["start"]) for r in entry["italic_runs"]] == [("Smith v Jones", 21)]


def test_a_row_set_as_one_italic_span_has_a_run_that_cannot_be_located_in_its_heading():
    elements = [_heading("Table of Contents", 100.0), _heading("Introduction ........ [31]", 120.0, italic=True)]
    run = _entries(_run({1: elements}))[0]["italic_runs"][0]
    assert run["text"] == "Introduction ........ [31]"
    assert "start" not in run


# which lines of a page are read, in more detail


def test_a_small_line_ending_the_page_with_no_rule_is_not_held_for_the_next_page():
    page1 = _simple(("Introduction", "[1]")) + [word("A footnote with no number", 113.0, 700.0, size=APPARATUS, width=150)]
    page2 = _row("Result", "[40]", 100.0)
    assert [e["heading"] for e in _entries(_run({1: page1, 2: page2}))] == ["Introduction", "Result"]


def test_a_small_line_ending_in_a_lone_pinpoint_span_does_not_make_the_page_read_whole():
    page = _simple(("Introduction", "[1]")) + [word("Some footnote text", 113.0, 700.0, size=APPARATUS, width=100),
                                             word("[12]", PINPOINT_X, 720.0, size=APPARATUS, width=24)]
    assert [e["heading"] for e in _entries(_run({1: page}))] == ["Introduction"]


def test_small_rows_at_the_top_of_a_page_are_read():
    page1 = _simple(("Introduction", "[1]"))
    page2 = [word("Smaller row", 113.0, 40.0, size=APPARATUS, width=70), word("[20]", PINPOINT_X, 40.0, size=APPARATUS, width=24),
             *_row("Next", "[30]", 100.0)]
    assert [e["heading"] for e in _entries(_run({1: page1, 2: page2}))] == ["Introduction", "Smaller row", "Next"]


def test_everything_under_the_rule_is_a_footnote_once_the_first_line_under_it_is_small():
    page = _simple(("Introduction", "[1]")) + [
        word("A footnote", 113.0, 700.0, size=APPARATUS, width=70),
        *_row("second footnote line", "[13]", 720.0)]
    assert [e["heading"] for e in _entries(_run({1: page}, rules={1: 690.0}))] == ["Introduction"]


def test_a_headless_table_whose_pinpoint_sits_a_few_points_off_its_heading_opens():
    elements = [_heading("Introduction", 100.0), _pinpoint("[1]", 103.0), *_row("The appeal", "[12]", 120.0)]
    md = _run({1: elements}, court=HIGH_COURT)
    assert [(e["heading"], e["paragraph"]) for e in _entries(md)] == [("Introduction", "1"), ("The appeal", "12")]


# survivors of the first mutation run


def _between_held_lines(text):
    """A table whose wrapped heading has `text` printed between its two lines."""
    return [_heading("Table of Contents", 100.0), _heading("A heading that wraps", 120.0), _heading(text, 130.0, x0=300.0),
            *_row("over two lines", "[9]", 140.0)]


def test_a_page_number_between_the_held_lines_of_a_heading_is_skipped():
    assert _entries(_run({1: _between_held_lines("123")}))[0]["heading"] == "A heading that wraps over two lines"


def test_a_number_of_four_digits_between_held_lines_is_not_a_page_number():
    assert _entries(_run({1: _between_held_lines("1234")}))[0]["heading"] == "A heading that wraps 1234 over two lines"


def test_a_number_with_words_after_it_is_not_a_page_number():
    assert _entries(_run({1: _between_held_lines("12 apples")}))[0]["heading"] == "A heading that wraps 12 apples over two lines"


def test_a_number_after_words_is_not_a_page_number():
    assert _entries(_run({1: _between_held_lines("Part 12")}))[0]["heading"] == "A heading that wraps Part 12 over two lines"


def _ends_with_held(word_text):
    return [*_simple(("Introduction", "[1]")), _heading(word_text, 160.0), _heading("[1] First paragraph.", 200.0)]


@pytest.mark.parametrize("opening", ["Appendix", "Appendices", "Annexure 1", "Annex", "Schedule 2", "appendix a"])
def test_a_row_that_names_an_appendix_or_schedule_is_kept_when_the_table_ends(opening):
    entries = _entries(_run({1: _ends_with_held(opening)}))
    assert [(e["heading"], e["paragraph"]) for e in entries][1:] == [(opening, None)]


def test_a_word_that_only_starts_with_schedule_is_not_a_row_that_names_one():
    assert [e["heading"] for e in _entries(_run({1: _ends_with_held("Schedules of fees")}))] == ["Introduction"]


def test_a_box_is_rounded_to_two_places():
    elements = [_heading("Table of Contents", 100.0), *_row("Introduction", "[1]", 120.1234)]
    assert _entries(_run({1: elements}))[0]["bbox"][1] == 120.12


def test_a_table_is_found_in_a_document_with_no_court():
    elements = _simple(("Introduction", "[1]"))
    assert [e["heading"] for e in _entries(_run({1: elements}, court=None))] == ["Introduction"]


def test_a_court_printed_in_lower_case_is_still_the_high_court():
    elements = [*_row("Introduction", "[1]", 100.0), *_row("The appeal", "[12]", 120.0)]
    assert _entries(_run({1: elements}, court="in the high court of new zealand")) is not None


def test_a_part_heading_over_two_lines_is_boxed_on_every_one_of_its_lines():
    elements = [_heading("Table of Contents", 100.0), _heading("THE FIRST", 120.0),
                word("PART", 113.0, 134.0, width=500.0), *_row("A brief outline", "[1]", 154.0)]
    assert _run({1: elements}).fields["table_of_contents"].bbox[2] == 613.0  # the wide second line


def test_a_blank_line_does_not_stop_a_small_set_table_being_read_whole():
    small = [word("Table of Contents", 113.0, 100.0, size=APPARATUS, width=100),
             word("", 113.0, 110.0, size=APPARATUS, width=10),
             word("Introduction", 113.0, 130.0, size=APPARATUS, width=70), word("[1]", PINPOINT_X, 130.0, size=APPARATUS, width=24),
             word("more", 113.0, 142.0, size=APPARATUS, width=30)]
    assert _entries(_run({1: small}))[0]["heading"] == "Introduction more"
