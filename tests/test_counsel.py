import pytest

from nzcaseparse.layout import Line
from nzcaseparse.metadata.counsel import counsel_wrap_geometry, merge_wrapped_counsel_lines, set_counsel
from nzcaseparse.metadata.label_blocks import LabelBlock, LabelScan
from nzcaseparse.metadata.model import Metadata
from tests.factories import word

RIGHT_EDGE = 540.0


def _line(text, x0=113.0, top=100.0, width=None, page=1):
    return Line(page=page, elements=[word(text, x0, top, width=width if width is not None else len(text) * 6, page=page)])


def _counsel(*texts, widths=None):
    lines = [_line(t, top=100.0 + 14 * i, width=(widths[i] if widths else None)) for i, t in enumerate(texts)]
    return LabelBlock(values=list(texts), lines=lines)


def _set(block, front_lines=None):
    md = Metadata()
    blocks = {"counsel": block} if block is not None else {}
    set_counsel(md, LabelScan(blocks=blocks), front_lines if front_lines is not None else [_line("edge", x0=120.0, width=RIGHT_EDGE - 120.0)])
    return md


# -- set_counsel -----------------------------------------------------------------

def test_with_no_counsel_block_the_field_is_unverified():
    assert _set(None).unverified == ["counsel"]


def test_each_counsel_line_is_one_entry():
    md = _set(_counsel("A B Smith for the Appellant", "C D Jones for the Respondent"))
    assert md.fields["counsel"].value == ["A B Smith for the Appellant", "C D Jones for the Respondent"]


def test_counsel_is_boxed_over_the_blocks_lines():
    block = _counsel("A B Smith for the Appellant", "C D Jones for the Respondent")
    md = _set(block)
    assert md.fields["counsel"].bbox == (min(l.bbox[0] for l in block.lines), block.lines[0].bbox[1],
                                         max(l.bbox[2] for l in block.lines), block.lines[-1].bbox[3])


def test_blank_values_are_dropped():
    md = _set(_counsel("A B Smith for the Appellant", "", "C D Jones for the Respondent"))
    assert md.fields["counsel"].value == ["A B Smith for the Appellant", "C D Jones for the Respondent"]


def test_a_line_that_stopped_short_of_the_right_edge_is_not_a_wrap():
    block = _counsel("A B Smith", "Wellington Trust Limited")
    md = _set(block)
    assert len(md.fields["counsel"].value) == 2


def test_a_line_that_filled_the_column_has_the_next_line_joined_to_it():
    first = _line("M J Smith Holdings", x0=113.0, width=RIGHT_EDGE - 113.0)
    second = _line("Zealand Limited", top=114.0)
    block = LabelBlock(values=["M J Smith Holdings", "Zealand Limited"], lines=[first, second])
    md = _set(block, [first, second])
    assert md.fields["counsel"].value == ["M J Smith Holdings Zealand Limited"]


# -- counsel_wrap_geometry --------------------------------------------------------

def test_geometry_is_false_for_the_first_value():
    lines = [_line("A", width=100.0), _line("B", top=114.0)]
    assert counsel_wrap_geometry(["A", "B"], lines, right_edge=RIGHT_EDGE)[0] is False


def test_geometry_needs_one_line_per_value():
    assert counsel_wrap_geometry(["A", "B"], [_line("A")], right_edge=RIGHT_EDGE) == [False, False]


def test_geometry_is_true_when_the_next_first_word_would_not_have_fitted():
    previous = _line("long line", width=RIGHT_EDGE - 113.0)
    following = _line("Limited", top=114.0)
    assert counsel_wrap_geometry(["long line", "Limited"], [previous, following], right_edge=RIGHT_EDGE) == [False, True]


def test_geometry_is_false_when_the_next_first_word_would_have_fitted():
    previous = _line("short", width=100.0)
    following = _line("Limited", top=114.0)
    assert counsel_wrap_geometry(["short", "Limited"], [previous, following], right_edge=RIGHT_EDGE) == [False, False]


def test_geometry_allows_one_point_of_slack():
    # previous ends at cap - 3 - word width + 1: just inside the slack
    following = _line("Limited", top=114.0, width=42.0)
    previous = _line("x", width=(RIGHT_EDGE - 3.0 - 42.0 + 1.0) - 113.0)
    assert counsel_wrap_geometry(["x", "Limited"], [previous, following], right_edge=RIGHT_EDGE)[1] is False
    previous = _line("x", width=(RIGHT_EDGE - 3.0 - 42.0 + 1.5) - 113.0)
    assert counsel_wrap_geometry(["x", "Limited"], [previous, following], right_edge=RIGHT_EDGE)[1] is True


def test_geometry_uses_only_the_first_words_share_of_the_first_span():
    previous = _line("x", width=RIGHT_EDGE - 113.0 - 20.0)
    following = _line("Ab Cdefghijklmnopqrstuvwxyz", top=114.0, width=270.0)
    # first word "Ab" is 2 of 27 characters of a 270pt span: 20pt, so it fits with the 3pt gap? 520-... see below
    assert counsel_wrap_geometry(["x", "Ab Cdefghijklmnopqrstuvwxyz"], [previous, following], right_edge=RIGHT_EDGE)[1] is True


def test_geometry_is_false_for_an_empty_value():
    previous = _line("x", width=RIGHT_EDGE - 113.0)
    assert counsel_wrap_geometry(["x", ""], [previous, _line("", top=114.0)], right_edge=RIGHT_EDGE)[1] is False


def test_geometry_is_false_for_a_line_with_no_text():
    previous = _line("x", width=RIGHT_EDGE - 113.0)
    blank = Line(page=1, elements=[word("  ", 113.0, 114.0, page=1)])
    assert counsel_wrap_geometry(["x", "y"], [previous, blank], right_edge=RIGHT_EDGE)[1] is False


# -- merge_wrapped_counsel_lines --------------------------------------------------

@pytest.mark.parametrize("values, merged", [
    # a line ending in a dangling word is joined to the next
    (["A B Smith for", "the Appellant"], ["A B Smith for the Appellant"]),
    (["A B Smith for the Appellant and", "C D Jones for the Respondent"],
     ["A B Smith for the Appellant and C D Jones for the Respondent"]),
    (["A B Smith as", "Counsel Assisting"], ["A B Smith as Counsel Assisting"]),
    (["A B Smith for the Appellant in", "CA692/2020"], ["A B Smith for the Appellant in CA692/2020"]),
    (["A B Smith for First", "Respondent"], ["A B Smith for First Respondent"]),
    (["A B Smith for the Interested", "Party"], ["A B Smith for the Interested Party"]),
    (["A B Smith for on behalf", "of X"], ["A B Smith for on behalf of X"]),
    (["A B Smith on behalf of the", "Trust"], ["A B Smith on behalf of the Trust"]),
    (["A B Smith for a.", "Trust"], ["A B Smith for a. Trust"]),
    (["A B Smith for the Crown with", "leave"], ["A B Smith for the Crown with leave"]),
    (["A B Smith to", "assist"], ["A B Smith to assist"]),
    (["A B Smith by", "leave"], ["A B Smith by leave"]),
    (["A B Smith for the Second and Third", "Respondents"], ["A B Smith for the Second and Third Respondents"]),
    # a line that ends in a complete word is not
    (["A B Smith for the Appellant", "C D Jones for the Respondent"],
     ["A B Smith for the Appellant", "C D Jones for the Respondent"]),
    (["A B Smith for the Fandango", "C D Jones for the Respondent"],
     ["A B Smith for the Fandango", "C D Jones for the Respondent"]),
])
def test_dangling_words_join_a_line_to_the_next(values, merged):
    assert merge_wrapped_counsel_lines(values) == merged


def test_a_dangling_word_must_be_a_whole_word():
    assert merge_wrapped_counsel_lines(["A B Smith for Fortune", "C D Jones"]) == ["A B Smith for Fortune", "C D Jones"]
    assert merge_wrapped_counsel_lines(["A B Smith for Nan", "C D Jones"]) == ["A B Smith for Nan", "C D Jones"]


def test_a_hyphen_ending_a_line_joins_with_no_space():
    assert merge_wrapped_counsel_lines(["A B Smith for Irwin-", "Easthope"]) == ["A B Smith for Irwin-Easthope"]


def test_a_hyphen_after_a_space_is_not_a_mid_word_wrap():
    assert merge_wrapped_counsel_lines(["A B Smith -", "Easthope"]) == ["A B Smith -", "Easthope"]


def test_a_hyphen_wrap_is_joined_even_when_the_next_line_would_look_like_an_entry():
    assert merge_wrapped_counsel_lines(["X for Irwin-", "C D Jones for Y"]) == ["X for Irwin-C D Jones for Y"]


def test_a_bracket_left_open_joins_the_next_line():
    assert merge_wrapped_counsel_lines(["A B Smith for X (with leave, having been", "advised)"]) == \
        ["A B Smith for X (with leave, having been advised)"]


def test_a_closed_bracket_does_not_join():
    assert merge_wrapped_counsel_lines(["A B Smith for X (with leave)", "C D Jones for Y"]) == \
        ["A B Smith for X (with leave)", "C D Jones for Y"]


def test_a_line_that_itself_opens_with_a_bracket_is_not_an_open_bracket_wrap():
    assert merge_wrapped_counsel_lines(["(13 November", "2019)"]) == ["(13 November", "2019)"]


def test_a_file_reference_continuation_joins_the_line_above():
    assert merge_wrapped_counsel_lines(["A B Smith for Appellant", "in CA27/2019"]) == \
        ["A B Smith for Appellant in CA27/2019"]
    assert merge_wrapped_counsel_lines(["A B Smith for Appellant", "in SC 27/2019"]) == \
        ["A B Smith for Appellant in SC 27/2019"]


def test_a_file_reference_needs_a_court_prefix_and_year():
    assert merge_wrapped_counsel_lines(["A B Smith", "in 27/2019"]) == \
        ["A B Smith", "in 27/2019"]
    assert merge_wrapped_counsel_lines(["A B Smith", "in CA27"]) == \
        ["A B Smith", "in CA27"]


def test_a_bracketed_high_court_file_number_joins_the_line_above():
    assert merge_wrapped_counsel_lines(["A B Smith for Tukoko", "(CIV-2017-485-267)"]) == \
        ["A B Smith for Tukoko (CIV-2017-485-267)"]
    assert merge_wrapped_counsel_lines(["A B Smith for Tukoko", "(CRI 2017-485-267)"]) == \
        ["A B Smith for Tukoko (CRI 2017-485-267)"]


def test_a_line_opening_with_for_joins_the_line_above():
    assert merge_wrapped_counsel_lines(["A B Smith", "for the Appellant"]) == ["A B Smith for the Appellant"]


def test_a_tail_of_a_party_name_joins_when_the_line_above_names_a_party_with_for():
    assert merge_wrapped_counsel_lines(["A B Smith for New Zealand King", "Salmon Company Ltd"]) == \
        ["A B Smith for New Zealand King Salmon Company Ltd"]


def test_a_tail_is_not_joined_when_the_line_above_has_no_for():
    assert merge_wrapped_counsel_lines(["A B Smith", "Salmon Company Ltd"]) == ["A B Smith", "Salmon Company Ltd"]


@pytest.mark.parametrize("value", [
    "C D Jones for the Respondent", "Counsel assisting", "In person", "Amicus Curiae", "Appearing as amicus",
    "E F Brown assisted", "Not represented", "Mr Black as Intervener", "No appearance", "Solicitor for X",
    "Counsel for the Crown", "3 June 2015", "Jones appears in person",
])
def test_a_value_that_is_an_entry_in_its_own_right_is_not_the_tail_of_a_party_name(value):
    assert merge_wrapped_counsel_lines(["A B Smith for Zealand", value]) == ["A B Smith for Zealand", value]


def test_a_value_with_initials_and_a_surname_is_a_new_entry_even_when_the_width_says_wrap():
    assert merge_wrapped_counsel_lines(["A B Smith for X", "G A Muir"], [False, True]) == ["A B Smith for X", "G A Muir"]
    assert merge_wrapped_counsel_lines(["A B Smith for X", "G Muir"], [False, True]) == ["A B Smith for X", "G Muir"]
    assert merge_wrapped_counsel_lines(["A B Smith for X", "G-H Muir"], [False, True]) == ["A B Smith for X", "G-H Muir"]


@pytest.mark.parametrize("value", [
    "Counsel for the Crown", "Solicitors for X", "Solicitor for X", "No appearance", "First Appellant in person",
    "Respondents in person", "Crown counsel", "Second Applicant in person", "applicant in person",
])
def test_a_standalone_entry_is_never_joined_by_width(value):
    assert merge_wrapped_counsel_lines(["A B Smith", value], [False, True]) == ["A B Smith", value]


def test_a_value_the_line_above_ran_into_is_joined_by_width():
    assert merge_wrapped_counsel_lines(["A B Smith Holdings", "Limited"], [False, True]) == \
        ["A B Smith Holdings Limited"]


def test_width_does_not_join_the_first_value_to_anything():
    assert merge_wrapped_counsel_lines(["Limited"], [True]) == ["Limited"]


def test_a_value_is_not_joined_by_width_when_the_flag_is_false():
    assert merge_wrapped_counsel_lines(["A B Smith Holdings", "Limited"], [False, False]) == \
        ["A B Smith Holdings", "Limited"]


def test_width_flags_are_optional():
    assert merge_wrapped_counsel_lines(["A B Smith Holdings", "Limited"]) == \
        ["A B Smith Holdings", "Limited"]


def test_a_chain_of_wraps_is_joined_into_one_entry():
    assert merge_wrapped_counsel_lines(["A B Smith for the", "Second and", "Third Respondents"]) == \
        ["A B Smith for the Second and Third Respondents"]


def test_a_join_is_stripped():
    assert merge_wrapped_counsel_lines(["A B Smith for", " the Appellant "]) == ["A B Smith for  the Appellant"]


def test_an_empty_list_gives_an_empty_list():
    assert merge_wrapped_counsel_lines([]) == []


# -- each rule on its own: the line above has no "for", so only the rule under test can join ----------

@pytest.mark.parametrize("last_word", ["for", "and", "as", "of", "on", "in", "to", "by", "with", "the", "a", "behalf",
                                       "interested", "Second", "Twenty-Second", "FOR", "a.", "the."])
def test_each_dangling_word_joins_the_next_line_by_itself(last_word):
    assert merge_wrapped_counsel_lines([f"A B Smith {last_word}", "Counsel Assisting"]) == \
        [f"A B Smith {last_word} Counsel Assisting"]


@pytest.mark.parametrize("last_word", ["Plato", "Zeppelin", "Brandon", "Hollof", "Bathe", "Sofa", "Ruby", "Sand", "Fork"])
def test_a_word_that_only_ends_like_a_dangling_word_does_not_join(last_word):
    assert merge_wrapped_counsel_lines([f"A B Smith {last_word}", "Counsel Assisting"]) == \
        [f"A B Smith {last_word}", "Counsel Assisting"]


def test_a_hyphen_in_the_middle_of_a_line_is_not_a_wrap():
    assert merge_wrapped_counsel_lines(["A-B Smith", "C Jones"]) == ["A-B Smith", "C Jones"]


def test_a_hyphen_join_is_stripped():
    assert merge_wrapped_counsel_lines(["Irwin-", "Easthope "]) == ["Irwin-Easthope"]


def test_an_open_bracket_joins_by_itself():
    assert merge_wrapped_counsel_lines(["A B Smith (with leave", "advised)"]) == ["A B Smith (with leave advised)"]


def test_more_closing_brackets_than_opening_is_not_a_wrap():
    assert merge_wrapped_counsel_lines(["A B Smith x)", "C Jones"]) == ["A B Smith x)", "C Jones"]


def test_a_line_with_leading_space_before_its_opening_bracket_is_still_not_a_wrap():
    assert merge_wrapped_counsel_lines([" (13 November", "2019)"]) == [" (13 November", "2019)"]


@pytest.mark.parametrize("reference", ["in CA27/2019", "in SC 27/2019", "in SC27/2019", "in CA 27/2019"])
def test_a_file_reference_joins_by_itself(reference):
    assert merge_wrapped_counsel_lines(["A B Smith", reference]) == [f"A B Smith {reference}"]


def test_a_file_reference_must_end_at_the_year():
    assert merge_wrapped_counsel_lines(["A B Smith", "in CA27/20190"]) == ["A B Smith", "in CA27/20190"]


@pytest.mark.parametrize("number", ["(CIV-2017-485-267)", "(CRI-2017-485-267)", "(CIV 2017-485-267)",
                                    "(CIV-2017-48-267)", "(CIV-2017-485-2)"])
def test_a_bracketed_file_number_joins_by_itself(number):
    assert merge_wrapped_counsel_lines(["A B Smith", number]) == [f"A B Smith {number}"]


@pytest.mark.parametrize("number", ["(CIV-2017-4-267)", "(CIV-2017-4850-267)", "(CIV-2017-485-)", "(CIV-17-485-267)"])
def test_a_bracketed_number_of_the_wrong_shape_does_not_join(number):
    assert merge_wrapped_counsel_lines(["A B Smith", number]) == ["A B Smith", number]


def test_a_line_that_only_starts_like_the_word_for_does_not_join():
    assert merge_wrapped_counsel_lines(["A B Smith", "forestry Ltd"]) == ["A B Smith", "forestry Ltd"]


def test_blank_values_stay_out_even_when_nothing_would_join_them():
    assert _set(_counsel("A B Smith", "", "C D Jones")).fields["counsel"].value == ["A B Smith", "C D Jones"]


# -- the entries that a party-name tail is not -------------------------------------

@pytest.mark.parametrize("value", [
    "Appearing alone", "Assisting the Court", "No representation", "Solicitor-General", "Counsel Smith",
    "AMICUS CURIAE", "Not represented", "Amicus Curiae", "Mr Black as Intervener", "In Person",
])
def test_a_value_with_one_of_the_own_entry_words_is_not_a_tail(value):
    assert merge_wrapped_counsel_lines(["A B Smith for Zealand", value]) == ["A B Smith for Zealand", value]


def test_for_inside_another_word_does_not_make_a_value_an_own_entry():
    assert merge_wrapped_counsel_lines(["A B Smith for Zealand", "Comfort Ltd"]) == ["A B Smith for Zealand Comfort Ltd"]


def test_for_inside_another_word_in_the_line_above_does_not_start_a_party_name():
    assert merge_wrapped_counsel_lines(["A B Smith Comfort", "Ltd"]) == ["A B Smith Comfort", "Ltd"]


def test_four_initials_and_a_surname_are_a_new_entry():
    assert merge_wrapped_counsel_lines(["A B Smith for Zealand", "A B C D Muir"], [False, True]) == \
        ["A B Smith for Zealand", "A B C D Muir"]


def test_initials_are_only_looked_for_at_the_start_of_a_value():
    assert merge_wrapped_counsel_lines(["A B Smith for Zealand Holdings", "Mr G A Muir"]) == \
        ["A B Smith for Zealand Holdings Mr G A Muir"]


@pytest.mark.parametrize("value", ["Third Respondent", "Fourth Appellant", "Fifth Applicant", "Sixth Respondents",
                                   "Appellants in person", "Respondents in person", "Applicants in person",
                                   "Crown counsel", "Respondent"])
def test_a_standalone_party_entry_is_never_joined_by_width(value):
    assert merge_wrapped_counsel_lines(["A B Smith", value], [False, True]) == ["A B Smith", value]


def test_a_value_that_only_starts_like_a_party_word_is_joined_by_width():
    assert merge_wrapped_counsel_lines(["A B Smith", "Crownlands Ltd"], [False, True]) == ["A B Smith Crownlands Ltd"]
    assert merge_wrapped_counsel_lines(["A B Smith", "Respondentia Ltd"], [False, True]) == ["A B Smith Respondentia Ltd"]


# -- the geometry in detail ---------------------------------------------------------

def test_geometry_with_more_lines_than_values_claims_nothing():
    previous = _line("x", width=RIGHT_EDGE - 113.0)
    following = _line("Limited", top=114.0)
    assert counsel_wrap_geometry(["x", "Limited"], [previous, following, following], right_edge=RIGHT_EDGE) == [False, False]


def test_geometry_with_an_empty_value_on_a_line_that_has_text_is_false():
    previous = _line("x", width=RIGHT_EDGE - 113.0)
    assert counsel_wrap_geometry(["x", ""], [previous, _line("Limited", top=114.0)], right_edge=RIGHT_EDGE) == [False, False]


def test_geometry_measures_a_word_longer_than_its_span_text_by_the_spans_whole_width():
    previous = _line("x", width=RIGHT_EDGE - 113.0 - 40.0)
    following = _line("Lim", top=114.0, width=18.0)
    assert counsel_wrap_geometry(["x", "Limited"], [previous, following], right_edge=RIGHT_EDGE)[1] is False
    following = _line("Lim", top=114.0, width=40.0)
    assert counsel_wrap_geometry(["x", "Limited"], [previous, following], right_edge=RIGHT_EDGE)[1] is True


def test_geometry_measures_a_short_first_word_by_its_share_of_a_long_span():
    previous = _line("x", width=400.0 - 113.0)
    following = _line("Ab Cdefghijklmnopqrstuvwxyz", top=114.0, width=270.0)
    assert counsel_wrap_geometry(["x", "Ab Cdefghijklmnopqrstuvwxyz"], [previous, following], right_edge=RIGHT_EDGE)[1] is False


def test_geometry_divides_by_the_whole_span_text():
    previous = _line("x", width=RIGHT_EDGE - 113.0 - 8.0)
    following = _line("I", top=114.0, width=6.0)
    assert counsel_wrap_geometry(["x", "I"], [previous, following], right_edge=RIGHT_EDGE)[1] is False
    following = _line("I", top=114.0, width=12.0)
    assert counsel_wrap_geometry(["x", "I"], [previous, following], right_edge=RIGHT_EDGE)[1] is True


def test_geometry_measures_the_first_span_with_text_not_the_last():
    previous = _line("x", width=RIGHT_EDGE - 113.0 - 40.0)
    following = Line(page=1, elements=[word("Ab", 113.0, 114.0, width=6.0), word("Cdefghijkl", 130.0, 114.0, width=200.0)])
    assert counsel_wrap_geometry(["x", "Ab Cdefghijkl"], [previous, following], right_edge=RIGHT_EDGE)[1] is False


# -- the right edge: the right-most end of any front-matter line --------------------------------

def _edge_case(*front):
    previous = _line("M J Smith Holdings", x0=113.0, width=536.0 - 113.0)
    following = _line("Zealand", top=114.0, width=4.0)
    block = LabelBlock(values=["M J Smith Holdings", "Zealand"], lines=[previous, following])
    return _set(block, [previous, following, *front]).fields["counsel"].value


def test_a_front_matter_line_further_right_than_the_counsel_lines_sets_the_edge():
    far = _line("far", x0=120.0, top=300.0, width=560.0 - 120.0)
    assert _edge_case(far) == ["M J Smith Holdings", "Zealand"]


def test_with_no_line_further_right_the_counsel_lines_themselves_set_the_edge():
    assert _edge_case() == ["M J Smith Holdings Zealand"]


def test_with_no_front_matter_lines_every_line_counts_as_filled():
    block = LabelBlock(values=["A B Smith", "Wellington"], lines=[_line("A B Smith"), _line("Wellington", top=114.0)])
    assert _set(block, []).fields["counsel"].value == ["A B Smith Wellington"]
