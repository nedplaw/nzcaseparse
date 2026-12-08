import pytest

from nzcaseparse.metadata.judges import join_court_lines, split_judges


@pytest.mark.parametrize("raw, judges", [
    ("Elias CJ, Tipping J", ["Elias CJ", "Tipping J"]),
    ("O'Regan, Ellen France and Williams JJ", ["O'Regan", "Ellen France", "Williams JJ"]),
    ("Elias CJ, William Young, and Ellen France JJ", ["Elias CJ", "William Young", "Ellen France JJ"]),
    ("Elias CJ and Tipping J", ["Elias CJ", "Tipping J"]),
    ("  Elias CJ.  ", ["Elias CJ"]),
    ("Elias CJ, , Tipping J", ["Elias CJ", "Tipping J"]),
    ("", []),
])
def test_split_judges(raw, judges):
    assert split_judges(raw) == judges


def test_a_name_containing_and_inside_a_word_is_not_split():
    assert split_judges("Sandford J") == ["Sandford J"]


@pytest.mark.parametrize("values, joined", [
    (["Elias CJ", "Tipping J"], "Elias CJ, Tipping J"),
    (["Elias CJ", "Tipping J", "McGrath J"], "Elias CJ, Tipping J, McGrath J"),
    (["Elias CJ, William", "Young J"], "Elias CJ, William Young J"),
    (["Elias CJ and", "Tipping J"], "Elias CJ and Tipping J"),
    (["Elias CJ", "", "  ", "Tipping J"], "Elias CJ, Tipping J"),
    (["Winkelmann CJ", "Glazebrook J"], "Winkelmann CJ, Glazebrook J"),
    (["O'Regan and Ellen France JJ", "Williams J"], "O'Regan and Ellen France JJ, Williams J"),
    (["Randerson P", "Ellis J"], "Randerson P, Ellis J"),
    ([], ""),
])
def test_join_court_lines(values, joined):
    assert join_court_lines(values) == joined


def test_a_line_ending_in_a_letter_j_inside_a_word_does_not_close_a_judge():
    assert join_court_lines(["Mr Raj", "Singh"]) == "Mr Raj Singh"


def test_a_line_ending_in_p_as_part_of_a_word_does_not_close_a_judge():
    assert join_court_lines(["Mr Sharp", "Jones"]) == "Mr Sharp Jones"


def test_a_word_that_ends_in_a_capital_p_or_j_is_not_a_judge_suffix():
    assert join_court_lines(["Mr RAJ", "Singh"]) == "Mr RAJ Singh"
    assert join_court_lines(["KEEP", "Smith"]) == "KEEP Smith"


def test_a_space_before_a_comma_does_not_stay_on_the_judge_before_it():
    assert split_judges("Elias CJ , Tipping J") == ["Elias CJ", "Tipping J"]
