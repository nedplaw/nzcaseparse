from nzcaseparse.layout import group_lines
from nzcaseparse.metadata.reasons_header import read_named_header
from tests.factories import make_doc, word


def _lines(*texts, x0=100.0):
    elements = [word(text, x0, 100.0 + 30.0 * i, width=len(text) * 6) for i, text in enumerate(texts)]
    return group_lines(make_doc({1: elements}).page_elements(1))


def test_a_judge_list_is_a_header_with_no_annotation_or_writer():
    header = read_named_header(_lines("GLAZEBROOK J"), 0)
    assert header.judges == ["GLAZEBROOK J"]
    assert header.annotation is None and header.inline_given_by == [] and header.wrap_line is None


def test_a_line_that_is_not_a_list_is_not_a_header():
    assert read_named_header(_lines("Some prose here"), 0) is None


def test_a_lower_case_annotation_is_kept_and_stripped_from_the_list():
    header = read_named_header(_lines("PETERS J (dissenting)"), 0)
    assert header.judges == ["PETERS J"] and header.annotation == "dissenting"


def test_an_annotation_may_hold_spaces_and_commas():
    assert read_named_header(_lines("PETERS J (in part, dissenting)"), 0).annotation == "in part, dissenting"


def test_an_annotation_after_something_that_is_not_a_list_is_nothing():
    assert read_named_header(_lines("Some prose (dissenting)"), 0) is None


def test_an_upper_case_bracket_is_not_an_annotation():
    assert read_named_header(_lines("PETERS J (DISSENTING)"), 0) is None


def test_an_inline_writer_in_one_line_gives_the_writer():
    header = read_named_header(_lines("TIPPING AND McGRATH JJ (DELIVERED BY TIPPING J)"), 0)
    assert header.judges == ["TIPPING", "McGRATH JJ"]
    assert header.inline_given_by == ["TIPPING J"] and header.wrap_line is None


def test_given_by_is_also_an_inline_writer_in_any_case():
    header = read_named_header(_lines("ELIAS CJ (given by ELIAS CJ)"), 0)
    assert header.inline_given_by == ["ELIAS CJ"]


def test_an_open_inline_writer_closes_on_the_next_line():
    lines = _lines("TIPPING AND McGRATH JJ (DELIVERED BY WILLIAM", "YOUNG J)")
    header = read_named_header(lines, 0)
    assert header.inline_given_by == ["WILLIAM YOUNG J"]
    assert header.wrap_line is lines[1]


def test_an_open_inline_writer_nothing_closes_is_not_a_header():
    assert read_named_header(_lines("TIPPING J (DELIVERED BY TIPPING J"), 0) is None
    assert read_named_header(_lines("TIPPING J (DELIVERED BY TIPPING J", "more text"), 0) is None


def test_an_inline_writer_after_something_that_is_not_a_list_is_nothing():
    assert read_named_header(_lines("Some prose (DELIVERED BY TIPPING J)"), 0) is None


def test_a_list_wrapped_before_its_suffix_is_joined():
    lines = _lines("WINKELMANN CJ, WILLIAM YOUNG, O'REGAN AND ELLEN FRANCE", "JJ")
    header = read_named_header(lines, 0)
    assert header.judges == ["WINKELMANN CJ", "WILLIAM YOUNG", "O'REGAN", "ELLEN FRANCE JJ"]
    assert header.wrap_line is lines[1]


def test_a_list_wrapped_after_a_comma_or_and_is_joined():
    for first in ("WINKELMANN CJ, GLAZEBROOK,", "GLAZEBROOK AND", "GLAZEBROOK and"):
        header = read_named_header(_lines(first, "O'REGAN JJ"), 0)
        assert header is not None and header.wrap_line is not None, first


def test_two_unrelated_lines_are_not_joined():
    assert read_named_header(_lines("WINKELMANN,", "Some prose"), 0) is None
    assert read_named_header(_lines("WINKELMANN CJ", "O'REGAN JJ"), 0).wrap_line is None


def test_a_wrapped_list_needs_a_following_line():
    assert read_named_header(_lines("WINKELMANN,"), 0) is None



def test_an_annotation_must_open_in_lower_case():
    assert read_named_header(_lines("PETERS J (Dissenting)"), 0) is None
