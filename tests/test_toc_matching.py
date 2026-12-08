from nzcaseparse.layout import Line
from nzcaseparse.paragraphs.toc_matching import (
    heading_words, is_word_subsequence, match_toc_row_run, match_toc_run, normalize_heading,
    strip_toc_pinpoint, toc_near_match)
from tests.factories import word


def _line(text, x0=100.0, top=100.0, **style):
    return Line(page=1, elements=[word(text, x0, top, **style)])


def _bold(text, x0=100.0, top=100.0):
    return _line(text, x0, top, bold=True)


def _words(text):
    return [heading_words(text)]


# ── normalize_heading ──

def test_normalize_lowers_case_and_drops_all_whitespace():
    assert normalize_heading("  The  Crown ") == "thecrown"


def test_normalize_cuts_trailing_question_mark_full_stop_and_colon():
    assert normalize_heading("Why?") == "why"
    assert normalize_heading("Why.") == "why"
    assert normalize_heading("Why:") == "why"
    assert normalize_heading("Why?.:") == "why"


def test_normalize_keeps_punctuation_inside_the_text():
    assert normalize_heading("A.B") == "a.b"


def test_normalize_folds_three_dots_to_one_ellipsis():
    assert normalize_heading('holds ... in') == normalize_heading('holds … in')
    assert normalize_heading("a...b") == "a…b"


def test_normalize_cuts_whitespace_left_before_the_final_mark():
    assert normalize_heading("Why ?") == "why"


# ── strip_toc_pinpoint ──

def test_strip_pinpoint_cuts_a_trailing_bracketed_number():
    assert strip_toc_pinpoint("Introduction [183]") == "Introduction"
    assert strip_toc_pinpoint("Introduction [1]  ") == "Introduction"


def test_strip_pinpoint_leaves_a_four_digit_or_inner_bracket():
    assert strip_toc_pinpoint("Intro [1830]") == "Intro [1830]"
    assert strip_toc_pinpoint("Intro [3] more") == "Intro [3] more"
    assert strip_toc_pinpoint("Intro [] ") == "Intro [] "


# ── heading_words, is_word_subsequence ──

def test_heading_words_lowercases_and_splits():
    assert heading_words("The Crown, again") == ["the", "crown", "again"]


def test_heading_words_keeps_apostrophes_and_hyphens_inside_a_word():
    assert heading_words("Crown's anti-suit") == ["crown's", "anti-suit"]
    assert heading_words("Crown’s") == ["crown’s"]


def test_heading_words_keeps_digits_and_macron_letters():
    assert heading_words("Tāmaki 12") == ["tāmaki", "12"]


def test_subsequence_in_order_not_contiguous():
    assert is_word_subsequence(["a", "c"], ["a", "b", "c"])


def test_subsequence_fails_when_out_of_order_or_missing():
    assert not is_word_subsequence(["c", "a"], ["a", "b", "c"])
    assert not is_word_subsequence(["a", "d"], ["a", "b", "c"])


def test_empty_is_a_subsequence():
    assert is_word_subsequence([], ["a"])


# ── toc_near_match ──

def test_near_match_with_extra_words_in_the_entry():
    entry = _words("whether they found that there was a reasonable possibility")
    assert toc_near_match("whether they found a reasonable possibility", entry)


def test_near_match_with_extra_words_in_the_candidate():
    entry = _words("whether they found a reasonable possibility")
    assert toc_near_match("whether they found that there was a reasonable possibility", entry)


def test_near_match_allows_exactly_four_extra_words():
    assert toc_near_match("a b", _words("a x y z w b"))


def test_near_match_refuses_five_extra_words():
    assert not toc_near_match("a b", _words("a x y z w v b"))


def test_near_match_refuses_an_identical_word_list():
    assert not toc_near_match("a b", _words("a b"))


def test_near_match_refuses_a_changed_word():
    assert not toc_near_match("a q", _words("a x b"))


def test_near_match_refuses_crown_against_crowns_apostrophe_s():
    assert not toc_near_match("Crown submissions", _words("The Crown's submissions"))


def test_near_match_with_no_entries_or_no_words():
    assert not toc_near_match("a b", None)
    assert not toc_near_match("a b", [])
    assert not toc_near_match("... ", _words("a b"))


def test_near_match_tries_every_entry():
    assert toc_near_match("a b", [heading_words("q r s"), heading_words("a x b")])


# ── match_toc_run ──

def test_run_of_one_line_that_is_an_entry():
    lines = [_bold("Background"), _bold("Other", top=120)]
    assert match_toc_run(lines, 0, "bold", {"background"}) == 1


def test_run_of_one_line_ignores_a_trailing_pinpoint_and_case():
    assert match_toc_run([_bold("BACKGROUND [12]")], 0, "bold", {"background"}) == 1


def test_run_grows_over_a_wrapped_heading():
    lines = [_bold("Where was the"), _bold("offence?", top=114)]
    assert match_toc_run(lines, 0, "bold", {normalize_heading("Where was the offence?")}) == 2


def test_run_takes_the_shortest_matching_prefix():
    lines = [_bold("Costs"), _bold("and more", top=114)]
    assert match_toc_run(lines, 0, "bold", {"costs", "costsandmore"}) == 1


def test_run_starts_at_the_given_index():
    lines = [_bold("Zero"), _bold("Costs", top=114)]
    assert match_toc_run(lines, 1, "bold", {"costs"}) == 1


def test_run_stops_at_a_line_of_another_style():
    lines = [_bold("Where was the"), _line("offence?", top=114)]
    assert match_toc_run(lines, 0, "bold", {"wherewastheoffence"}) == 0


def test_run_stops_at_a_line_with_another_left_edge():
    lines = [_bold("Where was the"), _bold("offence?", x0=102.0, top=114)]
    assert match_toc_run(lines, 0, "bold", {"wherewastheoffence"}) == 0


def test_run_joins_a_line_within_a_point_of_the_left_edge():
    lines = [_bold("Where was the"), _bold("offence?", x0=100.9, top=114)]
    assert match_toc_run(lines, 0, "bold", {"wherewastheoffence"}) == 2


def test_run_is_at_most_four_lines():
    lines = [_bold(w, top=100 + 14 * i) for i, w in enumerate("abcde")]
    assert match_toc_run(lines, 0, "bold", {"abcd"}) == 4
    assert match_toc_run(lines, 0, "bold", {"abcde"}) == 0


def test_run_with_no_match_is_zero():
    assert match_toc_run([_bold("Nothing")], 0, "bold", {"background"}) == 0


def test_near_match_is_tried_only_on_the_whole_run():
    lines = [_bold("whether they found a reasonable"), _bold("possibility", top=114)]
    entry = heading_words("whether they found that there was a reasonable possibility")
    assert match_toc_run(lines, 0, "bold", set(), [entry]) == 2


def test_near_match_of_one_line_returns_one():
    assert match_toc_run([_bold("a b")], 0, "bold", set(), _words("a x b")) == 1


def test_a_first_line_that_near_matches_alone_does_not_stop_the_run_early():
    lines = [_bold("one two three four"), _bold("five", top=114)]
    entry = ["one", "two", "three", "four", "five"]
    assert match_toc_run(lines, 0, "bold", {"onetwothreefourfive"}, [entry]) == 2


# ── match_toc_row_run ──

def test_row_of_one_line():
    assert match_toc_row_run([_line("Introduction [183]")], 0, {"introduction"}) == 1


def test_row_without_a_pinpoint_is_never_a_row():
    assert match_toc_row_run([_line("Introduction")], 0, {"introduction"}) == 0


def test_row_wrapped_over_three_lines_closes_on_the_pinpoint():
    lines = [_line("What direction should have been"), _line("given on the", top=114),
             _line("purpose? [90]", top=128)]
    key = normalize_heading("What direction should have been given on the purpose?")
    assert match_toc_row_run(lines, 0, {key}) == 3


def test_row_drops_a_dot_leader():
    assert match_toc_row_run([_line("Introduction ..... [4]")], 0, {"introduction"}) == 1
    assert match_toc_row_run([_line("Introduction … … … [4]")], 0, {"introduction"}) == 1


def test_row_keeps_two_dots_in_the_text():
    assert match_toc_row_run([_line("a..b [4]")], 0, {"a..b"}) == 1


def test_row_that_closes_and_does_not_match_is_final():
    lines = [_line("Other [4]"), _line("Introduction [5]", top=114)]
    assert match_toc_row_run(lines, 0, {"othermore", "introduction"}) == 0


def test_row_does_not_grow_past_its_pinpoint_line():
    lines = [_line("Introduction [4]"), _line("more [5]", top=114)]
    assert match_toc_row_run(lines, 0, {"introductionmore"}) == 0


def test_row_pinpoint_on_the_first_line_takes_a_lower_case_tail():
    lines = [_line("the principles of business: the [413]"), _line("principles", top=114)]
    key = normalize_heading("the principles of business: the principles")
    assert match_toc_row_run(lines, 0, {key}) == 2


def test_row_tail_must_start_lower_case():
    lines = [_line("the business [413]"), _line("Principles", top=114)]
    assert match_toc_row_run(lines, 0, {"thebusinessprinciples"}) == 0


def test_row_tail_must_not_carry_its_own_pinpoint():
    lines = [_line("the business [413]"), _line("principles [5]", top=114)]
    assert match_toc_row_run(lines, 0, {"thebusinessprinciples"}) == 0


def test_row_tail_that_does_not_complete_a_match_gives_zero():
    lines = [_line("the business [413]"), _line("other", top=114)]
    assert match_toc_row_run(lines, 0, {"thebusinessprinciples"}) == 0


def test_row_with_a_tail_line_past_the_last_line_is_zero():
    assert match_toc_row_run([_line("the business [413]")], 0, {"thebusinessprinciples"}) == 0


def test_row_is_at_most_four_lines():
    lines = [_line(w, top=100 + 14 * i) for i, w in enumerate(["a", "b", "c", "d", "e [1]"])]
    assert match_toc_row_run(lines, 0, {"abcde"}) == 0


def test_row_of_four_lines_closes():
    lines = [_line(w, top=100 + 14 * i) for i, w in enumerate(["a", "b", "c", "d [1]"])]
    assert match_toc_row_run(lines, 0, {"abcd"}) == 4


def test_row_starts_at_the_given_index():
    lines = [_line("Zero [1]"), _line("Intro [2]", top=114)]
    assert match_toc_row_run(lines, 1, {"intro"}) == 1


def test_run_stops_at_a_line_exactly_one_point_off_the_left_edge():
    lines = [_bold("Where was the"), _bold("offence?", x0=101.0, top=114)]
    assert match_toc_run(lines, 0, "bold", {"wherewastheoffence"}) == 0


def test_run_stops_at_a_line_left_of_the_left_edge():
    lines = [_bold("Where was the", x0=100.0), _bold("offence?", x0=95.0, top=114)]
    assert match_toc_run(lines, 0, "bold", {"wherewastheoffence"}) == 0


def test_run_stops_at_a_line_one_and_a_half_points_off():
    lines = [_bold("Where was the"), _bold("offence?", x0=101.5, top=114)]
    assert match_toc_run(lines, 0, "bold", {"wherewastheoffence"}) == 0


def test_row_tail_with_its_own_pinpoint_is_not_joined_even_when_the_key_would_match():
    lines = [_line("the business [413]"), _line("principles [5]", top=114)]
    assert match_toc_row_run(lines, 0, {normalize_heading("the business principles [5]")}) == 0


def test_row_does_not_grow_past_a_closed_row_even_when_the_longer_key_matches():
    lines = [_line("Introduction [4]"), _line("more [5]", top=114)]
    assert match_toc_row_run(lines, 0, {normalize_heading("Introduction [4] more")}) == 0
