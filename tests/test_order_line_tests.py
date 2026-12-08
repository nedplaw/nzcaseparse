from nzcaseparse.layout import group_lines
from nzcaseparse.metadata.model import Metadata
from nzcaseparse.metadata.order_context import OrderContext
from nzcaseparse.metadata.order_line_tests import (
    footer_line_ids, is_in_body_heading, is_inside_party_block, is_page_furniture)
from tests.factories import PAGE_W, make_doc, word

FOOTER = "Smith v R [2020] NZSC 18 [3 March 2020]"
REGISTRY = "SYMONS v WILTSHIRE INVESTMENTS LIMITED SC 92/2011 [16 October 2012]"


def _line(text, top=40.0, x0=113.0, width=None, bold=False, page=1):
    return group_lines([word(text, x0, top, width=width if width is not None else len(text) * 6, bold=bold, page=page)])[0]


# footer_line_ids


def test_the_running_footer_at_the_foot_of_a_page_is_found():
    lines = [_line("Body text.", 100), _line(FOOTER, 760)]
    assert footer_line_ids(lines) == {id(lines[1])}


def test_a_page_with_no_footer_gives_no_ids():
    assert footer_line_ids([_line("Body text.", 100), _line("More body text.", 140)]) == set()


def test_a_footer_that_wraps_over_two_lines_gives_both_ids():
    lines = [_line("Body text.", 100), _line("Smith v R [2020]", 740), _line("NZSC 18 [3 March 2020]", 740 + 13.8)]
    assert footer_line_ids(lines) == {id(lines[1]), id(lines[2])}


def test_an_empty_page_gives_no_ids():
    assert footer_line_ids([]) == set()


# is_page_furniture


def test_a_line_in_the_footer_run_is_furniture():
    line = _line("anything", 760)
    assert is_page_furniture(line, {id(line)})


def test_a_line_that_is_a_one_line_footer_is_furniture_without_being_in_the_run():
    assert is_page_furniture(_line(FOOTER), set())


def test_a_pre_2013_registry_number_footer_is_furniture():
    assert is_page_furniture(_line(REGISTRY), set())


def test_a_registry_number_and_date_ending_a_line_is_furniture_with_no_parties_named():
    assert is_page_furniture(_line("GUILD CA 17/2004 [2 February 2005]"), set())


def test_a_registry_number_and_date_ending_a_longer_line_is_furniture():
    assert is_page_furniture(_line("A The appeal is dismissed. SC 92/2011 [16 October 2012]"), set())


def test_an_ordinary_line_is_not_furniture():
    assert not is_page_furniture(_line("A The appeal is dismissed."), {id(_line("other"))})


def test_a_registry_number_not_at_the_end_of_the_line_is_not_furniture():
    assert not is_page_furniture(_line("SC 92/2011 [16 October 2012] and more"), set())


# is_inside_party_block


def _party_md(*lines):
    md = Metadata()
    md.set("parties", [{"name": "A", "role": "Appellant"}], list(lines))
    return md


def test_a_line_whose_centre_is_inside_a_party_box_is_in_the_block():
    party = _line("BETWEEN A SMITH", 100, width=200)
    inside = _line("Appellant", 100, x0=150, width=40)
    assert is_inside_party_block(_party_md(party), inside)


def test_a_line_outside_every_party_box_is_not():
    party = _line("BETWEEN A SMITH", 100, width=200)
    assert not is_inside_party_block(_party_md(party), _line("Appellant", 300, x0=150, width=40))


def test_a_line_on_another_page_is_not():
    party = _line("BETWEEN A SMITH", 100, width=200)
    assert not is_inside_party_block(_party_md(party), _line("Appellant", 100, x0=150, width=40, page=2))


def test_a_line_to_the_right_of_the_box_is_not():
    party = _line("BETWEEN A SMITH", 100, width=100)
    assert not is_inside_party_block(_party_md(party), _line("Appellant", 100, x0=400, width=40))


def test_a_line_left_of_the_box_is_not():
    party = _line("BETWEEN A SMITH", 100, x0=300, width=100)
    assert not is_inside_party_block(_party_md(party), _line("Appellant", 100, x0=100, width=40))


def test_a_line_above_the_box_is_not():
    party = _line("BETWEEN A SMITH", 300, width=200)
    assert not is_inside_party_block(_party_md(party), _line("Appellant", 40, x0=150, width=40))


def test_a_line_whose_centre_is_on_the_edge_of_the_box_is_in_it():
    party = _line("BETWEEN A SMITH", 100, x0=100, width=100)  # box x from 100 to 200
    edge = _line("x", 100, x0=190, width=20)  # centre x = 200
    assert is_inside_party_block(_party_md(party), edge)


def test_with_no_parties_field_no_line_is_in_the_block():
    assert not is_inside_party_block(Metadata(), _line("Appellant"))


def test_a_party_box_on_another_page_does_not_match():
    party = _line("BETWEEN A SMITH", 100, width=200, page=2)
    assert not is_inside_party_block(_party_md(party), _line("Appellant", 100, x0=150, width=40))


def test_any_of_several_party_boxes_matches():
    first = _line("BETWEEN A SMITH", 100, width=200)
    second = _line("AND B JONES", 300, width=200, page=2)  # a box of its own: a field has one box per page
    md = _party_md(first, second)
    assert len(md.fields["parties"].boxes) == 2
    assert is_inside_party_block(md, _line("Respondent", 300, x0=150, width=40, page=2))


def _small(text, top, x0, width, page=1):
    return group_lines([word(text, x0, top, size=10.0, width=width, page=page)])[0]


def test_a_line_that_starts_left_of_the_box_but_is_centred_inside_it_is_in_it():
    party = _small("BETWEEN A SMITH", 100, x0=100, width=100)
    assert is_inside_party_block(_party_md(party), _small("x", 100, x0=90, width=40))


def test_a_line_that_starts_above_the_box_but_is_centred_inside_it_is_in_it():
    party = _small("BETWEEN A SMITH", 100, x0=100, width=100)  # box y from 100 to 111.5
    assert is_inside_party_block(_party_md(party), _small("x", 96, x0=120, width=20))


def test_a_line_that_ends_below_the_box_but_is_centred_inside_it_is_in_it():
    party = _small("BETWEEN A SMITH", 100, x0=100, width=100)
    assert is_inside_party_block(_party_md(party), _small("x", 105, x0=120, width=20))


def test_a_line_whose_centre_is_exactly_on_the_left_edge_is_in_the_box():
    party = _small("BETWEEN A SMITH", 100, x0=100, width=100)
    assert is_inside_party_block(_party_md(party), _small("x", 100, x0=90, width=20))  # centre x = 100


def test_a_line_whose_centre_is_exactly_on_the_top_edge_is_in_the_box():
    party = _small("BETWEEN A SMITH", 100, x0=100, width=100)
    assert is_inside_party_block(_party_md(party), _small("x", 94.25, x0=120, width=20))  # centre y = 100


def test_a_line_whose_centre_is_exactly_on_the_bottom_edge_is_in_the_box():
    party = _small("BETWEEN A SMITH", 100, x0=100, width=100)
    assert is_inside_party_block(_party_md(party), _small("x", 105.75, x0=120, width=20))  # centre y = 111.5


# is_in_body_heading

CONTEXT = OrderContext(has_separator=False, body_margin=113.0, is_supreme_court=False, is_court_of_appeal=False)
SUPREME = OrderContext(False, 113.0, True, False)
APPEAL = OrderContext(False, 113.0, False, True)


def _heading(text="Introduction", x0=113.0, bold=True, width=None):
    return _line(text, 200, x0=x0, bold=bold, width=width)


def test_a_bold_short_flush_line_with_no_full_stop_is_a_heading():
    assert is_in_body_heading(_heading(), CONTEXT, PAGE_W)


def test_with_no_body_margin_there_is_no_heading():
    no_margin = OrderContext(False, None, False, False)
    assert not is_in_body_heading(_heading(), no_margin, PAGE_W)


def test_a_supreme_court_line_is_never_a_heading():
    assert not is_in_body_heading(_heading(), SUPREME, PAGE_W)


def test_a_line_within_twenty_five_points_of_the_margin_is_flush():
    assert is_in_body_heading(_heading(x0=138.0), CONTEXT, PAGE_W)


def test_a_line_more_than_twenty_five_points_from_the_margin_is_not():
    assert not is_in_body_heading(_heading(x0=138.5), CONTEXT, PAGE_W)


def test_a_line_left_of_the_margin_is_flush():
    assert is_in_body_heading(_heading(x0=60.0), CONTEXT, PAGE_W)


def test_a_line_that_is_not_bold_is_not_a_heading():
    assert not is_in_body_heading(_heading(bold=False), CONTEXT, PAGE_W)


def test_a_line_that_is_only_partly_bold_is_not_a_heading():
    bold = word("Intro", 113.0, 200, bold=True, width=30)
    plain = word("duction", 145.0, 200, bold=False, width=40)
    line = group_lines([bold, plain])[0]
    assert not is_in_body_heading(line, CONTEXT, PAGE_W)


def test_a_line_ending_in_a_full_stop_is_not_a_heading():
    assert not is_in_body_heading(_heading("A sentence."), CONTEXT, PAGE_W)


def test_a_line_ending_in_an_exclamation_mark_is_not_a_heading():
    assert not is_in_body_heading(_heading("Stop!"), CONTEXT, PAGE_W)


def test_a_line_ending_in_a_question_mark_or_colon_can_be_a_heading():
    assert is_in_body_heading(_heading("Why?"), CONTEXT, PAGE_W)
    assert is_in_body_heading(_heading("Orders:"), CONTEXT, PAGE_W)


def test_a_full_stop_in_the_middle_of_the_line_does_not_matter():
    assert is_in_body_heading(_heading("Part 1. Background"), CONTEXT, PAGE_W)


def test_a_heading_may_be_a_hundred_characters_long():
    assert is_in_body_heading(_heading("A" * 100, width=300), CONTEXT, PAGE_W)


def test_a_line_over_a_hundred_characters_is_not_a_heading():
    assert not is_in_body_heading(_heading("A" * 101, width=300), CONTEXT, PAGE_W)


def test_a_line_that_opens_in_lower_case_is_a_wrapped_tail_and_not_a_heading():
    assert not is_in_body_heading(_heading("band B basis"), CONTEXT, PAGE_W)


def test_a_line_that_opens_with_a_digit_can_be_a_heading():
    assert is_in_body_heading(_heading("1 Introduction"), CONTEXT, PAGE_W)


def test_the_text_is_taken_from_the_stripped_line():
    assert not is_in_body_heading(_heading("A sentence.  "), CONTEXT, PAGE_W)


def test_a_court_of_appeal_line_that_stops_short_of_the_right_margin_is_a_heading():
    assert is_in_body_heading(_heading(width=100), APPEAL, PAGE_W)


def test_a_court_of_appeal_line_that_runs_to_the_right_margin_is_a_wrapped_order_line():
    assert not is_in_body_heading(_heading(width=PAGE_W - 113.0 - 50.0), APPEAL, PAGE_W)


def test_a_court_of_appeal_line_exactly_ninety_five_points_short_is_not_a_heading():
    assert not is_in_body_heading(_heading(width=PAGE_W - 113.0 - 95.0), APPEAL, PAGE_W)


def test_a_court_of_appeal_line_just_over_ninety_five_points_short_is_a_heading():
    assert is_in_body_heading(_heading(width=PAGE_W - 113.0 - 95.5), APPEAL, PAGE_W)


def test_a_court_of_appeal_line_that_opens_a_list_of_orders_is_not_a_heading():
    assert not is_in_body_heading(_heading("A We make the following orders:"), APPEAL, PAGE_W)


def test_the_page_width_is_the_pages_own():
    narrow = make_doc({1: [word("x", 0, 0)]}, width=300.0).page(1).width
    assert not is_in_body_heading(_heading(width=100), APPEAL, narrow)
