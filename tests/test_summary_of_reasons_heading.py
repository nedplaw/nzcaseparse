from nzcaseparse.metadata.model import Metadata
from nzcaseparse.metadata.summary_of_reasons_heading import set_summary_of_reasons_heading
from tests.factories import make_doc, word


def _line(text, top, x0=113.0):
    return word(text, x0, top, width=len(text) * 6)


def _run(pages):
    md = Metadata()
    set_summary_of_reasons_heading(make_doc(pages), md)
    return md


def _field(md):
    return md.fields.get("summary_of_reasons_heading")


def test_the_heading_is_recorded_with_no_attribution_when_none_follows():
    md = _run({1: [_line("SUMMARY OF REASONS", 100.0), _line("[1] Body text.", 130.0)]})
    assert _field(md).value == {"heading": "SUMMARY OF REASONS", "given_by": None}


def test_a_given_by_line_under_the_heading_is_the_attribution():
    md = _run({1: [_line("SUMMARY OF REASONS", 100.0), _line("(Given by the Court)", 120.0)]})
    assert _field(md).value == {"heading": "SUMMARY OF REASONS", "given_by": "the Court"}


def test_a_delivered_by_line_is_an_attribution_too():
    md = _run({1: [_line("SUMMARY OF REASONS", 100.0), _line("(Delivered by Glazebrook J)", 120.0)]})
    assert _field(md).value["given_by"] == "Glazebrook J"


def test_the_field_is_boxed_on_the_heading_and_the_attribution():
    md = _run({1: [_line("SUMMARY OF REASONS", 100.0), _line("(Given by the Court)", 120.0)]})
    assert _field(md).bbox == (113.0, 100.0, 113.0 + 20 * 6, 120.0 + 12 * 1.15)


def test_the_field_is_boxed_on_the_heading_alone_with_no_attribution():
    md = _run({1: [_line("SUMMARY OF REASONS", 100.0), _line("[1] Body text.", 130.0)]})
    assert _field(md).bbox == (113.0, 100.0, 113.0 + 18 * 6, 100.0 + 12 * 1.15)


def test_an_attribution_that_is_not_the_next_line_is_not_taken():
    md = _run({1: [_line("SUMMARY OF REASONS", 100.0), _line("Background", 120.0),
                   _line("(Given by the Court)", 140.0)]})
    assert _field(md).value["given_by"] is None


def test_summary_of_result_is_a_heading():
    md = _run({1: [_line("SUMMARY OF RESULT", 100.0)]})
    assert _field(md).value["heading"] == "SUMMARY OF RESULT"


def test_extra_spaces_inside_the_heading_are_allowed_and_kept_as_printed():
    md = _run({1: [_line("SUMMARY  OF  REASONS", 100.0)]})
    assert _field(md).value["heading"] == "SUMMARY  OF  REASONS"


def test_the_heading_may_carry_text_after_it():
    md = _run({1: [_line("SUMMARY OF REASONS (Given by the Court)", 100.0)]})
    assert _field(md).value["heading"] == "SUMMARY OF REASONS (Given by the Court)"


def test_a_title_case_index_row_is_not_the_heading():
    md = _run({1: [_line("Summary of Reasons [1]", 100.0)]})
    assert _field(md) is None


def test_a_word_that_only_starts_with_reasons_is_not_the_heading():
    md = _run({1: [_line("SUMMARY OF REASONSING", 100.0)]})
    assert _field(md) is None


def test_the_heading_must_start_the_line():
    md = _run({1: [_line("THE SUMMARY OF REASONS", 100.0)]})
    assert _field(md) is None


def test_no_heading_sets_nothing_and_is_not_unverified():
    md = _run({1: [_line("REASONS", 100.0)]})
    assert _field(md) is None
    assert "summary_of_reasons_heading" not in md.unverified


def test_the_first_heading_wins_across_pages():
    md = _run({1: [_line("SUMMARY OF REASONS", 100.0)], 2: [_line("SUMMARY OF RESULT", 100.0)]})
    assert _field(md).value["heading"] == "SUMMARY OF REASONS"


def test_the_heading_is_found_on_the_fifth_page_but_not_the_sixth():
    filler = {n: [_line("[1] text", 100.0)] for n in range(1, 7)}
    on_fifth = {**filler, 5: [_line("SUMMARY OF REASONS", 100.0)]}
    on_sixth = {**filler, 6: [_line("SUMMARY OF REASONS", 100.0)]}
    assert _field(_run(on_fifth)) is not None
    assert _field(_run(on_sixth)) is None


def test_the_attribution_on_the_next_page_is_not_joined():
    md = _run({1: [_line("SUMMARY OF REASONS", 700.0)], 2: [_line("(Given by the Court)", 60.0)]})
    assert _field(md).value["given_by"] is None


def test_a_blank_attribution_is_stripped():
    md = _run({1: [_line("SUMMARY OF REASONS", 100.0), _line("(Given by  Glazebrook J )", 120.0)]})
    assert _field(md).value["given_by"] == "Glazebrook J"


def test_padding_round_the_printed_text_is_ignored():
    md = _run({1: [_line("  SUMMARY OF REASONS  ", 100.0), _line("  (Given by the Court)  ", 120.0)]})
    assert _field(md).value == {"heading": "SUMMARY OF REASONS", "given_by": "the Court"}


def test_a_blank_line_between_the_heading_and_the_attribution_is_passed_over():
    md = _run({1: [_line("SUMMARY OF REASONS", 100.0), _line("   ", 110.0), _line("(Given by the Court)", 120.0)]})
    assert _field(md).value["given_by"] == "the Court"
