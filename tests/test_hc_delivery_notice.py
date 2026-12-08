from nzcaseparse.layout import group_lines
from nzcaseparse.metadata.hc_delivery_notice import set_delivery_notice
from nzcaseparse.metadata.model import Metadata
from tests.factories import make_doc, word

LEAD = "This judgment was delivered by me on 5 May 2020 at 3 pm pursuant to r 11.5 of the"
HIGH_RULES = "High Court Rules."
REGISTRAR = "Registrar / Deputy Registrar"
STEP = 14.0  # a line height is 13.8pt, so this leaves a 0.2pt gap


def _line(text, top, x0=100.0, page=1):
    return word(text, x0, top, width=len(text) * 6, page=page)


def _run(pages):
    """`pages` maps page number to its elements."""
    doc = make_doc(pages)
    md = Metadata()
    set_delivery_notice({n: group_lines(doc.page_elements(n)) for n in sorted(pages)}, md)
    return md


def _text(md):
    return md.fields["delivery_notice"].value if "delivery_notice" in md.fields else None


def test_a_notice_runs_from_its_lead_through_the_registrar_line():
    md = _run({1: [_line(LEAD, 400.0), _line(HIGH_RULES, 400.0 + STEP), _line(REGISTRAR, 400.0 + 2 * STEP)]})
    assert _text(md) == f"{LEAD} {HIGH_RULES} {REGISTRAR}"


def test_the_field_is_boxed_on_the_notice_lines():
    md = _run({1: [_line(LEAD, 400.0), _line(REGISTRAR, 400.0 + STEP)]})
    box = md.fields["delivery_notice"].bbox
    assert box[1] == 400.0 and box[3] == 400.0 + STEP + 12 * 1.15


def test_no_lead_line_means_no_field_and_nothing_unverified():
    md = _run({1: [_line("Some text", 400.0), _line(REGISTRAR, 400.0 + STEP)]})
    assert md.fields == {} and md.unverified == []


def test_the_lead_forms_are_taken():
    for lead in ("This judgment is delivered on 1 May 2020", "The reserved judgment was delivered by Smith J",
                 "In accordance with r 11.5 of the High Court Rules", "Pursuant to rule 11.5"):
        assert _text(_run({1: [_line(lead, 400.0)]})) == lead, lead


def test_only_the_first_notice_in_the_document_is_taken():
    md = _run({1: [_line(LEAD, 100.0)], 2: [_line("This judgment is delivered on 1 May 2020", 100.0)]})
    assert _text(md) == LEAD


def test_a_notice_stops_at_a_gap_over_sixty_points():
    lead = "This judgment was delivered by me on 5 May 2020"
    near = _run({1: [_line(lead, 400.0), _line("more", 400.0 + 13.8 + 60.0)]})
    far = _run({1: [_line(lead, 400.0), _line("more", 400.0 + 13.8 + 60.5)]})
    assert _text(near) == f"{lead} more"
    assert _text(far) == lead


def test_a_registrar_line_may_sit_up_to_120_points_below():
    near = _run({1: [_line(LEAD, 400.0), _line(REGISTRAR, 400.0 + 13.8 + 120.0)]})
    far = _run({1: [_line(LEAD, 400.0), _line(REGISTRAR, 400.0 + 13.8 + 120.5)]})
    assert _text(near) == f"{LEAD} {REGISTRAR}"
    assert _text(far) == LEAD


def test_the_registrar_match_ignores_case():
    md = _run({1: [_line("This judgment is delivered on 1 May 2020", 400.0), _line("REGISTRAR", 400.0 + STEP)]})
    assert _text(md).endswith("REGISTRAR")


def test_a_registrar_line_ends_the_notice():
    md = _run({1: [_line(LEAD, 400.0), _line(REGISTRAR, 400.0 + STEP), _line("Smith J", 400.0 + 2 * STEP)]})
    assert _text(md) == f"{LEAD} {REGISTRAR}"


def test_a_date_label_under_the_registrar_line_is_part_of_the_notice():
    md = _run({1: [_line(LEAD, 400.0), _line(REGISTRAR, 400.0 + STEP), _line("Date: 5 May 2020", 400.0 + 2 * STEP)]})
    assert _text(md).endswith("Date: 5 May 2020")


def test_a_plain_date_under_the_registrar_line_is_part_of_the_notice():
    md = _run({1: [_line(LEAD, 400.0), _line(REGISTRAR, 400.0 + STEP), _line("15 May 2020", 400.0 + 2 * STEP)]})
    assert _text(md).endswith("15 May 2020")


def test_a_date_inside_a_longer_line_is_not_taken():
    md = _run({1: [_line(LEAD, 400.0), _line(REGISTRAR, 400.0 + STEP), _line("15 May 2020 and more", 400.0 + 2 * STEP)]})
    assert _text(md) == f"{LEAD} {REGISTRAR}"


def test_a_row_of_dots_may_sit_between_the_registrar_line_and_the_date():
    md = _run({1: [_line(LEAD, 400.0), _line(REGISTRAR, 400.0 + STEP), _line("........", 400.0 + 2 * STEP),
                   _line("Date", 400.0 + 3 * STEP)]})
    assert _text(md) == f"{LEAD} {REGISTRAR} Date"


def test_a_date_far_below_the_registrar_line_is_not_taken():
    md = _run({1: [_line(LEAD, 400.0), _line(REGISTRAR, 400.0 + STEP), _line("15 May 2020", 400.0 + 2 * STEP + 61.0)]})
    assert _text(md) == f"{LEAD} {REGISTRAR}"


def test_a_row_of_dots_far_below_is_not_skipped_over():
    md = _run({1: [_line(LEAD, 400.0), _line(REGISTRAR, 400.0 + STEP), _line("........", 400.0 + 2 * STEP + 61.0),
                   _line("Date", 400.0 + 3 * STEP + 61.0)]})
    assert _text(md) == f"{LEAD} {REGISTRAR}"


def test_text_made_only_of_dots_is_left_out_of_the_value_but_not_the_box():
    md = _run({1: [_line(LEAD, 400.0), _line("........", 400.0 + STEP), _line(REGISTRAR, 400.0 + 2 * STEP)]})
    assert _text(md) == f"{LEAD} {REGISTRAR}"
    assert md.fields["delivery_notice"].bbox[3] == 400.0 + 2 * STEP + 12 * 1.15


def test_with_no_registrar_line_the_notice_ends_after_the_wrap_of_the_rule_line():
    lead = "In accordance with r 11.5 of the"
    md = _run({1: [_line(lead, 400.0), _line("High Court Rules.", 400.0 + STEP), _line("Next", 400.0 + 2 * STEP + 30.0)]})
    assert _text(md) == f"{lead} High Court Rules."


def test_after_the_rule_line_only_a_tight_wrap_continues_the_sentence():
    tight = _run({1: [_line(LEAD, 400.0), _line("Rules.", 400.0 + 13.8 + 20.0)]})
    loose = _run({1: [_line(LEAD, 400.0), _line("Rules.", 400.0 + 13.8 + 21.0)]})
    assert _text(tight) == f"{LEAD} Rules."
    assert _text(loose) == LEAD


def test_the_wrap_limit_is_one_and_a_half_line_heights_but_never_under_six_points():
    small = word("tiny", 100.0, 400.0 + 14.0, size=2.0, width=24.0)
    lead = "Pursuant to r 11.5"
    md = _run({1: [_line(lead, 400.0), small, _line("far", 400.0 + 14.0 + 2.3 + 6.5)]})
    assert _text(md) == f"{lead} tiny"


def test_before_the_rule_line_a_loose_gap_still_continues_the_notice():
    lead = "This judgment was delivered by me on 5 May 2020"
    md = _run({1: [_line(lead, 400.0), _line("pursuant to r 11.5 of the", 400.0 + 13.8 + 40.0),
                   _line("Rules.", 400.0 + 2 * 13.8 + 40.0)]})
    assert _text(md) == f"{lead} pursuant to r 11.5 of the Rules."


def test_a_notice_takes_at_most_six_lines_with_words():
    lines = [_line(f"line {i}", 400.0 + i * STEP) for i in range(1, 9)]
    md = _run({1: [_line("This judgment is delivered on 1 May", 400.0)] + lines})
    assert _text(md).count("line") == 5


def test_a_notice_cut_off_by_the_page_has_its_registrar_line_first_on_the_next_page():
    md = _run({1: [_line(LEAD, 700.0)], 2: [_line(REGISTRAR, 60.0)]})
    assert _text(md) == f"{LEAD} {REGISTRAR}"
    assert md.fields["delivery_notice"].boxes is not None or md.fields["delivery_notice"].page == 1


def test_a_registrar_line_low_on_the_next_page_is_not_joined():
    md = _run({1: [_line(LEAD, 700.0)], 2: [_line(REGISTRAR, 150.0)]})
    assert _text(md) == LEAD


def test_a_registrar_line_just_under_the_limit_on_the_next_page_is_joined():
    md = _run({1: [_line(LEAD, 700.0)], 2: [_line(REGISTRAR, 149.0)]})
    assert _text(md) == f"{LEAD} {REGISTRAR}"


def test_only_the_first_line_of_the_next_page_may_be_the_registrar_line():
    md = _run({1: [_line(LEAD, 700.0)], 2: [_line("Other", 60.0), _line(REGISTRAR, 80.0)]})
    assert _text(md) == LEAD


def test_a_notice_that_already_has_its_registrar_line_takes_nothing_from_the_next_page():
    md = _run({1: [_line(LEAD, 400.0), _line(REGISTRAR, 400.0 + STEP)], 2: [_line("Registrar again", 60.0)]})
    assert _text(md) == f"{LEAD} {REGISTRAR}"


def test_a_lead_on_a_later_page_is_found():
    md = _run({1: [_line("Nothing here", 100.0)], 2: [_line(LEAD, 100.0)]})
    assert _text(md) == LEAD


# gaps found by mutation


def test_the_registrar_match_ignores_case_even_at_a_gap_only_it_may_have():
    lead = "This judgment was delivered by me on 5 May 2020"
    md = _run({1: [_line(lead, 400.0), _line("REGISTRAR", 400.0 + 13.8 + 100.0)]})
    assert _text(md) == f"{lead} REGISTRAR"


def test_a_row_of_underscores_has_no_words_and_stays_out_of_the_value():
    md = _run({1: [_line(LEAD, 400.0), _line("________", 400.0 + STEP), _line(REGISTRAR, 400.0 + 2 * STEP)]})
    assert _text(md) == f"{LEAD} {REGISTRAR}"


def test_a_one_digit_day_is_a_date_line():
    md = _run({1: [_line(LEAD, 400.0), _line(REGISTRAR, 400.0 + STEP), _line("5 May 2020", 400.0 + 2 * STEP)]})
    assert _text(md).endswith("5 May 2020")


def test_a_blank_first_line_on_the_next_page_is_passed_over():
    md = _run({1: [_line(LEAD, 700.0)], 2: [_line(" ", 40.0), _line(REGISTRAR, 60.0)]})
    assert _text(md) == f"{LEAD} {REGISTRAR}"


def test_the_wrap_limit_is_never_under_six_points():
    lead = "Pursuant to r 11.5"
    tiny = word("tiny", 100.0, 400.0 + 14.0, size=2.0, width=24.0)
    md = _run({1: [_line(lead, 400.0), tiny, _line("far", 400.0 + 14.0 + 2.3 + 5.5)]})
    assert _text(md) == f"{lead} tiny far"


def test_a_rule_line_found_after_the_lead_makes_the_next_loose_gap_end_the_notice():
    lead = "This judgment was delivered by me on 5 May 2020"
    md = _run({1: [_line(lead, 400.0), _line("under r 11.5 of the", 400.0 + STEP),
                   _line("Rules.", 400.0 + 2 * STEP + 30.0)]})
    assert _text(md) == f"{lead} under r 11.5 of the"


def test_a_row_of_dots_after_the_rule_line_is_taken_whatever_its_gap():
    md = _run({1: [_line(LEAD, 400.0), _line("........", 400.0 + 13.8 + 30.0),
                   _line(REGISTRAR, 400.0 + 2 * 13.8 + 30.0)]})
    assert _text(md) == f"{LEAD} {REGISTRAR}"


def test_a_notice_stops_at_eighteen_lines_even_when_most_are_dots():
    dots = [_line("........", 400.0 + i * STEP) for i in range(1, 25)]
    md = _run({1: [_line(LEAD, 400.0)] + dots})
    assert md.fields["delivery_notice"].bbox[3] == 400.0 + 17 * STEP + 12 * 1.15


def test_the_six_line_limit_counts_lines_with_words_only():
    elements = [_line("This judgment is delivered on 1 May", 400.0)]
    elements += [_line("........", 400.0 + i * STEP) for i in range(1, 4)]
    elements += [_line(f"word {i}", 400.0 + (3 + i) * STEP) for i in range(1, 6)]
    assert _text(_run({1: elements})).count("word") == 5


def test_a_date_line_is_only_looked_for_under_a_registrar_line():
    lead = "Pursuant to r 11.5 of the"
    md = _run({1: [_line(lead, 400.0), _line("15 May 2020", 400.0 + 13.8 + 30.0)]})
    assert _text(md) == lead


def test_a_line_that_only_starts_with_the_word_date_is_not_a_date_line():
    md = _run({1: [_line(LEAD, 400.0), _line(REGISTRAR, 400.0 + STEP), _line("Dated at Auckland", 400.0 + 2 * STEP)]})
    assert _text(md) == f"{LEAD} {REGISTRAR}"
