from nzcaseparse.metadata.judgment_heading import set_judgment_heading
from nzcaseparse.metadata.model import Metadata
from tests.factories import make_doc, word

PITCH = 14.0
FOOTER = "SMITH v JONES [2020] NZSC 92 [30 January 2020]"
NONE_FOUND = ["judgment_type", "given_by"]


def _w(text, top, page=1):
    return word(text, 113.0, top, width=len(text) * 6, page=page)


def _page(*texts, start=100):
    return [_w(t, start + i * PITCH) for i, t in enumerate(texts)]


def _read(pages):
    md = Metadata()
    set_judgment_heading(make_doc(pages), md)
    return md


def _vals(md):
    f = md.fields
    return (f["judgment_type"].value if "judgment_type" in f else None, f["given_by"].value if "given_by" in f else None)


# -- type and judge from the heading itself ----------------------------------------------

def test_a_judgment_of_the_court_is_a_court_judgment_by_the_court_with_its_box():
    md = _read({1: _page("JUDGMENT OF THE COURT")})
    assert _vals(md) == ("court", "the Court")
    assert md.fields["given_by"].bbox[1] == 100 and md.fields["judgment_type"].bbox[1] == 100


def test_a_named_judge_heading_is_an_individual_judgment_with_the_clause_as_printed():
    assert _vals(_read({1: _page("JUDGMENT OF WILLIAM YOUNG J")})) == ("individual", "WILLIAM YOUNG J")


def test_several_judges_in_the_clause_are_kept_whole():
    assert _vals(_read({1: _page("JUDGMENT OF WILLIAM YOUNG AND ELLEN FRANCE JJ")}))[1] == "WILLIAM YOUNG AND ELLEN FRANCE JJ"


def test_a_clause_that_begins_the_court_with_a_descriptive_tail_is_still_the_court():
    assert _vals(_read({1: _page("JUDGMENT OF THE COURT GRANTING LEAVE TO INTERVENE")})) == ("court", "the Court")


def test_a_stray_mark_inside_the_court_clause_is_ignored():
    assert _vals(_read({1: _page("JUDGMENT OF TH`E COURT")})) == ("court", "the Court")


def test_a_descriptive_tail_after_the_last_judge_suffix_is_cut():
    assert _vals(_read({1: _page("JUDGMENT OF McGRATH J ON BAIL APPLICATION")}))[1] == "McGRATH J"


def test_the_tail_is_cut_after_the_last_of_several_judges():
    assert _vals(_read({1: _page("JUDGMENT OF GLAZEBROOK J AND O'REGAN J ON COSTS")}))[1] == "GLAZEBROOK J AND O'REGAN J"


def test_name_words_after_a_j_are_part_of_the_name_and_stay():
    assert _vals(_read({1: _page("JUDGMENT OF ASSOCIATE JUDGE P J ANDREW")}))[1] == "ASSOCIATE JUDGE P J ANDREW"


def test_a_clause_with_no_judge_suffix_is_kept_as_printed():
    assert _vals(_read({1: _page("JUDGMENT OF JUSTICE KOS")}))[1] == "JUSTICE KOS"


def test_a_heading_with_no_clause_gives_no_type_and_no_judge():
    md = _read({1: _page("REASONS")})
    assert md.fields == {} and md.unverified == NONE_FOUND


def test_judgment_on_costs_names_no_one():
    assert _read({1: _page("JUDGMENT ON COSTS")}).unverified == NONE_FOUND


def test_a_document_with_no_heading_marks_both_fields_unverified():
    assert _read({1: _page("Some ordinary text", "More text")}).unverified == NONE_FOUND


def test_a_page_with_no_text_has_no_heading():
    assert _read({1: []}).unverified == NONE_FOUND


def test_a_heading_in_lower_case_prose_is_not_a_heading():
    assert _read({1: _page("judgment of Laurenson J, now reported")}).unverified == NONE_FOUND


# -- attribution -----------------------------------------------------------------------

def test_a_given_by_line_under_the_heading_names_the_judge_and_both_lines_are_boxed():
    md = _read({1: _page("REASONS OF THE COURT", "(Given by Smith J)")})
    assert _vals(md) == ("court", "Smith J")
    assert md.fields["given_by"].bbox[1] == 100 and md.fields["given_by"].bbox[3] > 100 + PITCH
    assert md.fields["judgment_type"].bbox == md.fields["given_by"].bbox


def test_a_delivered_by_line_is_also_an_attribution():
    assert _vals(_read({1: _page("REASONS OF THE COURT", "(Delivered by Smith J)")}))[1] == "Smith J"


def test_an_attribution_in_the_heading_line_itself_is_taken_and_the_heading_still_matches():
    assert _vals(_read({1: _page("REASONS OF THE COURT (Given by Smith J)")})) == ("court", "Smith J")


def test_a_bracketed_line_between_the_heading_and_its_attribution_is_skipped_and_boxed():
    md = _read({1: _page("REASONS FOR JUDGMENT OF THE COURT", "(RECUSAL APPLICATION)", "(Given by McGrath J)")})
    assert _vals(md) == ("court", "McGrath J")
    assert md.fields["given_by"].bbox[3] > 100 + 2 * PITCH


def test_a_bracketed_line_not_followed_by_an_attribution_gives_no_attribution():
    md = _read({1: _page("REASONS OF THE COURT", "(RECUSAL APPLICATION)", "Some text")})
    assert _vals(md) == ("court", "the Court")


def test_an_attribution_that_opens_the_next_page_is_found_past_the_footer():
    md = _read({1: _page("REASONS OF THE COURT", start=700) + [_w(FOOTER, 740)], 2: _page("(Given by Smith J)")})
    assert _vals(md) == ("court", "Smith J")


def test_an_attribution_does_not_cross_the_last_page():
    assert _vals(_read({1: _page("REASONS OF THE COURT")})) == ("court", "the Court")


def test_the_attribution_is_not_taken_from_a_line_that_is_not_a_given_by():
    assert _vals(_read({1: _page("REASONS OF THE COURT", "Given by Smith J")})) == ("court", "the Court")


def test_a_bare_disposition_heading_does_not_block_a_later_attribution():
    md = _read({1: _page("JUDGMENT OF THE COURT"), 2: _page("REASONS OF THE COURT", "(Given by Smith J)")})
    assert _vals(md) == ("court", "Smith J")
    assert md.fields["judgment_type"].page == 2 and md.fields["given_by"].page == 2


def test_an_explicit_attribution_beats_the_first_headings_clause():
    md = _read({1: _page("JUDGMENT OF WILLIAM YOUNG J"), 2: _page("REASONS OF THE COURT", "(Given by Smith J)")})
    assert _vals(md) == ("individual", "Smith J")


def test_the_first_attribution_wins():
    md = _read({1: _page("REASONS OF THE COURT", "(Given by Smith J)"),
                2: _page("REASONS OF THE COURT", "(Given by Jones J)")})
    assert _vals(md)[1] == "Smith J"


def test_the_first_type_wins():
    assert _vals(_read({1: _page("JUDGMENT OF THE COURT", "JUDGMENT OF WILLIAM YOUNG J")}))[0] == "court"


def test_the_first_headings_clause_is_the_fallback_judge():
    assert _vals(_read({1: _page("JUDGMENT OF KOS J", "JUDGMENT OF WILLIAM YOUNG J")}))[1] == "KOS J"


def test_a_heading_with_no_clause_does_not_become_the_fallback():
    assert _vals(_read({1: _page("REASONS", "JUDGMENT OF KOS J")}))[1] == "KOS J"


# -- pre-2005 "delivered by" -------------------------------------------------------------

def test_the_judge_after_delivered_by_on_the_heading_line_is_taken_and_the_clause_stays_the_court():
    assert _vals(_read({1: _page("JUDGMENT OF THE COURT DELIVERED BY TIPPING J")})) == ("court", "TIPPING J")


def test_a_delivered_by_name_wrapped_onto_the_next_line_is_taken_and_both_lines_boxed():
    md = _read({1: _page("JUDGMENT OF THE COURT DELIVERED BY", "WILLIAM YOUNG J")})
    assert _vals(md) == ("court", "WILLIAM YOUNG J")
    assert md.fields["given_by"].bbox[3] > 100 + PITCH


def test_a_delivered_by_line_of_its_own_under_the_heading_is_taken():
    md = _read({1: _page("JUDGMENT OF THE COURT", "DELIVERED BY WILLIAM YOUNG J")})
    assert _vals(md) == ("court", "WILLIAM YOUNG J")
    assert md.fields["given_by"].bbox[3] > 100 + PITCH


def test_delivered_by_prose_in_lower_case_is_not_a_heading_at_all():
    assert _read({1: _page("judgment of the Court delivered by Salmond J, a Full Court")}).unverified == NONE_FOUND


def test_delivered_by_something_that_is_not_a_judge_is_not_taken():
    assert _vals(_read({1: _page("JUDGMENT OF THE COURT DELIVERED BY THE REGISTRAR")}))[1] != "THE REGISTRAR"


def test_a_delivered_by_line_of_its_own_must_name_a_judge():
    assert _vals(_read({1: _page("JUDGMENT OF THE COURT", "DELIVERED BY THE REGISTRAR")})) == ("court", "the Court")


def test_a_wrapped_delivered_by_name_must_be_a_judge():
    assert _vals(_read({1: _page("JUDGMENT OF THE COURT DELIVERED BY", "THE REGISTRAR")}))[1] != "THE REGISTRAR"


def test_a_bracketed_attribution_beats_a_delivered_by_on_the_heading():
    md = _read({1: _page("JUDGMENT OF THE COURT DELIVERED BY TIPPING J (Given by Smith J)")})
    assert _vals(md)[1] == "Smith J"


def test_a_delivered_by_on_the_heading_beats_one_on_the_next_line():
    md = _read({1: _page("JUDGMENT OF THE COURT DELIVERED BY TIPPING J", "DELIVERED BY WILLIAM YOUNG J")})
    assert _vals(md)[1] == "TIPPING J"


# -- other headings -----------------------------------------------------------------------

def test_a_registrars_decision_reviewed_by_one_judge_is_an_individual_judgment():
    md = _read({1: _page("REVIEW OF REGISTRAR'S DECISION ON DISBURSEMENTS", "BY GLAZEBROOK J")})
    assert _vals(md) == ("individual", "GLAZEBROOK J")
    assert md.fields["given_by"].bbox[3] > 100 + PITCH


def test_a_registrar_review_that_names_no_judge_is_nothing():
    assert _read({1: _page("REVIEW OF REGISTRAR'S DECISION", "BY THE COURT")}).unverified == NONE_FOUND


def test_a_registrar_review_does_not_replace_a_type_already_found():
    md = _read({1: _page("JUDGMENT OF THE COURT", "REVIEW OF REGISTRAR'S DECISION", "BY GLAZEBROOK J")})
    assert md.fields["judgment_type"].value == "court"


def test_a_registrar_review_does_not_replace_a_judge_already_found():
    md = _read({1: _page("JUDGMENT OF KOS J (Given by Smith J)", "REVIEW OF REGISTRAR'S DECISION", "BY GLAZEBROOK J")})
    assert _vals(md) == ("individual", "Smith J")


def test_a_title_cut_at_the_line_end_is_read_with_the_next_line():
    md = _read({1: _page("SENTENCING NOTES OF", "JUSTICE GWYN")})
    assert _vals(md) == ("individual", "JUSTICE GWYN")
    assert md.fields["given_by"].bbox[3] > 100 + PITCH


def test_a_title_cut_at_the_line_end_with_nothing_after_it_is_nothing():
    assert _read({1: _page("SENTENCING NOTES OF")}).unverified == NONE_FOUND


def test_a_wrapped_title_must_be_in_capitals():
    assert _read({1: _page("Sentencing notes of", "JUSTICE GWYN")}).unverified == NONE_FOUND


def test_a_wrapped_title_can_end_in_a_decision_word_when_the_next_line_opens_with_of():
    md = _read({1: _page("JUDGMENT AS TO COSTS", "OF JUSTICE GWYN")})
    assert _vals(md) == ("individual", "JUSTICE GWYN")


# -- where it looks -----------------------------------------------------------------------

def test_headings_are_read_from_the_first_five_pages_only():
    late = _read({n: (_page("Text") if n != 6 else _page("JUDGMENT OF THE COURT")) for n in range(1, 7)})
    on_five = _read({n: (_page("Text") if n != 5 else _page("JUDGMENT OF THE COURT")) for n in range(1, 7)})
    assert late.unverified == NONE_FOUND and _vals(on_five) == ("court", "the Court")


def test_a_heading_on_a_later_page_is_boxed_on_that_page():
    md = _read({1: _page("Text"), 2: _page("JUDGMENT OF THE COURT")})
    assert md.fields["given_by"].page == 2


# -- cases that pin each rule -------------------------------------------------------------

import pytest


@pytest.mark.parametrize("opener", ["ON", "IN", "FOR", "RE", "AS", "UPON", "TO", "OF", "AT", "ABOUT", "CONCERNING",
                                    "RECALLING", "GRANTING", "DECLINING", "DISMISSING", "ALLOWING", "REFUSING", "on"])
def test_each_descriptive_opener_cuts_the_tail_after_the_last_judge_suffix(opener):
    assert _vals(_read({1: _page(f"JUDGMENT OF KOS J {opener} SOMETHING ELSE")}))[1] == "KOS J"


def test_a_word_that_merely_ends_in_j_is_not_a_judge_suffix():
    assert _vals(_read({1: _page("JUDGMENT OF ASSOCIATE JUDGE MAJ ON COSTS")}))[1] == "ASSOCIATE JUDGE MAJ ON COSTS"


def test_the_tail_opener_must_follow_the_last_suffix_directly():
    assert _vals(_read({1: _page("JUDGMENT OF ASSOCIATE JUDGE P J ANDREW ON COSTS")}))[1] == "ASSOCIATE JUDGE P J ANDREW ON COSTS"


def test_the_court_clause_is_tested_in_upper_case_when_there_is_no_attribution():
    assert _vals(_read({1: _page("Judgment of THE Court")}))[1] == "the Court"


def test_a_judgment_for_the_court_is_a_court_judgment():
    assert _vals(_read({1: _page("JUDGMENT FOR THE COURT")})) == ("court", "the Court")


def test_a_registrar_review_may_name_the_registrar_with_the_article():
    assert _vals(_read({1: _page("REVIEW OF THE REGISTRAR'S DECISION", "BY GLAZEBROOK J")}))[0] == "individual"


def test_a_registrar_review_judge_may_be_a_president():
    assert _vals(_read({1: _page("REVIEW OF REGISTRAR'S DECISION", "BY SMITH P")}))[1] == "SMITH P"


def test_a_registrar_review_judge_must_be_in_capitals():
    assert _read({1: _page("REVIEW OF REGISTRAR'S DECISION", "BY Glazebrook J")}).unverified == NONE_FOUND


def test_a_registrar_review_judge_must_end_in_a_judge_suffix():
    assert _read({1: _page("REVIEW OF REGISTRAR'S DECISION", "BY GLAZEBROOK")}).unverified == NONE_FOUND


def test_a_registrar_review_is_boxed_on_both_lines_and_the_judge_given_with_the_type():
    md = _read({1: _page("REVIEW OF REGISTRAR'S DECISION", "BY GLAZEBROOK J")})
    assert md.fields["given_by"].bbox[1] == 100 and md.fields["judgment_type"].bbox == md.fields["given_by"].bbox


def test_a_registrar_review_after_an_attribution_with_no_type_sets_the_type_and_keeps_the_judge():
    md = _read({1: _page("REASONS (Given by Smith J)", "REVIEW OF REGISTRAR'S DECISION", "BY GLAZEBROOK J")})
    assert _vals(md) == ("individual", "Smith J")


def test_a_heading_that_already_matches_is_not_joined_to_the_next_line():
    md = _read({1: _page("JUDGMENT OF THE COURT", "OF COUNSEL")})
    assert md.fields["given_by"].bbox[3] < 100 + PITCH


def test_a_wrapped_title_that_is_not_in_capitals_is_not_joined_even_when_the_next_line_opens_with_of():
    assert _read({1: _page("Sentencing notes", "OF JUSTICE GWYN")}).unverified == NONE_FOUND


def test_a_wrapped_title_can_be_completed_by_a_line_opening_with_by():
    assert _vals(_read({1: _page("JUDGMENT AS TO COSTS", "BY JUSTICE GWYN")})) == ("individual", "JUSTICE GWYN")


def test_a_wrapped_title_that_the_next_line_does_not_complete_gives_nothing():
    assert _read({1: _page("JUDGMENT AS TO COSTS", "OF something lower")}).unverified == NONE_FOUND


def test_a_delivered_by_judge_on_the_next_line_is_ignored_when_the_heading_is_not_in_capitals():
    assert _vals(_read({1: _page("Judgment of the Court", "DELIVERED BY WILLIAM YOUNG J")}))[1] == "the Court"


def test_a_delivered_by_tail_is_ignored_when_the_heading_is_not_in_capitals():
    assert _vals(_read({1: _page("Judgment of the Court DELIVERED BY TIPPING J")}))[1] != "TIPPING J"


def test_a_wrapped_delivered_by_is_ignored_when_the_heading_is_not_in_capitals():
    assert _vals(_read({1: _page("Judgment of the Court DELIVERED BY", "WILLIAM YOUNG J")}))[1] != "WILLIAM YOUNG J"


def test_the_delivered_by_tail_is_taken_off_the_heading_before_it_is_matched():
    md = _read({1: _page("JUDGMENT DELIVERED BY TIPPING J")})
    assert md.fields["given_by"].value == "TIPPING J" and "judgment_type" not in md.fields


def test_a_wrapped_delivered_by_is_taken_off_the_heading_before_it_is_matched():
    md = _read({1: _page("JUDGMENT DELIVERED BY", "TIPPING J")})
    assert md.fields["given_by"].value == "TIPPING J" and md.fields["given_by"].bbox[1] == 100 and "judgment_type" not in md.fields


def test_an_inline_attribution_is_taken_off_the_heading_before_it_is_matched():
    md = _read({1: _page("JUDGMENT (Given by Smith J)")})
    assert md.fields["given_by"].value == "Smith J" and "judgment_type" not in md.fields


def test_an_inline_attribution_on_a_wrapped_title_is_boxed_on_both_lines():
    md = _read({1: _page("SENTENCING NOTES OF (Given by Smith J)", "JUSTICE GWYN")})
    assert md.fields["given_by"].value == "Smith J" and md.fields["given_by"].bbox[3] > 100 + PITCH


def test_an_inline_delivered_by_is_an_attribution():
    assert _vals(_read({1: _page("JUDGMENT OF THE COURT (Delivered by Smith J)")}))[1] == "Smith J"


def test_a_bracketed_line_that_is_the_last_line_has_nothing_after_it():
    assert _vals(_read({1: _page("REASONS OF THE COURT", "(RECUSAL APPLICATION)")})) == ("court", "the Court")


def test_a_line_that_is_not_bracketed_does_not_let_the_attribution_below_it_count():
    assert _vals(_read({1: _page("REASONS OF THE COURT", "Some text", "(Given by Smith J)")})) == ("court", "the Court")


def test_a_bracketed_line_with_a_full_stop_is_still_an_aside():
    assert _vals(_read({1: _page("REASONS OF THE COURT", "(RECUSAL APPLICATION).", "(Given by Smith J)")}))[1] == "Smith J"


def test_the_aside_and_the_attribution_are_both_boxed_with_the_heading():
    md = _read({1: _page("REASONS OF THE COURT", "(RECUSAL APPLICATION)", "(Given by Smith J)")})
    assert md.fields["given_by"].bbox[1] == 100 and md.fields["given_by"].bbox[3] > 100 + 2 * PITCH


def test_a_wrapped_delivered_by_is_boxed_from_the_heading():
    md = _read({1: _page("JUDGMENT OF THE COURT DELIVERED BY", "WILLIAM YOUNG J")})
    assert md.fields["given_by"].bbox[1] == 100 and md.fields["given_by"].bbox[3] > 100 + PITCH
