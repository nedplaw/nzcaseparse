from __future__ import annotations

from nzcaseparse.verify.structure import check_footnote_pairing, check_paragraph_sequence


def _paras(*numbers, synthetic=()):
    return {"paragraphs": [{"number": n, "pages": [1], **({"synthetic": True} if n in synthetic else {})}
                           for n in numbers]}


def _codes(check):
    return [r.code for r in check.reasons]


def test_consecutive_paragraphs_pass():
    c = check_paragraph_sequence(_paras("1", "2", "3"))
    assert c.name == "paragraph_sequence" and c.passed


def test_gap_fails_and_names_the_missing_number():
    c = check_paragraph_sequence(_paras("1", "3"))
    assert not c.passed and _codes(c) == ["paragraph_out_of_sequence"]
    assert c.reasons[0].message == "expected [2], found [3]"


def test_repeat_fails():
    assert _codes(check_paragraph_sequence(_paras("1", "2", "2"))) == ["paragraph_out_of_sequence"]


def test_sequence_must_start_at_one():
    c = check_paragraph_sequence(_paras("11", "12"))
    assert c.reasons[0].message == "expected [1], found [11]"
    assert len(c.reasons) == 1  # the rest follow on from the first number found


def test_lettered_paragraph_follows_its_base():
    assert check_paragraph_sequence(_paras("1", "2", "2A", "3")).passed
    assert check_paragraph_sequence(_paras("1", "2", "2A", "2B", "3")).passed


def test_lettered_paragraph_without_its_base_fails():
    c = check_paragraph_sequence(_paras("1", "2A"))
    assert c.reasons[0].message == "[2A] does not follow [2]"


def test_lettered_paragraph_after_another_base_fails():
    c = check_paragraph_sequence(_paras("1", "2", "3", "2A"))
    assert _codes(c) == ["paragraph_out_of_sequence"]


def test_lettered_paragraph_does_not_move_the_expected_number():
    # 2A is skipped over; the next plain number must still be 3, not 4.
    assert check_paragraph_sequence(_paras("1", "2", "2A", "4")).reasons[0].message == "expected [3], found [4]"


def test_lower_case_letter_counts():
    assert check_paragraph_sequence(_paras("1", "1a", "2")).passed


def test_non_numeric_number_is_a_reason_and_does_not_move_the_count():
    c = check_paragraph_sequence(_paras("1", "x", "2"))
    assert len(c.reasons) == 1
    assert c.reasons[0].message == "paragraph number [x] is not a number"


def test_two_letters_is_not_a_number():
    c = check_paragraph_sequence(_paras("1", "2", "2AB"))
    assert c.reasons[0].message == "paragraph number [2AB] is not a number"


def test_trailing_text_is_not_a_number():
    c = check_paragraph_sequence(_paras("1", "2."))
    assert c.reasons[0].message == "paragraph number [2.] is not a number"


def test_leading_text_is_not_a_number():
    c = check_paragraph_sequence(_paras("1", "x2"))
    assert c.reasons[0].message == "paragraph number [x2] is not a number"


def test_reason_carries_the_first_page_of_the_paragraph():
    result = {"paragraphs": [{"number": "1", "pages": [4, 5]}, {"number": "3", "pages": [6, 7]}]}
    assert check_paragraph_sequence(result).reasons[0].page == 6


def test_paragraph_with_no_pages_gives_no_page():
    result = {"paragraphs": [{"number": "2", "pages": []}]}
    assert check_paragraph_sequence(result).reasons[0].page is None
    assert check_paragraph_sequence({"paragraphs": [{"number": "2"}]}).reasons[0].page is None


def test_no_paragraphs_fails():
    assert _codes(check_paragraph_sequence(_paras())) == ["no_paragraphs"]


def test_synthetic_paragraphs_are_not_sequence_errors():
    assert check_paragraph_sequence(_paras("0", synthetic=("0",))).passed


def test_synthetic_paragraph_does_not_move_the_count():
    assert check_paragraph_sequence(_paras("1", "9", "2", synthetic=("9",))).passed


def test_orders_only_judgment_passes_with_a_note():
    c = check_paragraph_sequence({"paragraphs": [], "metadata": {"order_banner": "A. Leave to appeal is granted."}})
    assert c.passed and c.reasons == []
    assert [n.code for n in c.notes] == ["orders_only"]


def test_no_paragraphs_and_no_orders_still_fails():
    c = check_paragraph_sequence({"paragraphs": [], "metadata": {"order_banner": None}})
    assert _codes(c) == ["no_paragraphs"]


def test_no_paragraphs_and_no_metadata_fails():
    assert _codes(check_paragraph_sequence({"paragraphs": []})) == ["no_paragraphs"]
    assert _codes(check_paragraph_sequence({"paragraphs": [], "metadata": None})) == ["no_paragraphs"]


def _fn(markers, footnotes):
    return {"footnote_markers": [{"id": f"m{n}", "number": n, "page": 1, "marker_bbox": [0, 0, 1, 1]} for n in markers],
            "footnotes": [{"number": n, "page": 1, "bbox": [0, 0, 1, 1], "referenced_by": refs} for n, refs in footnotes]}


def test_paired_footnotes_pass():
    c = check_footnote_pairing(_fn([1, 2], [(1, ["m1"]), (2, ["m2"])]))
    assert c.name == "footnote_pairing" and c.passed


def test_no_footnotes_passes():
    assert check_footnote_pairing(_fn([], [])).passed


def test_footnote_without_marker_fails_and_is_located():
    c = check_footnote_pairing(_fn([1], [(1, ["m1"]), (2, [])]))
    assert _codes(c) == ["footnote_without_marker"]
    assert c.reasons[0].message == "footnote 2 has no marker in the text"
    assert (c.reasons[0].page, c.reasons[0].bbox) == (1, [0, 0, 1, 1])


def test_footnote_with_no_referenced_by_key_is_unreferenced():
    result = {"footnote_markers": [], "footnotes": [{"number": 1}]}
    assert _codes(check_footnote_pairing(result)) == ["footnote_without_marker"]


def test_marker_without_footnote_fails_and_is_located():
    c = check_footnote_pairing(_fn([1, 2], [(1, ["m1"])]))
    assert _codes(c) == ["marker_without_footnote"]
    assert c.reasons[0].message == "marker 2 has no footnote"
    assert (c.reasons[0].page, c.reasons[0].bbox) == (1, [0, 0, 1, 1])


def test_footnote_numbering_gap_fails_and_names_the_missing_numbers():
    c = check_footnote_pairing(_fn([1, 3], [(1, ["m1"]), (3, ["m3"])]))
    assert _codes(c) == ["footnote_out_of_sequence"]
    assert c.reasons[0].message == "footnote numbers missing: [2]"


def test_missing_numbers_listing_stops_at_ten():
    footnotes = [(15, ["m15"])]
    c = check_footnote_pairing(_fn([15], footnotes))
    assert c.reasons[0].message == f"footnote numbers missing: {list(range(1, 11))}"


def test_footnotes_not_starting_at_one_fail():
    c = check_footnote_pairing(_fn([2], [(2, ["m2"])]))
    assert c.reasons[0].message == "footnote numbers missing: [1]"


def test_footnote_numbers_in_any_order_pass_when_complete():
    assert check_footnote_pairing(_fn([2, 1], [(2, ["m2"]), (1, ["m1"])])).passed


def test_missing_numbers_are_listed_in_order():
    numbers = [1, 3, 4, 5, 6, 7, 8, 10]
    c = check_footnote_pairing(_fn(numbers, [(n, [f"m{n}"]) for n in numbers]))
    assert c.reasons[0].message == "footnote numbers missing: [2, 9]"
