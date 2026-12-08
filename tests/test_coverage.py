from nzcaseparse.verify.coverage import missing_from_markdown
from nzcaseparse.verify.ledger_items import Item

from .factories import make_doc, word


def _missing(spans, markdown, removed=()):
    doc = make_doc({1: spans})
    return [e.text for e, _ in missing_from_markdown(doc, markdown, list(removed))]


def test_a_span_whose_words_are_not_in_the_markdown_is_missing():
    spans = [word("Alpha applies", 100, 100), word("Carrington Rest Home", 100, 120)]
    assert _missing(spans, "Alpha applies\n") == ["Carrington Rest Home"]


def test_each_printed_occurrence_needs_its_own_in_the_markdown():
    spans = [word("THE QUEEN", 100, 100), word("THE QUEEN", 100, 200)]
    assert _missing(spans, "| THE QUEEN |\n") == ["THE QUEEN"]
    assert _missing(spans, "| THE QUEEN |\n| THE QUEEN |\n") == []


def test_markup_and_punctuation_do_not_count():
    spans = [word("See Smith v Jones", 100, 100)]
    assert _missing(spans, "> See *Smith* v **Jones**.\n") == []


def test_text_removed_on_purpose_is_not_missing():
    span = word("Solicitors:", 100, 100)
    removed = [{"page": 1, "bbox": [round(v, 2) for v in span.bbox], "text": "Solicitors:", "reason": "label"}]
    assert _missing([span], "nothing\n", removed) == []


def test_a_word_hyphenated_over_a_line_end_is_found_joined():
    spans = [word("the air-", 100, 100), word("conditioning unit", 100, 120)]
    assert _missing(spans, "the airconditioning unit\n") == []


def test_a_word_split_into_spans_with_no_space_is_found_whole():
    spans = [word("S", 100, 100, width=6), word("UMMARY", 106, 100)]
    assert _missing(spans, "SUMMARY\n") == []


def test_a_span_already_listed_as_lost_claims_its_own_copy_first():
    first, second = word("KAY BERNARDO", 100, 100), word("KAY BERNARDO", 100, 200)
    listed = {(1, tuple(round(v, 2) for v in second.bbox))}
    found = missing_from_markdown(make_doc({1: [first, second]}), "- Page 1: KAY BERNARDO", [], listed=listed)
    assert [e.top for e, _ in found] == [100]


def test_words_the_renderer_adds_itself_do_not_cover_page_text():
    markdown = ("**SUPPRESSION ORDER:** x\n\n# Jordan Thacker\n\n| | Party | Role |\n\n"
                "## Notes\n\n*Warning: Applicant not found*\n")
    spans = [word("x", 100, 90), word("Jordan Thacker", 100, 100), word("Party Role", 100, 120),
             word("Applicant", 100, 140)]
    assert _missing(spans, markdown) == ["Jordan Thacker", "Party Role", "Applicant"]


def test_page_numbers_in_the_unplaced_section_do_not_cover_page_text():
    markdown = "## Text the parser did not place\n\n- Page 7: Alpha\n- Page 9, field `matter`: Beta\n"
    spans = [word("Alpha", 100, 100), word("Beta", 100, 120), word("7", 100, 140), word("matter", 100, 160)]
    assert _missing(spans, markdown) == ["7", "matter"]


def _body_item(key, span, text):
    return Item(key, "body", [(1, list(span.bbox))], text)


def test_a_body_item_found_whole_covers_its_own_spans_and_nothing_elses():
    role, line = word("Applicant", 100, 100), word("the Applicant seeks costs", 100, 200)
    items = [_body_item("paragraph [1]", line, "the Applicant seeks costs")]
    found = missing_from_markdown(make_doc({1: [role, line]}), "[1] the *Applicant* seeks[^3] costs", [], items)
    assert [(e.text, words) for e, words in found] == [("Applicant", ["applicant"])]


def test_a_body_item_the_markdown_does_not_hold_is_missing():
    line = word("Costs are reserved", 100, 200)
    items = [_body_item("paragraph [1]", line, "Costs are reserved")]
    assert [e.text for e, _ in missing_from_markdown(make_doc({1: [line]}), "nothing here", [], items)] == [line.text]


def test_a_body_item_whose_words_differ_from_the_page_is_checked_span_by_span():
    line = word("Costs are reserved", 100, 200)
    items = [_body_item("paragraph [1]", line, "Costs are")]
    found = missing_from_markdown(make_doc({1: [line]}), "[1] Costs are", [], items, differing={"paragraph [1]"})
    assert [words for _, words in found] == [["reserved"]]
