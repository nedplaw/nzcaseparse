from nzcaseparse.layout import group_lines
from nzcaseparse.solicitor_trailer import (
    cover_page_solicitors, extract_trailer, split_solicitors, trailer_continuation_records)
from tests.factories import make_doc, word

STEP = 14.0  # a line height is 13.8pt: a 0.2pt gap
PAGE_WIDTH = 612.0
SHORT = 200.0  # a line this wide ends far short of the right edge
FULL = 450.0  # a line this wide runs to within 62pt of the right edge


def _lines(*rows, page=1):
    """`rows` are (text, width) or text; one line each, STEP apart."""
    elements = []
    for index, row in enumerate(rows):
        text, width = row if isinstance(row, tuple) else (row, SHORT)
        elements.append(word(text, 100.0, 100.0 + index * STEP, width=width, page=page))
    return group_lines(make_doc({page: elements}).page_elements(page))


def _firms(*rows):
    return [(record["firm or name"], record["for"]) for record in split_solicitors(_lines(*rows), PAGE_WIDTH)]


# records


def test_a_solicitors_label_then_one_line_per_firm_gives_a_record_each():
    assert _firms("Solicitors:", "Smith & Co, Auckland for Appellant", "Jones Law, Wellington for Respondent") == [
        ("Smith & Co, Auckland", "Appellant"), ("Jones Law, Wellington", "Respondent")]


def test_a_firm_with_no_for_has_no_party():
    assert _firms("Solicitors:", "Crown Law Office, Wellington") == [("Crown Law Office, Wellington", None)]


def test_the_label_may_be_singular_and_a_colon_is_optional_when_it_is_the_whole_line():
    assert _firms("Solicitor:", "Smith & Co for X") == [("Smith & Co", "X")]
    assert _firms("Solicitors", "Smith & Co for X") == [("Smith & Co", "X")]
    assert _firms("Solicitors/Counsel:", "Smith & Co for X") == [("Smith & Co", "X")]


def test_text_on_the_label_line_is_a_record_of_its_own():
    assert _firms("Solicitors: Smith & Co for X", "Jones Law for Y") == [("Smith & Co", "X"), ("Jones Law", "Y")]


def test_a_stray_mark_after_the_label_is_not_a_record():
    assert _firms("Solicitors: .", "Smith & Co for X") == [("Smith & Co", "X")]


def test_a_bracketed_for_belongs_to_neither_half():
    assert _firms("Solicitors:", "Smith & Co (for Plaintiff)") == [("Smith & Co", "Plaintiff")]


def test_a_trailing_comma_is_dropped_from_the_firm():
    assert _firms("Solicitors:", "Smith & Co, for X") == [("Smith & Co", "X")]


def test_a_record_carries_its_page_and_the_box_of_each_line():
    records = split_solicitors(_lines("Solicitors:", "Smith & Co for X"), PAGE_WIDTH)
    assert records[0]["_page"] == 1 and len(records[0]["_boxes"]) == 1 and records[0]["_boxes"][0][1] == 114.0


def test_copy_to_recipients_are_records_of_kind_copy_to():
    records = split_solicitors(_lines("Copy to:", "A B Smith", "C D Jones"), PAGE_WIDTH)
    assert [(r["firm or name"], r["kind"]) for r in records] == [("A B Smith", "copy_to"), ("C D Jones", "copy_to")]


def test_text_on_the_copy_to_line_is_a_copy_record():
    records = split_solicitors(_lines("Copy to: A B Smith"), PAGE_WIDTH)
    assert [(r["firm or name"], r["kind"]) for r in records] == [("A B Smith", "copy_to")]


def test_copy_to_with_no_recipient_gives_no_record():
    assert split_solicitors(_lines("Copy to:"), PAGE_WIDTH) == []


def test_a_solicitors_record_has_no_kind():
    assert "kind" not in split_solicitors(_lines("Solicitors:", "Smith & Co for X"), PAGE_WIDTH)[0]


def test_a_copy_to_line_ends_the_firms_and_a_solicitors_line_ends_the_copy_list():
    records = split_solicitors(_lines("Solicitors:", "Smith & Co for X", "Copy to:", "A Smith", "Solicitors:",
                                      "Jones Law for Y"), PAGE_WIDTH)
    assert [(r["firm or name"], r.get("kind")) for r in records] == [
        ("Smith & Co", None), ("A Smith", "copy_to"), ("Jones Law", None)]


def test_a_stop_label_drops_the_lines_after_it_up_to_the_next_solicitors_label():
    for stop in ("Counsel: A B Smith", "To: someone", "Copy:", "Copy for:", "Copy to counsel:", "Copy to"):
        rows = ["Solicitors:", "Smith & Co for X", stop, "Not a firm", "Solicitors:", "Jones Law for Y"]
        if stop.startswith("Copy to") and stop != "Copy to counsel:":
            continue
        assert _firms(*rows) == [("Smith & Co", "X"), ("Jones Law", "Y")], stop


def test_a_stop_label_ends_a_copy_to_list_too():
    records = split_solicitors(_lines("Copy to:", "A Smith", "Counsel: B Jones"), PAGE_WIDTH)
    assert [r["firm or name"] for r in records] == ["A Smith"]


def test_lines_before_any_label_are_ignored():
    assert _firms("Some text", "Solicitors:", "Smith & Co for X") == [("Smith & Co", "X")]


# wrapped records


def test_a_line_running_to_the_right_edge_wraps_onto_the_next():
    assert _firms("Solicitors:", ("Smith & Co, Auckland for the First", FULL), "and Second Appellants") == [
        ("Smith & Co, Auckland", "the First and Second Appellants")]


def test_a_line_ends_its_record_only_when_it_stops_more_than_ninety_five_points_short_of_the_edge():
    following = ("Jones, Law", 30.0)  # narrow, so its first word always fits
    at_gap = 612.0 - 95.0 - 100.0  # x1 = 517: exactly 95pt from the edge
    assert len(_firms("Solicitors:", ("Smith & Co for X", at_gap), following)) == 1
    assert len(_firms("Solicitors:", ("Smith & Co for X", at_gap - 1.0), following)) == 2


def test_a_line_ending_on_a_comma_is_never_a_whole_record():
    assert len(_firms("Solicitors:", "Smith & Co, Auckland for Appellants in CA1/2019,", ("Jones, Law", 30.0))) == 1


def test_a_dangling_word_does_not_end_a_record():
    for tail in ("and", "in", "of", "the"):
        assert len(_firms("Solicitors:", f"Smith & Co for X {tail}", ("Jones, Law", 30.0))) == 1, tail


def test_a_dangling_word_must_be_a_whole_word():
    assert len(_firms("Solicitors:", "Smith & Co for X island", ("Jones, Law", 30.0))) == 2


def test_a_file_reference_on_the_next_line_continues_the_record():
    for reference in ("SC 107/2016", "CA 107/2016", "SC107/2016", "SC 107/16", "CA107/2016"):
        assert len(_firms("Solicitors:", "Smith & Co for Second Respondent", (f"{reference}, x", 30.0))) == 1, reference
    for not_a_reference in ("SC 107, x", "SC 107/2016x, x", "SC 107/1, x", "XX 107/2016, x", "SC 107/20161, x"):
        assert len(_firms("Solicitors:", "Smith & Co for Second Respondent", (not_a_reference, 30.0))) == 2, not_a_reference


def test_a_party_names_tail_with_no_comma_or_for_continues_the_record():
    assert len(_firms("Solicitors:", "Smith & Co for Kiwis Against Seabed", "Mining Inc")) == 1


def test_a_next_line_with_a_comma_or_for_is_a_record_of_its_own():
    assert len(_firms("Solicitors:", "Smith & Co for Kiwis", "Jones Law, Wellington")) == 2
    assert len(_firms("Solicitors:", "Smith & Co for Kiwis", "Jones Law for Y")) == 2


def test_a_firm_line_with_no_for_yet_is_not_joined_to_a_tail_line():
    assert len(_firms("Solicitors:", "Smith & Co", "Jones Law")) == 2


def test_the_next_line_starting_a_fresh_entry_splits_a_full_first_line():
    rows = ("Solicitors:", ("Smith & Co, Lower Hutt for Body Corporate 68792 and Body Corporate 378945", FULL),
            "Gibson Sheat, Wellington for Second Respondents")
    assert _firms(*rows) == [("Smith & Co, Lower Hutt", "Body Corporate 68792 and Body Corporate 378945"),
                             ("Gibson Sheat, Wellington", "Second Respondents")]


def test_prose_with_for_in_it_is_not_split_into_a_second_record():
    rows = ("Solicitors:", ("Smith & Co for the purposes of the trust deed", FULL), "which is set out below")
    assert len(_firms(*rows)) == 1


def test_a_line_whose_next_word_would_not_fit_continues_the_record():
    following = ("abcdefghij more, x", 150.0)  # its first word is 150 * 10 / 18 = 83.3pt wide
    margin = 612.0 * 526.0 / 595.2
    fits = margin - 3.0 - 150.0 * 10 / 18 - 100.0 - 0.5  # width leaving the word just inside the margin
    assert len(_firms("Solicitors:", ("Smith & Co for X", fits), following)) == 2
    assert len(_firms("Solicitors:", ("Smith & Co for X", fits + 2.0), following)) == 1


def test_the_last_group_is_kept_even_if_the_run_ends_mid_wrap():
    assert len(_firms("Solicitors:", ("Smith & Co for X", FULL))) == 1


def test_a_page_width_other_than_a4_moves_the_margin():
    rows = _lines("Solicitors:", ("Smith & Co for X", 400.0), ("Jones, Law", 30.0))
    assert len(split_solicitors(rows, 612.0)) == 2  # 112pt from the edge: a whole record
    assert len(split_solicitors(rows, 480.0)) == 1  # 20pt from the edge: wrapped


# extract_trailer


def test_with_no_label_the_lines_come_back_unchanged():
    lines = _lines("some text", "more text")
    before, records, after = extract_trailer(lines, PAGE_WIDTH)
    assert before == lines and records == [] and after == []


def test_lines_before_and_after_a_trailer_are_returned_apart():
    lines = _lines("resumed text", "Solicitors:", "Smith & Co for X")
    lines += _lines("lower text", page=1)[:0]
    elements = [word("resumed text", 100.0, 100.0, width=SHORT), word("Solicitors:", 100.0, 114.0, width=SHORT),
                word("Smith & Co for X", 100.0, 128.0, width=SHORT), word("footnote text", 100.0, 200.0, width=SHORT)]
    lines = group_lines(make_doc({1: elements}).page_elements(1))
    before, records, after = extract_trailer(lines, PAGE_WIDTH)
    assert [line.text for line in before] == ["resumed text"]
    assert [r["firm or name"] for r in records] == ["Smith & Co"]
    assert [line.text for line in after] == ["footnote text"]


def test_a_copy_to_label_opens_a_trailer_too():
    before, records, after = extract_trailer(_lines("Copy to:", "A Smith"), PAGE_WIDTH)
    assert before == [] and [r["kind"] for r in records] == ["copy_to"] and after == []


def test_a_trailer_run_ends_at_a_gap_over_one_and_eight_tenths_line_heights():
    def after_count(gap):
        elements = [word("Solicitors:", 100.0, 100.0, width=SHORT), word("Smith & Co for X", 100.0, 114.0, width=SHORT),
                    word("later", 100.0, 114.0 + 13.8 + gap, width=SHORT)]
        lines = group_lines(make_doc({1: elements}).page_elements(1))
        return len(extract_trailer(lines, PAGE_WIDTH)[2])
    assert after_count(13.8 * 1.8 - 0.1) == 0
    assert after_count(13.8 * 1.8 + 0.5) == 1


def test_a_trailer_run_ends_at_a_page_change():
    first = [word("Solicitors:", 100.0, 100.0, width=SHORT, page=1)]
    second = [word("Smith & Co for X", 100.0, 100.0, width=SHORT, page=2)]
    doc = make_doc({1: first, 2: second})
    lines = group_lines(doc.page_elements(1)) + group_lines(doc.page_elements(2))
    before, records, after = extract_trailer(lines, PAGE_WIDTH)
    assert records == [] and len(after) == 1


# continuation


def test_a_continuation_page_reads_bare_firm_lines_until_a_label():
    lines = _lines("Smith & Co for X", "Jones Law for Y", "Solicitors:", "Other for Z")
    records, consumed = trailer_continuation_records(lines, PAGE_WIDTH)
    assert [r["firm or name"] for r in records] == ["Smith & Co", "Jones Law"] and consumed == 2


def test_a_continuation_stops_at_a_copy_to_label_and_at_a_gap():
    lines = _lines("Smith & Co for X", "Copy to:", "A Smith")
    assert trailer_continuation_records(lines, PAGE_WIDTH)[1] == 1
    elements = [word("Smith & Co for X", 100.0, 100.0, width=SHORT), word("far below", 100.0, 200.0, width=SHORT)]
    spaced = group_lines(make_doc({1: elements}).page_elements(1))
    assert trailer_continuation_records(spaced, PAGE_WIDTH)[1] == 1


def test_a_continuation_with_no_lines_gives_nothing():
    assert trailer_continuation_records([], PAGE_WIDTH) == ([], 0)


def test_a_continuation_may_run_over_a_page_change():
    first = word("Smith & Co for X", 100.0, 100.0, width=SHORT, page=1)
    second = word("Jones Law for Y", 100.0, 100.0, width=SHORT, page=2)
    doc = make_doc({1: [first], 2: [second]})
    lines = group_lines(doc.page_elements(1)) + group_lines(doc.page_elements(2))
    assert trailer_continuation_records(lines, PAGE_WIDTH)[1] == 2


# cover page


def _cover(elements, **kwargs):
    return cover_page_solicitors(make_doc({1: elements}, **kwargs))


def test_a_cover_page_solicitors_block_is_read():
    elements = [word("JUDGMENT", 100.0, 100.0, width=SHORT), word("Solicitors:", 100.0, 200.0, width=SHORT),
                word("Smith & Co for X", 100.0, 214.0, width=SHORT)]
    assert [(r["firm or name"], r["for"]) for r in _cover(elements)] == [("Smith & Co", "X")]


def test_a_page_with_a_numbered_paragraph_is_not_a_cover_page():
    elements = [word("[1] Text.", 100.0, 100.0, width=SHORT), word("Solicitors:", 100.0, 200.0, width=SHORT),
                word("Smith & Co for X", 100.0, 214.0, width=SHORT)]
    assert _cover(elements) == []


def test_a_cover_page_with_no_label_gives_nothing():
    assert _cover([word("JUDGMENT", 100.0, 100.0, width=SHORT)]) == []


def test_a_document_with_no_pages_gives_nothing():
    assert cover_page_solicitors(make_doc({})) == []


def test_the_running_footer_is_dropped_from_a_cover_page_block():
    elements = [word("Solicitors:", 100.0, 200.0, width=SHORT), word("Smith & Co for X", 100.0, 214.0, width=SHORT),
                word("Smith v Jones [2020] NZHC 5 [1 May 2020]", 100.0, 700.0, width=250.0)]
    assert [r["firm or name"] for r in _cover(elements)] == ["Smith & Co"]


# gaps found by mutation


def test_labels_and_for_are_matched_in_any_case():
    assert [r["kind"] for r in split_solicitors(_lines("COPY TO: A Smith"), PAGE_WIDTH)] == ["copy_to"]
    assert [r["kind"] for r in split_solicitors(_lines("copy to:", "A Smith"), PAGE_WIDTH)] == ["copy_to"]
    assert _firms("Solicitors:", "Smith & Co FOR X") == [("Smith & Co", "X")]
    stopped = _firms("Solicitors:", "Smith & Co for X", "COUNSEL: A", "Not a firm", "Solicitors:", "Jones Law for Y")
    assert stopped == [("Smith & Co", "X"), ("Jones Law", "Y")]


def test_for_is_a_whole_word():
    assert _firms("Solicitors:", "Smith & Co therefor X") == [("Smith & Co therefor X", None)]
    assert len(_firms("Solicitors:", "Smith & Co for Kiwis", ("Mining forum", 30.0))) == 1


def test_a_stop_label_may_be_copy_for_counsel_or_a_bare_copy_to():
    assert _firms("Solicitors:", "Smith & Co for X", "Copy to counsel:", "A", "Solicitors:", "Jones for Y")[-1] == ("Jones", "Y")
    records = split_solicitors(_lines("Solicitors:", "Smith & Co for X", "Copy for:", "A Smith"), PAGE_WIDTH)
    assert [r["firm or name"] for r in records] == ["Smith & Co"]


def test_a_copy_label_with_no_colon_ends_a_solicitors_list_only_as_a_whole_line():
    assert _firms("Solicitors:", "Smith & Co for X", "Copy for counsel", "Not a firm", "Solicitors:", "Jones for Y") == [
        ("Smith & Co", "X"), ("Jones", "Y")]
    assert len(_firms("Solicitors:", "Copying Ltd for X")) == 1


def test_a_repeated_solicitors_label_ends_the_first_list():
    assert _firms("Solicitors:", "A for X", "Solicitors:", "B for Y") == [("A", "X"), ("B", "Y")]


def test_a_new_entry_after_a_line_ending_on_a_comma_does_not_split_the_record():
    rows = ("Solicitors:", ("Smith & Co, Lower Hutt for Body Corporate,", FULL), "Gibson, Wellington for Second Respondents")
    assert len(_firms(*rows)) == 1


def test_a_new_entry_after_a_full_line_with_no_for_does_not_split_the_record():
    assert len(_firms("Solicitors:", ("Smith & Co, Lower Hutt", FULL), "Gibson, Wellington for Second Respondents")) == 1


def test_a_new_entry_needs_a_capital_name_and_a_capital_party():
    def count(second):
        return len(_firms("Solicitors:", ("Smith & Co, Lower Hutt for Body Corporate", FULL), second))
    assert count("Gibson, Wellington for Second Respondents") == 2
    assert count("Gibson, Wellington, for Second Respondents") == 2
    assert count("gibson, Wellington for Second Respondents") == 1
    assert count("Gibson, Wellington for the Second Respondents") == 1
    assert count("Gibson, Wellington for 3 parties") == 1


def test_the_first_word_of_the_next_line_is_taken_from_its_first_span():
    first = word("ab", 100.0, 114.0, width=10.0)
    second = word("cdefghijklmnopqrstuvwxyz abcdefghij", 300.0, 114.0, width=400.0)
    line = group_lines(make_doc({1: [word("Smith & Co", 100.0, 100.0, width=430.0)]}).page_elements(1))[0]
    following = group_lines(make_doc({1: [first, second]}).page_elements(1))[0]
    from nzcaseparse.solicitor_trailer import _next_word_would_not_fit
    assert _next_word_would_not_fit(line, following, 545.0) is False
    assert _next_word_would_not_fit(line, following, 540.0) is True


def test_a_following_line_with_no_text_never_forces_a_wrap():
    from nzcaseparse.solicitor_trailer import _next_word_would_not_fit
    line = _lines("Smith & Co")[0]
    blank = group_lines(make_doc({1: [word(" ", 100.0, 114.0, width=3.0)]}).page_elements(1))
    assert blank == [] or _next_word_would_not_fit(line, blank[0], 0.0) is False


def test_a_continuation_may_cross_a_page_with_a_big_drop():
    first = word("Smith & Co for X", 100.0, 100.0, width=SHORT, page=1)
    second = word("Jones Law for Y", 100.0, 300.0, width=SHORT, page=2)
    doc = make_doc({1: [first], 2: [second]})
    lines = group_lines(doc.page_elements(1)) + group_lines(doc.page_elements(2))
    assert trailer_continuation_records(lines, PAGE_WIDTH)[1] == 2


def test_a_wrapped_record_over_a_page_break_keeps_the_first_page_and_every_box():
    first = word("Smith & Co for the", 100.0, 700.0, width=FULL, page=1)
    second = word("Appellants", 100.0, 60.0, width=SHORT, page=2)
    label = word("Solicitors:", 100.0, 680.0, width=SHORT, page=1)
    doc = make_doc({1: [label, first], 2: [second]})
    lines = group_lines(doc.page_elements(1)) + group_lines(doc.page_elements(2))
    record = split_solicitors(lines, PAGE_WIDTH)[0]
    assert record["_page"] == 1 and len(record["_boxes"]) == 2


def test_a_firm_with_no_for_loses_a_trailing_comma():
    assert _firms("Solicitors:", "Smith & Co,") == [("Smith & Co", None)]


def test_a_bracketed_for_needs_the_bracket_on_both_sides():
    assert _firms("Solicitors:", "Smith & Co for Plaintiff (draft)") == [("Smith & Co", "Plaintiff (draft)")]
    assert _firms("Solicitors:", "Smith & Co (for )") == [("Smith & Co", None)]
    assert _firms("Solicitors:", "Smith & Co (for Plaintiff") == [("Smith & Co (", "Plaintiff")]


def test_a_cover_page_block_is_read_with_the_page_width_and_blank_lines_ignored():
    elements = [word(" ", 100.0, 150.0, width=3.0), word("Solicitors:", 100.0, 200.0, width=SHORT),
                word("Smith & Co for X", 100.0, 214.0, width=400.0), word("Jones, Law", 100.0, 228.0, width=30.0)]
    narrow = cover_page_solicitors(make_doc({1: elements}, width=480.0))
    wide = cover_page_solicitors(make_doc({1: elements}))
    assert len(narrow) == 1 and len(wide) == 2


def test_the_running_footer_is_not_a_cover_page_record():
    elements = [word("Solicitors:", 100.0, 200.0, width=SHORT), word("Smith & Co for X", 100.0, 214.0, width=SHORT),
                word("Smith v Jones [2020] NZHC 5 [1 May 2020]", 100.0, 260.0, width=250.0)]
    records = cover_page_solicitors(make_doc({1: elements}))
    assert [(r["firm or name"], r["for"]) for r in records] == [("Smith & Co", "X")]
