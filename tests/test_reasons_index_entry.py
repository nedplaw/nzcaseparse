import pytest

from nzcaseparse.metadata.reasons_index_entry import match_reasons_index_entry as match


def test_a_judge_and_a_paragraph_bracket_is_an_entry():
    assert match("Glazebrook J [183]") == (["Glazebrook J"], "183")


def test_several_judges_are_split_on_commas_and_and():
    assert match("Winkelmann CJ, Ellen France and Williams JJ [1]") == (
        ["Winkelmann CJ", "Ellen France", "Williams JJ"], "1")


def test_and_is_split_on_in_any_case():
    assert match("Ellen France AND Williams JJ [1]") == (["Ellen France", "Williams JJ"], "1")


def test_a_comma_with_no_space_after_it_still_splits():
    assert match("Elias CJ,Glazebrook J [1]")[0] == ["Elias CJ", "Glazebrook J"]


@pytest.mark.parametrize("last", ["J", "JJ", "CJ", "P"])
def test_each_judge_suffix_is_accepted(last):
    assert match(f"Smith {last} [3]") == ([f"Smith {last}"], "3")


def test_a_row_whose_last_name_has_no_suffix_is_not_an_entry():
    assert match("Introduction [1]") is None
    assert match("Smith C [3]") is None


def test_a_lower_case_suffix_is_not_a_suffix():
    assert match("Smith j [1]") is None


def test_only_the_last_name_needs_the_suffix():
    assert match("Smith, Jones J [2]") == (["Smith", "Jones J"], "2")


def test_a_row_with_no_paragraph_bracket_is_not_an_entry():
    assert match("Glazebrook J") is None


def test_a_paragraph_number_of_four_digits_is_accepted_and_five_is_not():
    assert match("Glazebrook J [1234]")[1] == "1234"
    assert match("Glazebrook J [12345]") is None


def test_a_range_gives_the_first_paragraph():
    assert match("Glazebrook J [1]-[64]") == (["Glazebrook J"], "1")


def test_a_range_may_use_an_en_dash_with_spaces():
    assert match("Glazebrook J [1] – [64]") == (["Glazebrook J"], "1")


def test_a_row_with_no_name_is_not_an_entry():
    assert match("[1]") is None
    assert match("   [1]") is None


def test_a_row_of_only_commas_is_not_an_entry():
    assert match(", [1]") is None


def test_space_around_the_row_is_ignored():
    assert match("   Glazebrook J [183]   ") == (["Glazebrook J"], "183")


def test_a_dot_leader_before_the_bracket_is_dropped():
    assert match("Glazebrook J ........ [183]") == (["Glazebrook J"], "183")
    assert match("Glazebrook J …… [183]") == (["Glazebrook J"], "183")


def test_a_single_dot_is_not_a_leader():
    assert match("Glazebrook J. [183]") is None


@pytest.mark.parametrize("row", ["Summary of Reasons [1]", "summary of reasons [1]", "Appendix [87]"])
def test_a_summary_of_reasons_or_appendix_row_is_an_entry_with_no_suffix(row):
    assert match(row) == ([row.rsplit(" [", 1)[0]], row.rsplit("[", 1)[1][:-1])


def test_a_summary_row_must_be_the_whole_name():
    assert match("Summary of Reasons and more [1]") is None


def test_a_trailing_parenthetical_after_the_suffix_is_kept_but_not_tested():
    assert match("Blanchard and Tipping JJ (dissenting) [55]") == (["Blanchard", "Tipping JJ (dissenting)"], "55")


def test_a_parenthetical_with_no_suffix_before_it_is_not_an_entry():
    assert match("Smith (dissenting) [1]") is None


def test_a_last_name_that_is_only_a_parenthetical_is_not_an_entry():
    assert match("Smith J, (dissenting) [1]") is None


def test_only_the_last_bracket_is_the_paragraph_and_an_earlier_one_stays_in_the_name():
    assert match("[1] Smith J [2]") == (["[1] Smith J"], "2")


def test_the_empty_text_is_not_an_entry():
    assert match("") is None


def test_and_inside_a_name_is_not_a_separator():
    assert match("Sandra Ellis J [1]") == (["Sandra Ellis J"], "1")


def test_two_parentheticals_leave_a_parenthetical_as_the_last_word_so_it_is_not_an_entry():
    assert match("Smith J (a) (b) [1]") is None


def test_a_trailing_comma_or_a_doubled_one_leaves_no_empty_judge():
    assert match("Smith J, [1]") == (["Smith J"], "1")
    assert match("Smith J,, [1]") == (["Smith J"], "1")


def test_a_dot_leader_after_a_summary_row_is_dropped_before_it_is_matched():
    assert match("Appendix .... [87]") == (["Appendix"], "87")

