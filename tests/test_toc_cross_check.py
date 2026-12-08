from __future__ import annotations

from nzcaseparse.toc_cross_check import cross_check_key, toc_cross_check_warnings


def _heading(text, before_paragraph, page=1, top=0.0):
    return {"text": text, "page": page, "bbox": (0, top, 1, top + 1), "before_paragraph": before_paragraph}


def _entry(heading, paragraph):
    return {"heading": heading, "paragraph": paragraph, "page": 1, "bbox": (0, 0, 1, 1)}


def _block(start_paragraph, has_toc):
    return {"start_paragraph": start_paragraph, "table_of_contents": [{}] if has_toc else []}


def test_key_keeps_lower_case_letters_and_digits_only():
    assert cross_check_key("Clause 3: Standard of Care") == "clause3standardofcare"


def test_key_drops_a_dot_leader_and_reads_curly_apostrophes_as_straight():
    assert cross_check_key("The brief ..........") == "thebrief"
    assert cross_check_key("The Crown’s case") == cross_check_key("The Crown's case")


def test_no_table_of_contents_gives_no_warnings():
    assert toc_cross_check_warnings([], [_heading("Introduction", "1")]) == []


def test_matching_headings_give_no_warnings():
    toc = [_entry("Introduction", "1"), _entry("Result", "10")]
    assert toc_cross_check_warnings(toc, [_heading("Introduction", "1"), _heading("Result", "10")]) == []


def test_a_captured_heading_with_no_entry_is_flagged_with_its_paragraph():
    toc = [_entry("Introduction", "1")]
    headings = [_heading("Introduction", "1"), _heading("Under the Agreement, parties are to communicate", "30")]
    assert toc_cross_check_warnings(toc, headings) == [
        "captured heading not found in table_of_contents: "
        "'Under the Agreement, parties are to communicate' (before paragraph 30)"
    ]


def test_an_entry_with_no_heading_is_flagged():
    toc = [_entry("Introduction", "1"), _entry("Background", "5")]
    assert toc_cross_check_warnings(toc, [_heading("Introduction", "1")]) == [
        "table_of_contents heading not found in body headings: 'Background'"
    ]


def test_a_paragraph_mismatch_is_flagged_with_both_numbers():
    assert toc_cross_check_warnings([_entry("Background", "13")], [_heading("Background", "8")]) == [
        "heading 'Background' precedes paragraph 8 but table_of_contents lists it before paragraph 13"
    ]


def test_a_heading_with_no_paragraph_is_never_a_mismatch():
    assert toc_cross_check_warnings([_entry("Background", "13")], [_heading("Background", None)]) == []


def test_punctuation_and_dot_leaders_do_not_stop_a_match():
    toc = [
        _entry("Question Two Did the Court wrongly decide", "25"),
        _entry("Affidavit of A Person, dated 1 June 2023", "13"),
        _entry("The challenges to the brief ................", "23"),
        _entry("Clause 3 Standard of Care", "51"),
    ]
    headings = [
        _heading("Question Two – Did the Court wrongly decide", "25"),
        _heading("Affidavit of A Person dated 1 June 2023", "13"),
        _heading("The challenges to the brief", "23"),
        _heading("Clause 3: Standard of Care", "51"),
    ]
    assert toc_cross_check_warnings(toc, headings) == []


def test_a_pinpoint_on_the_heading_is_cut_before_matching():
    assert toc_cross_check_warnings([_entry("Background", "5")], [_heading("Background [5]", "5")]) == []


def test_a_heading_with_a_few_extra_words_near_matches_its_entry():
    toc = [_entry("found that there was a reasonable possibility", "20")]
    assert toc_cross_check_warnings(toc, [_heading("found a reasonable possibility", "20")]) == []


def test_five_extra_words_are_too_many_for_a_near_match():
    toc = [_entry("one two three four five six seven", "20")]
    assert len(toc_cross_check_warnings(toc, [_heading("one two", "20")])) == 2


def test_near_match_skips_an_entry_already_taken():
    toc = [_entry("found that there was a reasonable possibility", "20")]
    headings = [_heading("found a reasonable possibility", "20"), _heading("found a reasonable possibility", "21")]
    warnings = toc_cross_check_warnings(toc, headings)
    assert warnings == [
        "captured heading not found in table_of_contents: 'found a reasonable possibility' (before paragraph 21)"
    ]


def test_a_one_letter_typo_on_the_same_paragraph_matches():
    assert toc_cross_check_warnings(
        [_entry("Can a blogger be a news medium?", "43")], [_heading("Can a blog be a news medium?", "43")]
    ) == []


def test_a_similar_heading_on_another_paragraph_is_flagged():
    toc = [_entry("Can a blogger be a news medium?", "43")]
    assert len(toc_cross_check_warnings(toc, [_heading("Can a blog be a news medium?", "60")])) == 2


def test_a_heading_with_no_paragraph_gets_no_typo_match():
    toc = [_entry("Can a blogger be a news medium?", "43")]
    assert len(toc_cross_check_warnings(toc, [_heading("Can a blog be a news medium?", None)])) == 2


def test_an_unrelated_heading_on_the_same_paragraph_is_flagged_both_ways():
    assert len(toc_cross_check_warnings([_entry("Background", "1")], [_heading("Introduction", "1")])) == 2


def test_a_repeated_heading_pairs_with_the_row_on_its_own_paragraph():
    text = "Holds the specified area in accordance with tikanga"
    toc = [_entry(text, "79"), _entry("“" + text + "”", "178"), _entry(text, "200"), _entry(text, "280")]
    headings = [_heading(text, "79"), _heading(text, "200"), _heading(text, "280")]
    warnings = toc_cross_check_warnings(toc, headings)
    assert len(warnings) == 1 and "not found in body headings" in warnings[0]


def test_a_repeated_heading_with_no_row_on_its_paragraph_takes_the_next_row_and_reports_it():
    toc = [_entry("Submissions", "10"), _entry("Submissions", "40")]
    warnings = toc_cross_check_warnings(toc, [_heading("Submissions", "12")])
    assert warnings[0] == (
        "heading 'Submissions' precedes paragraph 12 but table_of_contents lists it before paragraph 10"
    )
    assert len(warnings) == 2


def test_recurring_headings_pair_in_document_order():
    toc = [_entry("Submissions", "10"), _entry("Assessment", "15"), _entry("Submissions", "40")]
    headings = [_heading("Submissions", "10"), _heading("Assessment", "15"), _heading("Submissions", "40")]
    assert toc_cross_check_warnings(toc, headings) == []


def test_an_appendix_row_with_no_paragraph_is_not_expected_in_the_body():
    toc = [_entry("Introduction", "1"), _entry("Appendix", None)]
    assert toc_cross_check_warnings(toc, [_heading("Introduction", "1")]) == []


def test_headings_in_a_later_block_with_no_table_of_contents_are_not_checked():
    toc = [_entry("Introduction", "1")]
    headings = [_heading("Introduction", "1"), _heading("The documentation", "105")]
    assert toc_cross_check_warnings(toc, headings, reasons=[_block("1", True), _block("103", False)]) == []


def test_the_block_range_starts_at_its_first_paragraph_and_ends_before_the_next():
    toc = [_entry("Introduction", "1")]
    reasons = [_block("1", True), _block("103", False), _block("127", True)]
    assert toc_cross_check_warnings(toc, [_heading("Intro stray", "102")], reasons=reasons) != []
    assert toc_cross_check_warnings(toc, [_heading("Stray", "103")], reasons=reasons) == [
        "table_of_contents heading not found in body headings: 'Introduction'"
    ]
    assert toc_cross_check_warnings(toc, [_heading("Stray", "126")], reasons=reasons) == [
        "table_of_contents heading not found in body headings: 'Introduction'"
    ]
    assert len(toc_cross_check_warnings(toc, [_heading("Stray", "127")], reasons=reasons)) == 2


def test_a_block_with_no_table_of_contents_runs_to_the_end_when_it_is_last():
    toc = [_entry("Introduction", "1")]
    reasons = [_block("1", True), _block("103", False)]
    assert toc_cross_check_warnings(toc, [_heading("Stray", "900")], reasons=reasons) == [
        "table_of_contents heading not found in body headings: 'Introduction'"
    ]


def test_a_heading_in_the_block_that_owns_the_table_is_still_checked():
    toc = [_entry("Introduction", "1")]
    reasons = [_block("1", True), _block("103", False)]
    warnings = toc_cross_check_warnings(toc, [_heading("Introduction", "1"), _heading("Stray", "50")], reasons=reasons)
    assert len(warnings) == 1 and "Stray" in warnings[0]


def test_a_block_with_no_numeric_start_is_ignored():
    toc = [_entry("Introduction", "1")]
    reasons = [{"start_paragraph": None, "table_of_contents": []}]
    assert len(toc_cross_check_warnings(toc, [_heading("Stray", "5")], reasons=reasons)) == 2


def test_a_heading_with_no_paragraph_is_never_in_a_block_without_a_table():
    toc = [_entry("Introduction", "1")]
    reasons = [_block("1", False)]
    assert len(toc_cross_check_warnings(toc, [_heading("Stray", None)], reasons=reasons)) == 2


def test_headings_inside_a_summary_of_reasons_are_not_checked():
    toc = [_entry("Background", "5")]
    spans = [(1, 100.0, 2, 50.0)]
    assert toc_cross_check_warnings(
        toc, [_heading("Background", None, page=1, top=200.0), _heading("Background", "5", page=3)], summary_spans=spans
    ) == []


def test_the_summary_span_includes_its_start_and_excludes_its_end():
    toc = [_entry("Introduction", "1")]
    spans = [(1, 100.0, 2, 50.0)]
    assert len(toc_cross_check_warnings(toc, [_heading("Stray", "1", page=1, top=100.0)], summary_spans=spans)) == 1
    assert len(toc_cross_check_warnings(toc, [_heading("Stray", "1", page=2, top=50.0)], summary_spans=spans)) == 2
    assert len(toc_cross_check_warnings(toc, [_heading("Stray", "1", page=1, top=99.0)], summary_spans=spans)) == 2


def test_a_heading_in_a_later_span_is_skipped_too():
    spans = [(1, 0.0, 1, 10.0), (4, 0.0, 5, 0.0)]
    toc = [_entry("Introduction", "1")]
    assert toc_cross_check_warnings(toc, [_heading("Stray", "1", page=4, top=5.0)], summary_spans=spans) == [
        "table_of_contents heading not found in body headings: 'Introduction'"
    ]


def test_two_headings_on_one_paragraph_that_read_only_somewhat_alike_are_not_one():
    toc = [_entry("The second ground", "7")]
    assert len(toc_cross_check_warnings(toc, [_heading("The first ground", "7")])) == 2


def test_a_near_match_moves_on_to_the_next_entry_when_the_first_is_taken():
    toc = [_entry("alpha beta gamma delta", "1"), _entry("alpha beta gamma delta epsilon", "2")]
    headings = [_heading("alpha beta gamma", "1"), _heading("alpha beta gamma", "2")]
    assert toc_cross_check_warnings(toc, headings) == []


def test_exactly_four_extra_words_still_near_match():
    toc = [_entry("one two three four five six", "3")]
    assert toc_cross_check_warnings(toc, [_heading("one two", "3")]) == []


def test_a_heading_with_no_words_matches_nothing():
    toc = [_entry("Short title", "3")]
    assert len(toc_cross_check_warnings(toc, [_heading("—", "3")])) == 2


def test_extra_words_that_do_not_keep_the_order_are_not_a_near_match():
    toc = [_entry("one two three", "3")]
    assert len(toc_cross_check_warnings(toc, [_heading("one four", "3")])) == 2


def test_the_row_on_the_headings_paragraph_is_removed_not_the_first_row():
    toc = [_entry("Submissions", "10"), _entry("Submissions", "40")]
    headings = [_heading("Submissions", "40"), _heading("Submissions", "10")]
    assert toc_cross_check_warnings(toc, headings) == []
