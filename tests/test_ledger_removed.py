from __future__ import annotations

import pytest

from nzcaseparse.verify.ledger_removed import (
    band_of, classify, column_header_span_ids, footer_citation_lines, lone_page_number_ids, running_key,
    small_caps_row_labels)

from .factories import PAGE_H, PAGE_W, make_doc, word

TOP = 300
FOOT = PAGE_H - 40  # inside the bottom band (12% of 792 is 95pt)


def _doc(*elements, page=1):
    return make_doc({page: list(elements)})


def _why(text, metadata=None, running=(), has_appendices=False, top=TOP):
    e = word(text, 100, top)
    return classify(_doc(e), e, set(running), metadata or {}, has_appendices)


def test_band_of_header_footer_and_body():
    head, foot, body = word("a", 100, 10), word("b", 100, FOOT), word("c", 100, TOP)
    doc = _doc(head, foot, body)
    assert [band_of(doc, e) for e in (head, foot, body)] == ["header", "footer", None]


def test_running_key_masks_digits_and_case():
    assert running_key("Page  12  OF 30") == "page # of #"


def test_page_number_only_in_a_band():
    assert _why("Page 3", top=FOOT) == "page_number"
    assert _why("12", top=10) == "page_number"
    assert _why("12", top=TOP) is None


def test_running_head_and_foot_name_their_band():
    assert _why("Smith v Jones 4", running={("footer", "smith v jones #")}, top=FOOT) == "running_footer"
    assert _why("Smith v Jones 4", running={("header", "smith v jones #")}, top=10) == "running_header"
    assert _why("Smith v Jones 4", running={("footer", "smith v jones #")}, top=TOP) is None


def test_closed_label_list_with_stray_mark_and_slash_spacing():
    assert _why("Solicitors:") == "label"
    assert _why("Solicitors: `") == "label"
    assert _why("Counsel / Solicitors:") == "label"
    assert _why("In the case of Kasey:") is None
    assert _why("Dear Bob:") is None


def test_notes():
    assert _why("[Reasons to follow]") == "note"
    assert _why("[substitute]") == "note"


def test_appendices_divider_needs_appendices():
    assert _why("APPENDICES", has_appendices=True) == "label"
    assert _why("APPENDICES") is None
    assert _why("Appendices of tests", has_appendices=True) is None


def test_reasons_subtitle_needs_a_reasons_block_with_judges_or_toc():
    sub = "(for refusing leave)"
    assert _why(sub) is None
    assert _why(sub, {"reasons": [{"judges": ["X J"]}]}) == "note"
    assert _why(sub, {"reasons": [{"table_of_contents": []}]}) == "note"
    assert _why(sub, {"reasons": [{"judges": []}]}) is None
    assert _why(sub, {"reasons": ["not a dict"]}) is None
    assert _why("(for a very long reason indeed, with (nesting))", {"reasons": [{"judges": ["X"]}]}) is None


def test_hearing_label_tail_needs_a_hearing_date():
    assert _why("application:") is None
    assert _why("application:", {"hearing_date": "1 May 2020"}) == "label"
    assert _why("conference):", {"hearing_date": "1 May 2020"}) == "label"


def test_continuation_marker_needs_parties():
    assert _why("Cont Over") is None
    assert _why("Cont Over", {"parties": [{"name": "A"}]}) == "continuation_marker"


def test_structural_headings_only_when_captured():
    assert _why("REASONS") is None
    assert _why("REASONS", {"reasons": [{"judges": ["X"]}]}) == "label"
    assert _why("Table of Contents") is None
    assert _why("Table of Contents", {"table_of_contents": [{"heading": "h"}]}) == "label"
    assert _why("Para No", {"reasons_index": [{"judges": ["X"]}]}) == "label"
    assert _why("Para No", {"reasons": [{"reasons_index": ["x"]}]}) == "label"
    assert _why("Judgments", {"table_of_contents": [1]}) is None  # "judgments" needs reasons, not a ToC
    assert _why("Judgments", {"reasons": [{"judges": ["X"]}]}) == "label"
    assert _why("Paragraph Number:", {"table_of_contents": [1]}) == "label"  # punctuation ignored


def test_unexplained_span_is_none():
    assert _why("Some words") is None


def _ids(doc):
    """The ids of the document's own spans (make_doc copies each one), in the order they were given."""
    return [id(e) for e in doc.elements]


def test_column_header_reading_para_nos_is_found():
    doc = _doc(word("Para Nos", 500, 100))
    assert column_header_span_ids(doc, {"table_of_contents": [1]}) == set(_ids(doc))


def test_column_header_needs_captured_structure():
    doc = _doc(word("Para", 500, 100))
    ids = set(_ids(doc))
    assert column_header_span_ids(doc, {}) == set()
    assert column_header_span_ids(doc, {"table_of_contents": [1]}) == ids
    assert column_header_span_ids(doc, {"reasons_index": [1]}) == ids
    assert column_header_span_ids(doc, {"reasons": [{"table_of_contents": [1]}]}) == ids


def test_para_no_and_wrapped_no_under_para():
    doc = make_doc({1: [word("Para", 500, 100), word("No", 500, 100 + 13.8), word("No", 500, 200),
                        word("No", 400, 113)], 2: [word("No", 500, 113)]})
    para, no, *_ = _ids(doc)
    assert column_header_span_ids(doc, {"table_of_contents": [1]}) == {para, no}
    both = _doc(word("Para No", 500, 100))
    assert column_header_span_ids(both, {"table_of_contents": [1]}) == set(_ids(both))


def test_lone_page_number_must_match_page_sit_alone_and_be_placed():
    def found(*elements):
        doc = _doc(*elements)
        return lone_page_number_ids(doc) == set(_ids(doc)) and bool(doc.elements)
    assert found(word("1", PAGE_W * 0.9, FOOT))
    assert found(word("1", PAGE_W / 2 - 3, FOOT))
    assert not found(word("1", 50, FOOT))
    assert not found(word("2", PAGE_W * 0.9, FOOT))
    assert not found(word("1", PAGE_W * 0.9, TOP))


def test_lone_page_number_shares_no_row_and_rejects_superscript_digits():
    both = _doc(word("1", PAGE_W * 0.9, FOOT), word("m", 100, FOOT))
    assert lone_page_number_ids(both) == set()
    assert lone_page_number_ids(_doc(word("\u00b2", PAGE_W * 0.9, FOOT))) == set()  # must not raise


def test_footer_citation_line_and_its_wrapped_line_above():
    last = word("Case [2020] NZSC 5 [3 June 2020]", 100, FOOT)
    above = word("Smith v Jones", 100, FOOT - 11.5 - 3)  # foot of this line is 3pt above the next top
    stray = word("Other", 300, FOOT - 11.5 - 3)
    high = word("[2020] NZSC 5 [3 June 2020]", 100, TOP)
    doc = _doc(last, above, stray, high)
    assert footer_citation_lines([last, above, stray, high], doc) == {id(last): "running_footer",
                                                                        id(above): "running_footer"}


def test_footer_citation_without_citation_number_and_not_a_midline_date():
    plain = word("A v B [3 June 2020]", 100, FOOT)
    mid = word("A v B [3 June 2020] more", 100, FOOT - 100)
    assert footer_citation_lines([plain, mid], _doc(plain, mid)) == {id(plain): "running_footer"}


def test_small_caps_row_joins_spans_left_to_right():
    a, b = word("T", 100, TOP), word("ABLE OF CONTENTS", 108, TOP)
    md = {"table_of_contents": [1]}
    assert small_caps_row_labels([b, a], md) == {id(a): "label", id(b): "label"}
    assert small_caps_row_labels([b, a], {}) == {}
    assert small_caps_row_labels([a], md) == {}  # a single span is classified on its own
    lone = word("TABLE OF CONTENTS", 100, TOP + 40)
    assert small_caps_row_labels([lone, a], md) == {}


def test_band_boundaries_use_the_foot_of_a_header_and_the_top_of_a_footer():
    # 12% of 792 is 95.04: a header's foot must be inside it, a footer's top must be below 696.96.
    straddles_top, in_header = word("a", 100, 90), word("b", 100, 80)
    straddles_bottom, in_footer = word("c", 100, 690), word("d", 100, 700)
    doc = _doc(straddles_top, in_header, straddles_bottom, in_footer)
    assert [band_of(doc, e) for e in doc.elements] == [None, "header", None, "footer"]


def test_page_number_not_found_on_a_row_of_its_own_when_spans_share_the_printed_row():
    # feet 1pt apart round to one row; a bucket of 1pt would split them
    both = _doc(word("1", PAGE_W * 0.9, 750), word("m", 100, 751))
    assert lone_page_number_ids(both) == set()
    # same foot, different sizes: the tops differ, the row is the same
    sized = _doc(word("1", PAGE_W * 0.9, 750), word("m", 100, 755.8, size=8))
    assert lone_page_number_ids(sized) == set()


@pytest.mark.parametrize("x, expected", [(200, False), (100, False), (346 - 3, True), (PAGE_W * 0.9, True)])
def test_page_number_position_thresholds(x, expected):
    doc = _doc(word("1", x, FOOT))
    assert (lone_page_number_ids(doc) == set(_ids(doc))) is expected


def test_page_number_position_is_the_centre_of_the_span_not_its_left_edge():
    doc = _doc(word("1", 390, FOOT, width=100))  # centre 440 is right of 0.7 of the width; the left edge is not
    assert lone_page_number_ids(doc) == set(_ids(doc))


def test_page_number_on_another_page_does_not_share_its_row():
    doc = make_doc({1: [word("1", PAGE_W * 0.9, FOOT)], 2: [word("m", 100, FOOT)]})
    assert lone_page_number_ids(doc) == {id(doc.elements[0])}


def test_a_blank_span_does_not_share_the_page_numbers_row():
    doc = _doc(word("1", PAGE_W * 0.9, FOOT), word("  ", 100, FOOT))
    assert lone_page_number_ids(doc) == {id(doc.elements[0])}


def test_footer_citation_wrap_gap_and_floor():
    last = word("Case [3 June 2020]", 100, 660)
    wrapped = word("Smith", 100, 660 - 13.8 - 5)  # 5pt above: inside the 6pt gap, left edges equal
    too_far = word("Jones", 100, 660 - 13.8 - 10)
    below = word("Below", 100, 700)  # sits under the citation line: a negative gap is not a wrapped line above
    above_floor = word("Higher", 100, 660 - 13.8 - 5 - 40)
    spans = [last, wrapped, too_far, below, above_floor]
    doc = _doc(*spans)
    assert footer_citation_lines(spans, doc) == {id(last): "running_footer", id(wrapped): "running_footer"}


def test_footer_citation_floor_is_four_fifths_of_the_page():
    inside = word("A v B [3 June 2020]", 100, 650)  # floor is 633.6
    outside = word("A v B [3 June 2020]", 100, 620)
    doc = _doc(inside, outside)
    assert footer_citation_lines([inside, outside], doc) == {id(inside): "running_footer"}
    wrapped_above_floor = word("x", 100, 640 - 13.8 - 2)  # tight enough to wrap, but above the floor
    doc = _doc(word("A v B [3 June 2020]", 100, 640), wrapped_above_floor)
    assert footer_citation_lines(list(doc.elements), doc) == {id(doc.elements[0]): "running_footer"}


def test_footer_wrap_on_another_page_is_not_taken():
    last, elsewhere = word("A v B [3 June 2020]", 100, 650), word("Smith", 100, 650 - 13.8 - 2)
    doc = make_doc({1: [last], 2: [elsewhere]})
    assert footer_citation_lines(list(doc.elements), doc) == {id(doc.elements[0]): "running_footer"}


@pytest.mark.parametrize("label", sorted(["between", "and", "solicitors:", "solicitor:", "solicitors", "counsel:",
                                           "solicitors/counsel:", "counsel/solicitors:", "solicitors/party:",
                                           "copy to:", "copy to counsel:", "copy for:", "copy:", "judgment:",
                                           "hearing:", "court:", "date:", "cited as:", "on the papers:",
                                           "sentencing:"]))
def test_every_label_in_the_closed_list(label):
    assert _why(label.upper()) == "label"


def test_label_with_doubled_spaces_is_still_a_label():
    assert _why("Copy  to:") == "label"
    assert _why("Copy to  counsel:") == "label"


@pytest.mark.parametrize("word_", ["APPENDICES", "Appendices", "SCHEDULES", "Schedules", "ANNEXURES", "Annexures"])
def test_every_appendices_divider(word_):
    assert _why(word_, has_appendices=True) == "label"


def test_reasons_subtitle_is_at_most_eighty_characters_inside_the_brackets():
    md = {"reasons": [{"judges": ["X J"]}]}
    assert _why("(for " + "a" * 80 + ")", md) == "note"
    assert _why("(for " + "a" * 81 + ")", md) is None
    assert _why("(for ab)", md) is None


@pytest.mark.parametrize("heading, field", [("Para", "table_of_contents"), ("Paragraph", "table_of_contents"),
                                            ("Number", "table_of_contents"), ("Contents", "table_of_contents"),
                                            ("Paragraph Number", "table_of_contents"),
                                            ("Reasons", "reasons"), ("Judgments", "reasons"),
                                            ("Para No", "table_of_contents")])
def test_each_structural_heading_needs_its_own_field(heading, field):
    assert _why(heading, {field: [{"judges": ["X"]}] if field == "reasons" else [1]}) == "label"
    wrong = {"reasons": [{"judges": ["X"]}]} if field != "reasons" else {"table_of_contents": [1]}
    assert _why(heading, wrong) is None


def test_a_non_dict_reasons_entry_is_ignored_not_an_error():
    assert _why("Table of Contents", {"reasons": ["not a dict"]}) is None
    assert column_header_span_ids(_doc(word("Para", 500, 100)), {"reasons": ["x"]}) == set()


def test_para_no_header_does_not_collect_a_no_beneath_it():
    doc = _doc(word("Para No", 500, 100, width=12), word("No", 500, 113.8, width=12))
    header, _ = _ids(doc)
    assert column_header_span_ids(doc, {"table_of_contents": [1]}) == {header}


@pytest.mark.parametrize("gap, taken", [(-5, True), (-7, False), (7, True), (9, False)])
def test_wrapped_no_must_sit_just_under_para(gap, taken):
    doc = _doc(word("Para", 500, 100), word("No", 500, 100 + 13.8 + gap))
    para, no = _ids(doc)
    found = column_header_span_ids(doc, {"table_of_contents": [1]})
    assert (no in found) is taken and para in found


def test_para_no_with_a_full_stop_and_a_wrapped_no_with_one():
    doc = _doc(word("Para No.", 500, 100), word("Para", 500, 200), word("No.", 500, 213.8))
    assert column_header_span_ids(doc, {"table_of_contents": [1]}) == set(_ids(doc))


def test_a_raised_ordinal_suffix_is_removed_on_purpose():
    assert _why("th") == "ordinal_suffix"
    assert _why("then") is None


def test_the_registrar_and_case_officer_labels_are_labels():
    for text in ("Registrar/Deputy Registrar", "Case Officer:", "Distribution:", "Solicitors/Counsel"):
        assert _why(text) == "label"


MAORI_COURT_WORDS = ("Under", "IN THE MATTER OF", "Hearing", "Appearances", "Judgment date", "Me", "Whakataunga:")


@pytest.mark.parametrize("court", ["In the Māori Land Court of New Zealand", "In the Māori Appellate Court of New Zealand"])
@pytest.mark.parametrize("text", MAORI_COURT_WORDS)
def test_maori_court_front_page_words_are_labels_in_a_maori_court(court, text):
    assert _why(text, {"court": court}) == "label"


@pytest.mark.parametrize("metadata", [{"court": "IN THE HIGH COURT OF NEW ZEALAND"}, {"court": None}, {}])
@pytest.mark.parametrize("text", MAORI_COURT_WORDS)
def test_maori_court_front_page_words_are_not_labels_elsewhere(metadata, text):
    assert _why(text, metadata) is None
