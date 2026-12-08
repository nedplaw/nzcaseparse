from nzcaseparse.metadata.judge_list_line import split_judge_list_line


def test_a_single_judge_is_a_list_of_one():
    assert split_judge_list_line("GLAZEBROOK J") == ["GLAZEBROOK J"]


def test_names_are_split_on_commas_and_and():
    assert split_judge_list_line("WINKELMANN CJ, ELLEN FRANCE AND WILLIAMS JJ") == [
        "WINKELMANN CJ", "ELLEN FRANCE", "WILLIAMS JJ"]


def test_only_the_last_name_needs_a_judge_suffix():
    assert split_judge_list_line("ELLEN FRANCE AND WILLIAMS JJ") is not None
    assert split_judge_list_line("ELLEN FRANCE J AND WILLIAMS") is None


def test_every_judge_suffix_is_accepted():
    for suffix in ("CJ", "JJ", "J", "P"):
        assert split_judge_list_line(f"SMITH {suffix}") == [f"SMITH {suffix}"], suffix


def test_a_suffix_must_be_a_whole_word():
    assert split_judge_list_line("SMITH XJ") is None


def test_surrounding_whitespace_is_ignored():
    assert split_judge_list_line("  GLAZEBROOK J  ") == ["GLAZEBROOK J"]


def test_a_blank_line_is_not_a_list():
    assert split_judge_list_line("") is None
    assert split_judge_list_line("   ") is None


def test_lower_case_text_is_not_a_list():
    assert split_judge_list_line("Glazebrook J") is None
    assert split_judge_list_line("The judge said so J") is None


def test_mc_and_mac_names_glued_to_capitals_are_allowed():
    assert split_judge_list_line("McGRATH J") == ["McGRATH J"]
    assert split_judge_list_line("ELIAS CJ, MacKENZIE J") == ["ELIAS CJ", "MacKENZIE J"]


def test_mc_in_the_middle_of_a_word_is_not_allowed():
    assert split_judge_list_line("SMcITH J") is None


def test_mc_must_follow_a_space_or_comma_and_a_capital():
    assert split_judge_list_line("ELIAS CJ, Mcgrath J") is None
    assert split_judge_list_line("ELIAS CJ,McGRATH J") == ["ELIAS CJ", "McGRATH J"]


def test_the_lower_case_conjunction_is_allowed_between_names():
    assert split_judge_list_line("ELIAS CJ, BLANCHARD and McGRATH JJ") == ["ELIAS CJ", "BLANCHARD", "McGRATH JJ"]


def test_a_lower_case_and_inside_a_word_is_not_allowed():
    assert split_judge_list_line("BRANDON J") == ["BRANDON J"]
    assert split_judge_list_line("ELIAS CJ, BLANCHANDARD J") == ["ELIAS CJ", "BLANCHANDARD J"]
    assert split_judge_list_line("SMITHand JONES J") is None


def test_apostrophes_hyphens_and_accented_capitals_are_allowed():
    assert split_judge_list_line("O'REGAN J") == ["O'REGAN J"]
    assert split_judge_list_line("O’REGAN J") == ["O’REGAN J"]
    assert split_judge_list_line("GRAHAM-SMITH J") == ["GRAHAM-SMITH J"]
    assert split_judge_list_line("KÓS J") == ["KÓS J"]
    assert split_judge_list_line("ĀRAIHI P") == ["ĀRAIHI P"]


def test_digits_and_other_punctuation_are_not_allowed():
    assert split_judge_list_line("SMITH J 2") is None
    assert split_judge_list_line("SMITH J.") is None
    assert split_judge_list_line("SMITH (J)") is None


def test_a_party_keyword_line_is_not_a_list():
    for line in ("BETWEEN P", "AND P", "APPLICANT P", "APPELLANTS P", "RESPONDENT P", "PLAINTIFFS P", "DEFENDANT P"):
        assert split_judge_list_line(line) is None, line


def test_a_name_that_only_starts_like_a_party_keyword_is_a_list():
    assert split_judge_list_line("ANDREWS J") == ["ANDREWS J"]
    assert split_judge_list_line("BETWEENS J") == ["BETWEENS J"]


def test_a_line_of_separators_alone_is_not_a_list():
    assert split_judge_list_line(",") is None
    assert split_judge_list_line("A , J") == ["A", "J"]


def test_a_court_line_and_a_banner_are_not_lists():
    assert split_judge_list_line("IN THE SUPREME COURT OF NEW ZEALAND") is None
    assert split_judge_list_line("JUDGMENT OF THE COURT") is None


# gaps found by mutation


def test_a_line_may_open_with_mac_and_mc():
    assert split_judge_list_line("MacKENZIE J") == ["MacKENZIE J"]
    assert split_judge_list_line("McGRATH J") == ["McGRATH J"]


def test_mac_may_follow_a_comma_with_no_space():
    assert split_judge_list_line("ELIAS CJ,MacKENZIE J") == ["ELIAS CJ", "MacKENZIE J"]


def test_a_lower_case_and_must_have_a_space_after_it():
    assert split_judge_list_line("ELIAS CJ, SMITH andJONES J") is None


def test_both_singular_and_plural_party_keywords_are_rejected():
    for word in ("APPLICANT", "APPLICANTS", "APPELLANT", "APPELLANTS", "RESPONDENT", "RESPONDENTS",
                 "PLAINTIFF", "PLAINTIFFS", "DEFENDANT", "DEFENDANTS"):
        assert split_judge_list_line(f"{word} P") is None, word


def test_an_empty_name_between_two_commas_is_dropped():
    assert split_judge_list_line("ELIAS CJ,, SMITH J") == ["ELIAS CJ", "SMITH J"]


def test_each_accented_capital_is_allowed_at_the_start_and_inside_a_name():
    for letter in "ÁÉÍÓÚĀĒĪŌŪ":
        assert split_judge_list_line(f"{letter}X J") == [f"{letter}X J"], letter
        assert split_judge_list_line(f"X{letter} J") == [f"X{letter} J"], letter
