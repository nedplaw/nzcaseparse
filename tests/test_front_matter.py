from nzcaseparse.metadata.front_matter import front_matter_lines
from tests.factories import make_doc, word

COURT = "IN THE SUPREME COURT OF NEW ZEALAND"
FOOTER = "SMITH v JONES [2020] NZSC 92 [30 January 2020]"


def _w(text, top, x0=113.0, width=None, size=12.0):
    return word(text, x0, top, size=size, width=width if width is not None else len(text) * 6)


def _para(n, top, page=1):
    return [word(f"[{n}]", 113, top, width=20, page=page), word("The appeal is dismissed.", 150, top, width=200, page=page)]


def _texts(doc, **kw):
    return [ln.text for ln in front_matter_lines(doc, **kw)]


def _intituling():
    return [_w(COURT, 80), _w("BETWEEN", 110), _w("ALPHA LIMITED", 125), _w("Plaintiff", 140),
            _w("AND", 155), _w("BETA LIMITED", 170)]


# -- where the front matter ends --------------------------------------------

def test_the_front_matter_runs_to_the_first_paragraph():
    doc = make_doc({1: _intituling() + _para(1, 300)})
    assert _texts(doc) == [COURT, "BETWEEN", "ALPHA LIMITED", "Plaintiff", "AND", "BETA LIMITED"]


def test_a_disposition_heading_ends_the_front_matter():
    doc = make_doc({1: _intituling() + [_w("JUDGMENT OF THE COURT", 250), _w("Some order text", 280)] + _para(1, 400)})
    assert _texts(doc) == [COURT, "BETWEEN", "ALPHA LIMITED", "Plaintiff", "AND", "BETA LIMITED"]


def test_a_misprinted_citation_does_not_end_the_front_matter():
    doc = make_doc({1: [_w(COURT, 80), _w("[200] NZSC 375", 95)] + _para(1, 300)})
    assert _texts(doc) == [COURT, "[200] NZSC 375"]


def test_a_paragraph_number_above_the_court_line_does_not_end_the_front_matter():
    banner = _w("[68] OF THE JUDGMENT MAY NOT BE PUBLISHED", 50)
    doc = make_doc({1: [banner] + _intituling() + _para(1, 300)})
    assert _texts(doc)[:2] == ["[68] OF THE JUDGMENT MAY NOT BE PUBLISHED", COURT]


def test_a_paragraph_number_above_a_lower_case_court_line_still_ends_the_front_matter():
    doc = make_doc({1: [_w("[68] The Court said so.", 50), _w("in the supreme court of new zealand", 80)]})
    assert _texts(doc) == []


def test_the_scan_covers_three_pages_and_no_more():
    doc = make_doc({n: [_w(f"line on page {n}", 100)] for n in (1, 2, 3, 4)})
    assert _texts(doc) == ["line on page 1", "line on page 2", "line on page 3"]


def test_the_scan_goes_on_to_page_two_when_page_one_has_no_paragraph():
    doc = make_doc({1: _intituling(), 2: [_w("Judgment: 5 May 2024", 100)] + _para(1, 200, page=2)})
    assert _texts(doc)[-1] == "Judgment: 5 May 2024"


# -- what is dropped --------------------------------------------------------

def test_a_one_line_running_footer_is_dropped():
    doc = make_doc({1: _intituling() + [_w(FOOTER, 770, size=10.0, width=300)] + _para(1, 300)})
    assert FOOTER not in _texts(doc)


def test_a_wrapped_running_footer_is_dropped_whole():
    first = "SMITH AND OTHERS v THE VERY LONG NAMED DEFENDANT LIMITED AND"
    second = "ANOTHER [2020] NZSC 92 [30 January 2020]"
    doc = make_doc({1: _intituling() + [_w(first, 760, size=10.0, width=330), _w(second, 770.5, size=10.0, width=250)] + _para(1, 300)})
    assert _texts(doc) == [COURT, "BETWEEN", "ALPHA LIMITED", "Plaintiff", "AND", "BETA LIMITED"]


def test_a_line_that_is_only_a_number_is_dropped_but_a_date_is_kept():
    doc = make_doc({1: [_w(COURT, 80), _w("12", 100), _w("123", 110), _w("12 March 2024", 120), _w("1234", 130)] + _para(1, 300)})
    assert _texts(doc) == [COURT, "12 March 2024", "1234"]


def test_a_blank_line_is_dropped():
    doc = make_doc({1: [_w(COURT, 80), _w("", 100, width=10)] + _para(1, 300)})
    assert _texts(doc) == [COURT]


# -- a party list continued on the next page --------------------------------

def _first_page_with_marker(marker_elements):
    return _intituling() + marker_elements + [_w("Court: Smith J", 220)]


def _second_page_run():
    return [_w("GAMMA LIMITED", 80), _w("Third Defendant", 95)] + _para(1, 200, page=2)


def test_a_role_followed_by_a_continuation_marker_on_the_same_row_is_cut_back_to_the_role():
    row = [_w("Second Defendant", 185, width=90), _w("Cont Over", 185, x0=400, width=50)]
    doc = make_doc({1: _first_page_with_marker(row), 2: _second_page_run()})
    assert _texts(doc) == [COURT, "BETWEEN", "ALPHA LIMITED", "Plaintiff", "AND", "BETA LIMITED", "Second Defendant",
                           "GAMMA LIMITED", "Third Defendant", "Court: Smith J"]


def test_a_marker_on_its_own_line_is_dropped_and_the_next_page_is_spliced_in_where_it_stood():
    doc = make_doc({1: _first_page_with_marker([_w("Second Defendant", 185), _w("Continued over", 200)]),
                    2: _second_page_run()})
    assert _texts(doc) == [COURT, "BETWEEN", "ALPHA LIMITED", "Plaintiff", "AND", "BETA LIMITED", "Second Defendant",
                           "GAMMA LIMITED", "Third Defendant", "Court: Smith J"]


def test_a_role_with_a_status_note_is_not_a_continuation_marker():
    row = [_w("Third Defendant", 185, width=90), _w("[discontinued]", 185, x0=400, width=70)]
    doc = make_doc({1: _first_page_with_marker(row) + _para(1, 300)})
    assert "Third Defendant [discontinued]" in _texts(doc)


def test_with_no_marker_the_label_after_a_role_on_page_one_stands_in_for_one():
    page1 = _intituling() + [_w("Second Defendant", 185), _w("Judgment: 5 May 2024", 200), _w("JUDGMENT OF THE COURT", 250)]
    doc = make_doc({1: page1, 2: _second_page_run()})
    assert _texts(doc) == [COURT, "BETWEEN", "ALPHA LIMITED", "Plaintiff", "AND", "BETA LIMITED", "Second Defendant",
                           "GAMMA LIMITED", "Third Defendant", "Judgment: 5 May 2024"]


def test_a_second_page_that_opens_with_no_party_role_adds_nothing():
    page1 = _intituling() + [_w("Second Defendant", 185), _w("Judgment: 5 May 2024", 200), _w("JUDGMENT OF THE COURT", 250)]
    page2 = [_w("The history of this litigation.", 80)] + _para(1, 200, page=2)
    doc = make_doc({1: page1, 2: page2})
    assert _texts(doc)[-2:] == ["Second Defendant", "Judgment: 5 May 2024"]


def test_a_lower_case_line_that_reads_like_a_role_is_not_a_party():
    page1 = _intituling() + [_w("Second Defendant", 185), _w("Judgment: 5 May 2024", 200), _w("JUDGMENT OF THE COURT", 250)]
    page2 = [_w("appellant in persuading the Court that", 80)] + _para(1, 200, page=2)
    assert _texts(make_doc({1: page1, 2: page2}))[-2:] == ["Second Defendant", "Judgment: 5 May 2024"]


def test_with_no_marker_and_the_scan_running_on_past_page_one_nothing_is_spliced():
    page1 = _intituling() + [_w("Second Defendant", 185), _w("Court: Smith J", 200)]
    page2 = [_w("GAMMA LIMITED", 80), _w("Third Defendant", 95)] + _para(1, 200, page=2)
    assert _texts(make_doc({1: page1, 2: page2})) == [
        COURT, "BETWEEN", "ALPHA LIMITED", "Plaintiff", "AND", "BETA LIMITED", "Second Defendant", "Court: Smith J",
        "GAMMA LIMITED", "Third Defendant"]


def test_an_on_the_papers_line_under_the_last_role_goes_in_after_the_continued_list():
    page1 = _intituling() + [_w("Second Defendant", 185), _w("On the papers", 195), _w("Judgment: 5 May 2024", 205),
                             _w("JUDGMENT OF THE COURT", 250)]
    doc = make_doc({1: page1, 2: _second_page_run()})
    assert _texts(doc)[-5:] == ["Second Defendant", "GAMMA LIMITED", "Third Defendant", "On the papers", "Judgment: 5 May 2024"]


def test_a_role_and_marker_row_on_a_later_page_is_kept_as_printed_while_an_earlier_marker_is_open():
    page2 = [_w("GAMMA LIMITED", 80), _w("Third Defendant", 95, width=90), _w("Cont Over", 95, x0=400, width=50)] + _para(1, 200, page=2)
    first_page = _first_page_with_marker([_w("Second Defendant", 185, width=90), _w("Cont Over", 185, x0=400, width=50)])
    assert "Third Defendant Cont Over" in _texts(make_doc({1: first_page, 2: page2}))


def test_the_continued_party_run_stops_before_a_label_on_the_next_page():
    page2 = [_w("GAMMA LIMITED", 80), _w("Third Defendant", 95), _w("Counsel: A Smith for X", 110), _w("Fourth Defendant", 125)] + _para(1, 200, page=2)
    first_page = _first_page_with_marker([_w("Second Defendant", 185), _w("Continued over", 200)])
    assert _texts(make_doc({1: first_page, 2: page2})) == [
        COURT, "BETWEEN", "ALPHA LIMITED", "Plaintiff", "AND", "BETA LIMITED", "Second Defendant",
        "GAMMA LIMITED", "Third Defendant", "Court: Smith J", "Counsel: A Smith for X", "Fourth Defendant"]


def test_a_marker_line_on_the_next_page_is_left_out_of_the_continued_run():
    page2 = [_w("GAMMA LIMITED", 80), _w("Third Defendant", 95), _w("Continued over", 110), _w("Fourth Defendant", 125)] + _para(1, 200, page=2)
    first_page = _first_page_with_marker([_w("Second Defendant", 185), _w("Continued over", 200)])
    assert _texts(make_doc({1: first_page, 2: page2})) == [
        COURT, "BETWEEN", "ALPHA LIMITED", "Plaintiff", "AND", "BETA LIMITED", "Second Defendant",
        "GAMMA LIMITED", "Third Defendant", "Fourth Defendant", "Court: Smith J", "Continued over"]


def test_the_continued_run_stops_at_the_page_where_a_paragraph_begins():
    page2 = [_w("GAMMA LIMITED", 80), _w("Third Defendant", 95)] + _para(1, 200, page=2)
    page3 = [_w("DELTA LIMITED", 80), _w("Fourth Defendant", 95)]
    first_page = _first_page_with_marker([_w("Second Defendant", 185), _w("Continued over", 200)])
    assert _texts(make_doc({1: first_page, 2: page2, 3: page3}))[7:] == ["GAMMA LIMITED", "Third Defendant", "Court: Smith J"]
