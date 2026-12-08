import pytest

from nzcaseparse.layout import group_lines
from nzcaseparse.metadata.model import Metadata
from nzcaseparse.metadata.order_banner import (
    DELIVERY_NOTICE, SOLICITOR_LABEL, set_order_banner)
from tests.factories import make_doc, word

HEADING = "JUDGMENT OF THE COURT"
RULE = "_" * 40
FOOTER = "Smith v R [2020] NZSC 18 [3 March 2020]"
STEP = 30.0  # a blank line between printed lines, so the heading's own wrap test never joins the order to it


def _page(*texts, start=100.0, bold=False, x0=113.0):
    """One line per text, STEP apart, from `start`. Returns the elements."""
    return [word(text, x0, start + i * STEP, bold=bold, width=len(text) * 6) for i, text in enumerate(texts)]


def _md(court="IN THE SUPREME COURT OF NEW ZEALAND"):
    md = Metadata()
    if court:
        md.set("court", court)
    return md


def _run(pages, court="IN THE SUPREME COURT OF NEW ZEALAND", md=None):
    doc = make_doc(pages)
    md = md or _md(court)
    set_order_banner(doc, md)
    return md


def _value(md, name="order_banner"):
    field = md.fields.get(name)
    return field.value if field else None


# the order runs from the heading to the rule


def test_the_order_is_the_text_between_the_heading_and_the_rule():
    md = _run({1: _page(HEADING, "The appeal is dismissed.", RULE, "REASONS", "[1] Text.")})
    assert _value(md) == "The appeal is dismissed."


def test_the_heading_is_set_on_its_own_field_and_not_in_the_banner():
    md = _run({1: _page(HEADING, "The appeal is dismissed.", RULE)})
    assert _value(md, "disposition_heading") == HEADING


def test_lines_of_the_order_are_joined_with_single_spaces():
    md = _run({1: _page(HEADING, "A The appeal is", "dismissed.", "B Costs of $2,500.", RULE)})
    assert _value(md) == "A The appeal is dismissed. B Costs of $2,500."


def test_the_banner_is_boxed_on_its_lines():
    md = _run({1: _page(HEADING, "One.", "Two.", RULE)})
    box = md.fields["order_banner"].boxes[0]
    assert box["page"] == 1 and box["bbox"][1] == pytest.approx(130.0)


def test_no_heading_leaves_the_banner_and_the_heading_unverified():
    md = _run({1: _page("Some text.", "More text.")})
    assert "order_banner" in md.unverified and "disposition_heading" in md.unverified


def test_a_heading_with_no_order_leaves_the_banner_unverified_and_sets_the_heading():
    md = _run({1: _page(HEADING, RULE, "REASONS")})
    assert "order_banner" in md.unverified and _value(md, "disposition_heading") == HEADING


def test_text_above_the_heading_is_not_order_text():
    md = _run({1: _page("Above.", HEADING, "The order.", RULE)})
    assert _value(md) == "The order."


# the order carries on over a page break


def test_the_order_carries_on_to_the_next_page():
    md = _run({1: _page(HEADING, "A First order.") + [], 2: _page("B Second order.", RULE, "REASONS")})
    assert _value(md) == "A First order. B Second order."
    assert [box["page"] for box in md.fields["order_banner"].boxes] == [1, 2]


def test_a_page_after_the_fifth_is_not_read():
    pages = {n: _page("Filler.") for n in range(1, 7)}
    pages[1] = _page(HEADING, "A First order.")
    pages[6] = _page("B Sixth page order.", RULE)
    assert _value(_run(pages)) == "A First order. Filler. Filler. Filler. Filler."


# a separator under the heading opens the order


def test_a_rule_directly_under_the_heading_is_skipped_and_the_next_rule_ends_the_order():
    md = _run({1: _page(HEADING, RULE, "A The order.", RULE, "REASONS")})
    assert _value(md) == "A The order."


# lines that are skipped


def test_the_running_footer_at_the_foot_of_a_page_is_skipped_and_the_order_goes_on():
    md = _run({1: _page(HEADING, "A First.") + _page(FOOTER, start=760.0), 2: _page("B Second.", RULE)})
    assert _value(md) == "A First. B Second."
    assert md.fields["order_banner"].boxes[0]["bbox"][3] < 200


def test_a_stray_reasons_line_above_lettered_orders_is_skipped():
    md = _run({1: _page(HEADING, "REASONS", "A The order.", "B Costs.", RULE)})
    assert _value(md) == "A The order. B Costs."


def test_a_reasons_line_not_above_a_lettered_order_ends_the_order():
    md = _run({1: _page(HEADING, "REASONS", "The order.")})
    assert "order_banner" in md.unverified


def test_a_reasons_line_with_nothing_after_it_ends_the_order():
    md = _run({1: _page(HEADING, "REASONS")})
    assert "order_banner" in md.unverified


def test_a_reasons_line_is_skipped_only_before_any_order_text():
    md = _run({1: _page(HEADING, "A The order.", "REASONS", "B Hidden.")})
    assert _value(md) == "A The order."


def test_a_footnote_marker_raised_inside_the_order_is_dropped():
    marker = word("1", 113.0 + 6 * 7, 130.0, superscript=True, width=4)
    md = _run({1: _page(HEADING, "Revenue", RULE)[:2] + [marker] + _page(RULE, start=160.0)})
    assert _value(md) == "Revenue"


def test_a_raised_word_that_is_not_a_digit_stays():
    raised = word("th", 113.0 + 60, 130.0, superscript=True, width=8)
    md = _run({1: _page(HEADING, "Revenue", RULE)[:2] + [raised] + _page(RULE, start=160.0)})
    assert _value(md) == "Revenue th"


def test_a_line_made_only_of_a_raised_digit_leaves_no_trace():
    marker = word("1", 113.0, 160.0, superscript=True, width=4)
    md = _run({1: _page(HEADING, "Revenue") + [marker] + _page(RULE, start=190.0)})
    assert _value(md) == "Revenue"
    assert len(md.fields["order_banner"].boxes) == 1


# lines that end the order


@pytest.mark.parametrize("stopper", [
    "(Given by Smith J)",
    "REASONS FOR JUDGMENT",
    "Table of Contents",
    "Para No",
])
def test_a_line_that_can_only_follow_the_order_ends_it(stopper):
    md = _run({1: _page(HEADING, "A The order.", stopper, "B Hidden.")})
    assert _value(md) == "A The order."


def test_a_line_inside_the_party_block_ends_the_order():
    party = word("Appellant", 113.0, 190.0, width=60)
    md = Metadata()
    md.set("court", "IN THE SUPREME COURT OF NEW ZEALAND")
    md.set("parties", [{"name": "A", "role": "Appellant"}], group_lines([party]))
    md = _run({1: _page(HEADING, "A The order.") + [party] + _page("B Hidden.", start=220.0)}, md=md)
    assert _value(md) == "A The order."


def test_the_second_rule_ends_the_order_even_when_the_first_was_skipped():
    md = _run({1: _page(HEADING, RULE, "A One.", RULE, "B Hidden.")})
    assert _value(md) == "A One."


# lines that end the order only where no rule was printed (the High Court)


def test_a_delivery_notice_ends_the_order_where_no_rule_is_printed():
    md = _run({1: _page(HEADING, "Costs", "This judgment was delivered by me on 1 May 2020 pursuant to r 11.5", "x")},
              court="IN THE HIGH COURT OF NEW ZEALAND")
    assert _value(md) == "Costs"


def test_a_delivery_notice_is_order_text_where_a_rule_is_printed():
    md = _run({1: _page(HEADING, "This judgment was delivered by me on 1 May 2020 pursuant to r 11.5", RULE, "[1] x")},
              court="IN THE HIGH COURT OF NEW ZEALAND")
    assert "delivered by me" in _value(md)


def test_a_front_matter_label_ends_the_order_where_no_rule_is_printed():
    md = _run({1: _page(HEADING, "Costs", "Counsel: A Smith", "x")}, court="IN THE HIGH COURT OF NEW ZEALAND")
    assert _value(md) == "Costs"


def test_a_front_matter_label_is_order_text_where_a_rule_is_printed():
    md = _run({1: _page(HEADING, "Counsel: A Smith", RULE)}, court="IN THE HIGH COURT OF NEW ZEALAND")
    assert _value(md) == "Counsel: A Smith"


def test_a_solicitors_label_ends_the_order_even_where_a_rule_is_printed():
    md = _run({1: _page(HEADING, "A The order.", "Solicitors: Crown Law", RULE, "[1] x")},
              court="IN THE HIGH COURT OF NEW ZEALAND")
    assert _value(md) == "A The order."


def test_a_bold_flush_heading_of_the_body_ends_the_order_in_the_high_court():
    page = _page(HEADING, "Costs") + _page("Introduction", start=190.0, bold=True) + _page("[1] Text.", start=220.0)
    md = _run({1: page, 2: _page("[2] More.", start=100.0)}, court="IN THE HIGH COURT OF NEW ZEALAND")
    assert _value(md) == "Costs"


def test_a_bold_flush_line_is_order_text_in_the_supreme_court():
    page = _page(HEADING) + _page("The application is dismissed", start=130.0, bold=True)
    md = _run({1: page + _page(RULE, start=160.0)})
    assert _value(md) == "The application is dismissed"


# "[n]" lines


def test_a_numbered_paragraph_ends_the_order_in_the_court_of_appeal():
    md = _run({1: _page(HEADING, "A The order.", "[1] First paragraph.")}, court="IN THE COURT OF APPEAL OF NEW ZEALAND")
    assert _value(md) == "A The order."


def test_a_numbered_paragraph_after_the_order_is_the_first_paragraph_in_the_supreme_court():
    md = _run({1: _page(HEADING, "The appeal is dismissed.", "[1] First paragraph.")})
    assert _value(md) == "The appeal is dismissed."


def test_a_numbered_line_after_a_colon_is_a_ground_of_the_order():
    md = _run({1: _page(HEADING, "The grounds are:", "[1] First ground.", "[2] Second ground.", RULE)})
    assert _value(md) == "The grounds are: [1] First ground. [2] Second ground."


def test_a_wrapped_reference_to_a_paragraph_is_order_text():
    md = _run({1: _page(HEADING, "The appeal from", "[5] is dismissed.", RULE)})
    assert _value(md) == "The appeal from [5] is dismissed."


def test_a_run_of_grounds_goes_on_past_a_capitalised_line():
    md = _run({1: _page(HEADING, "The grounds are:", "[1] First ground.", "[2] Second ground.", "[3] Third.", RULE)})
    assert _value(md).endswith("[3] Third.")


def test_every_numbered_line_is_order_text_when_reasons_follow_in_the_supreme_court():
    md = _run({1: _page(HEADING, "[1] The fixture is vacated.", "[2] Submissions are due.", RULE, "REASONS")})
    assert _value(md) == "[1] The fixture is vacated. [2] Submissions are due."


def test_a_reasons_heading_on_a_later_page_counts():
    md = _run({1: _page(HEADING, "[1] The fixture is vacated.", "[2] Submissions are due."),
               2: _page("REASONS")})
    assert _value(md) == "[1] The fixture is vacated. [2] Submissions are due."


def test_a_reasons_heading_above_the_judgment_heading_does_not_count():
    md = _run({1: _page("REASONS FOR JUDGMENT OF THE COURT", "[1] First paragraph.")})
    assert "order_banner" in md.unverified


def test_the_first_numbered_line_with_nothing_before_it_ends_the_order_when_no_reasons_follow():
    md = _run({1: _page(HEADING, "[1] First paragraph.")})
    assert "order_banner" in md.unverified


# runs of style


def test_italic_and_bold_runs_are_located_in_the_banner_text():
    elements = [word("The", 113.0, 130.0, width=20), word("Siemer", 140.0, 130.0, italic=True, width=36),
                word("fails", 180.0, 130.0, bold=True, width=30)]
    md = _run({1: _page(HEADING) + elements + _page(RULE, start=160.0)})
    assert _value(md) == "The Siemer fails"
    assert md.fields["order_banner"].italic_runs[0]["text"] == "Siemer"
    assert md.fields["order_banner"].bold_runs[0]["text"] == "fails"


# the two patterns


@pytest.mark.parametrize("text", [
    "This judgment was delivered by me on 1 May 2020",
    "The oral judgment is delivered on 28 May 2012",
    "This reserved judgment of Associate Judge Smith was delivered by me",
    "Pursuant to r 11.5 of the High Court Rules",
    "In accordance with rule 11.5",
])
def test_the_delivery_notice_matches_its_printed_forms(text):
    assert DELIVERY_NOTICE.match(text)


@pytest.mark.parametrize("text", [
    "The judgment of the Court of Appeal was delivered in 2019",
    "This judgment was handed down on 1 May",
    "Judgment was delivered by me",
])
def test_the_delivery_notice_does_not_match_prose(text):
    assert not DELIVERY_NOTICE.match(text)


@pytest.mark.parametrize("text", ["Solicitor: Crown Law", "Solicitors:", "Solicitors/counsel: X", "Solicitors / Party: X"])
def test_the_solicitor_label_matches(text):
    assert SOLICITOR_LABEL.match(text)


@pytest.mark.parametrize("text", ["Solicitors", "The Solicitor: X", "Solicitor General: X"])
def test_the_solicitor_label_does_not_match_other_lines(text):
    assert not SOLICITOR_LABEL.match(text)


# pinned after mutation testing

HIGH_COURT = "IN THE HIGH COURT OF NEW ZEALAND"
APPEAL = "IN THE COURT OF APPEAL OF NEW ZEALAND"


def test_the_delivery_notice_matches_in_any_case():
    assert DELIVERY_NOTICE.match("this judgment was delivered by me")


def test_a_lone_letter_line_is_a_lettered_order_after_a_stray_reasons_line():
    md = _run({1: _page(HEADING, "REASONS", "A", "The order.", RULE)})
    assert _value(md) == "A The order."


def test_a_second_disposition_heading_above_a_lettered_order_ends_the_order():
    md = _run({1: _page(HEADING, "JUDGMENT OF THE COURT", "A The order.")})
    assert "order_banner" in md.unverified


def test_a_second_disposition_heading_after_order_text_ends_it():
    md = _run({1: _page(HEADING, "A The order.", "JUDGMENT OF THE COURT", "B Hidden.")})
    assert _value(md) == "A The order."


def test_a_numbered_line_after_a_colon_ends_the_order_outside_the_supreme_court():
    md = _run({1: _page(HEADING, "The orders are:", "[1] First.")}, court=APPEAL)
    assert _value(md) == "The orders are:"


def test_a_colon_on_the_first_line_only_does_not_open_a_run_of_grounds():
    md = _run({1: _page(HEADING, "The grounds are:", "Costs follow.", "[1] First paragraph.")})
    assert _value(md) == "The grounds are: Costs follow."


def test_a_bracketed_number_in_the_middle_of_an_order_line_does_not_end_it():
    md = _run({1: _page(HEADING, "A See [5] above.", RULE)})
    assert _value(md) == "A See [5] above."


def test_a_digit_that_is_not_raised_stays_in_the_order():
    md = _run({1: _page(HEADING, "Costs", RULE)[:2] + [word("5", 113.0 + 60, 130.0, width=4)] + _page(RULE, start=160.0)})
    assert _value(md) == "Costs 5"


def test_spaces_inside_a_line_are_collapsed():
    md = _run({1: _page(HEADING) + [word("A  The   order.", 113.0, 130.0, width=90)] + _page(RULE, start=160.0)})
    assert _value(md) == "A The order."


def test_a_rule_on_the_fourth_page_before_any_numbered_paragraph_counts_as_printed():
    pages = {1: _page(HEADING, "Counsel: A Smith"), 2: _page("Filler."), 3: _page("Filler."), 4: _page(RULE)}
    assert _value(_run(pages, court=HIGH_COURT)) == "Counsel: A Smith Filler. Filler."


def test_a_heading_on_the_second_page_is_found():
    md = _run({1: _page("Filler."), 2: _page(HEADING, "A The order.", RULE)})
    assert _value(md) == "A The order."


def test_a_reasons_heading_on_the_fourth_page_counts():
    pages = {1: _page(HEADING, "[1] The fixture is vacated."), 2: _page("Filler."), 3: _page("Filler."), 4: _page("REASONS")}
    assert _value(_run(pages)).startswith("[1] The fixture is vacated.")


def test_nothing_after_the_end_of_the_order_is_read_on_later_pages():
    md = _run({1: _page(HEADING, "A The order.", RULE), 2: _page("B Hidden.")})
    assert _value(md) == "A The order."


def test_a_footer_that_wraps_over_two_lines_is_skipped():
    footer = [word("Smith v R [2020]", 113.0, 740.0, width=96), word("NZSC 18 [3 March 2020]", 113.0, 753.8, width=130)]
    md = _run({1: _page(HEADING, "A First.") + footer, 2: _page("B Second.", RULE)})
    assert _value(md) == "A First. B Second."
