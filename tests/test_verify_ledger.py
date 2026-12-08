from __future__ import annotations

from nzcaseparse.verify.ledger import check_text_ledger

from .factories import PAGE_H, make_doc, word


def _box(*elements):
    return [min(e.bbox[0] for e in elements), min(e.bbox[1] for e in elements),
            max(e.bbox[2] for e in elements), max(e.bbox[3] for e in elements)]


def _result(**over):
    base = {"footnote_markers": [], "paragraphs": [], "headings": [], "footnotes": [], "appendices": [],
            "metadata": {}}
    base.update(over)
    return base


def _para(number, spans, text, **over):
    return {"number": number, "text": text, "boxes": [{"page": 1, "bbox": _box(*spans)}], **over}


def _run(result, *elements, page=1):
    doc = make_doc({page: list(elements)})
    check, removed = check_text_ledger(result, doc)
    return check, removed


def _codes(check):
    return [r.code for r in check.reasons]


def test_a_paragraph_whose_spans_spell_its_text_passes():
    num, a, b = word("[1]", 100, 100), word("The", 140, 100), word("end", 180, 100)
    check, removed = _run(_result(paragraphs=[_para("1", [num, a, b], "The end", printed_number=None)]), num, a, b)
    assert check.name == "text_ledger" and check.passed and removed == []


def test_the_printed_number_is_not_part_of_the_text():
    num, a = word("12", 100, 100), word("Word", 140, 100)
    check, _ = _run(_result(paragraphs=[_para("12", [num, a], "Word")]), num, a)
    assert check.passed


def test_a_lost_span_fails_with_its_page_and_box():
    a, stray = word("Kept", 100, 100), word("Lost", 100, 300)
    check, _ = _run(_result(paragraphs=[_para("1", [a], "Kept")]), a, stray)
    assert not check.passed and _codes(check) == ["text_lost"] and check.reasons[0].page == 1
    assert check.reasons[0].message == "'Lost' is in no output field"


def test_a_changed_word_fails_and_names_both_sides():
    a, b = word("Alpha", 100, 100), word("beta", 160, 100)
    check, _ = _run(_result(paragraphs=[_para("1", [a, b], "Alpha gamma")]), a, b)
    assert _codes(check) == ["text_mismatch"]
    assert check.reasons[0].message == "paragraph [1]: the page has [beta] where the output has [gamma]"
    assert check.reasons[0].bbox is not None


def test_a_missing_word_reads_as_nothing_on_the_output_side():
    a, b = word("Alpha", 100, 100), word("beta", 160, 100)
    check, _ = _run(_result(paragraphs=[_para("1", [a, b], "Alpha")]), a, b)
    assert check.reasons[0].message.endswith("the page has [beta] where the output has [nothing]")


def test_words_printed_as_several_spans_equal_the_joined_word():
    a, b = word("3", 100, 100), word("rd", 106, 98)
    check, _ = _run(_result(paragraphs=[_para("1", [a, b], "3rd")]), a, b)
    assert check.passed


def test_out_of_visual_order_spans_pass_in_reading_order():
    high, low = word("Case", 150, 96), word("The", 100, 100)  # the italic name sits higher, so it sorts first
    check, _ = _run(_result(paragraphs=[_para("1", [high, low], "The Case")]), high, low)
    assert check.passed


def test_a_reordered_text_still_fails():
    a, b = word("Alpha", 100, 100), word("beta", 160, 100)
    check, _ = _run(_result(paragraphs=[_para("1", [a, b], "beta Alpha")]), a, b)
    assert _codes(check) == ["text_mismatch"]


def test_marker_owns_its_span_inside_a_paragraph_box():
    a, mark, b = word("Word", 100, 100), word("1", 130, 98, size=8), word("more", 140, 100)
    marker = {"id": "m1", "page": 1, "marker_bbox": list(mark.bbox)}
    check, _ = _run(_result(footnote_markers=[marker], paragraphs=[_para("1", [a, mark, b], "Word more")]), a, mark, b)
    assert check.passed


def test_footnote_number_is_skipped_and_the_text_compared():
    num, text = word("7", 100, 600, size=10), word("See Smith", 112, 600, size=10)
    fn = {"number": 7, "text": "See Smith", "boxes": [{"page": 1, "bbox": _box(num, text)}]}
    check, _ = _run(_result(footnotes=[fn]), num, text)
    assert check.passed


def test_two_body_items_claiming_one_span_fail():
    a = word("Same", 100, 100)
    result = _result(paragraphs=[_para("1", [a], "Same"), _para("2", [a], "Same")])
    check, _ = _run(result, a)
    assert "claimed_twice" in _codes(check)
    assert "heading" not in check.reasons[0].message and "paragraph [1]" in check.reasons[0].message


def test_metadata_fields_may_share_a_span():
    a = word("Smith", 100, 100)
    md = {"parties": ["x"], "party_blocks": ["y"],
          "provenance": {"parties": {"page": 1, "bbox": _box(a)}, "party_blocks": {"page": 1, "bbox": _box(a)}}}
    check, _ = _run(_result(metadata=md), a)
    assert check.passed


def test_removals_are_listed_with_their_reason_and_a_rounded_box():
    label, number = word("Solicitors:", 100, 300), word("1", 520, PAGE_H - 40)
    check, removed = _run(_result(), label, number)
    assert check.passed
    reasons = {r["text"]: r["reason"] for r in removed}
    assert reasons == {"Solicitors:": "label", "1": "page_number"}
    assert all(len(r["bbox"]) == 4 and r["page"] == 1 for r in removed)


def test_page_number_is_settled_before_a_box_that_runs_over_it():
    a, num = word("Body", 100, 700), word("1", 520, PAGE_H - 40)
    box = {"page": 1, "bbox": [90, 690, 560, PAGE_H]}
    result = _result(paragraphs=[{"number": "1", "text": "Body", "boxes": [box]}])
    check, removed = _run(result, a, num)
    assert check.passed and [r["reason"] for r in removed] == ["page_number"]


def test_running_footer_is_settled_before_a_box_that_runs_over_it():
    a = word("Body", 100, 700)
    foot = word("Smith v Jones [2020] NZSC 5 [3 June 2020]", 100, PAGE_H - 40)
    box = {"page": 1, "bbox": [90, 690, 560, PAGE_H]}
    result = _result(paragraphs=[{"number": "1", "text": "Body", "boxes": [box]}])
    check, removed = _run(result, a, foot)
    assert check.passed and [r["reason"] for r in removed] == ["running_footer"]


def test_column_header_is_settled_before_a_box_that_runs_over_it():
    a, para = word("Body", 100, 200), word("Para", 500, 220)
    box = {"page": 1, "bbox": [90, 190, 560, 300]}
    md = {"table_of_contents": [{"heading": "h", "paragraph": "1"}]}
    result = _result(paragraphs=[{"number": "1", "text": "Body", "boxes": [box]}], metadata=md)
    check, removed = _run(result, a, para)
    assert check.passed and [r["reason"] for r in removed] == ["label"]


def test_a_head_repeated_on_two_pages_is_running_but_once_is_lost():
    doc = make_doc({1: [word("Court Papers 1", 100, 20)], 2: [word("Court Papers 2", 100, 20)]})
    check, removed = check_text_ledger(_result(), doc)
    assert check.passed and [r["reason"] for r in removed] == ["running_header"] * 2
    once = make_doc({1: [word("Court Papers 1", 100, 20)], 2: []})
    check, removed = check_text_ledger(_result(), once)
    assert _codes(check) == ["text_lost"] and removed == []


def test_one_page_footer_citation_is_a_footer_and_so_is_the_line_above_it():
    # above the early running-footer test's range (88% of the page), so only the ledger's own pass finds it
    top = word("Smith and Jones", 100, 660 - 13.8 - 3)
    last = word("[2020] NZSC 5 [3 June 2020]", 100, 660)
    check, removed = _run(_result(), top, last)
    assert check.passed and [r["reason"] for r in removed] == ["running_footer"] * 2


def test_small_caps_heading_row_is_a_label_when_captured():
    a, b = word("T", 100, 100), word("ABLE OF CONTENTS", 108, 100)
    md = {"table_of_contents": [{"heading": "h", "paragraph": "1"}]}
    check, removed = _run(_result(metadata=md), a, b)
    assert check.passed and [r["reason"] for r in removed] == ["label", "label"]


def test_the_appendices_flag_reaches_the_divider_test():
    a = word("APPENDICES", 100, 300)
    check, _ = _run(_result(), a)
    assert _codes(check) == ["text_lost"]
    check, removed = _run(_result(appendices=[{"numbered": True, "title": "t", "text": "", "boxes": []}]), a)
    assert check.passed and removed[0]["reason"] == "label"


def test_spans_with_no_letters_or_digits_are_ignored():
    check, removed = _run(_result(), word("...", 100, 100))
    assert check.passed and removed == []


def test_unnumbered_appendix_owns_title_and_text():
    t, b = word("Appendix", 100, 100), word("words", 170, 100)
    box = [{"page": 1, "bbox": _box(t, b)}]
    result = _result(appendices=[{"numbered": False, "title": "Appendix", "text": "words", "boxes": box}])
    check, _ = _run(result, t, b)
    assert check.passed


def test_a_failing_check_reports_failed():
    check, _ = _run(_result(), word("Lost", 100, 300))
    assert check.passed is False


def test_span_inside_two_boxes_of_one_item_uses_the_tighter_one():
    inner, other = word("Inner", 100, 100), word("Heading", 100, 400)
    small, big = _box(inner), [0, 0, 500, 500]
    para = {"number": "1", "text": "Inner", "boxes": [{"page": 1, "bbox": small}, {"page": 1, "bbox": big}]}
    heading = {"page": 1, "bbox": [50, 50, 300, 450], "text": "Heading"}
    check, _ = _run(_result(paragraphs=[para], headings=[heading]), inner, other)
    assert check.passed


def test_reading_order_rows_split_where_the_vertical_centres_are_more_than_five_points_apart():
    later, earlier = word("Second", 200, 100), word("First", 100, 120)
    # the output text follows reading order (top row first), though the engine handed the lower row first
    check, _ = _run(_result(paragraphs=[_para("1", [earlier, later], "Second First")]), earlier, later)
    assert check.passed


def test_a_long_mismatch_shows_only_the_first_eight_words():
    spans = [word(f"w{i}", 100 + i * 30, 100) for i in range(12)]
    text = "x " + " ".join(f"y{i}" for i in range(11))
    check, _ = _run(_result(paragraphs=[_para("1", spans, text)]), *spans)
    shown = check.reasons[0].message.split("the page has [")[1].split("]")[0].split()
    assert shown == [f"w{i}" for i in range(8)]
