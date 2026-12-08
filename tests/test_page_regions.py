from nzcaseparse.page_regions import split_page_regions
from tests.factories import APPARATUS, BODY, word

CEILING = 11.0  # between APPARATUS (10) and BODY (12)


def _w(text, top, size=BODY, x0=113.0, **kw):
    return word(text, x0, top, size=size, width=len(text) * 6, **kw)


def _split(elements, rule_top=None):
    leading, body, trailing = split_page_regions(elements, CEILING, rule_top)
    return [ln.text for ln in leading], [ln.text for ln in body], [ln.text for ln in trailing]


def test_a_page_of_body_lines_is_all_body():
    assert _split([_w("one", 100), _w("two", 120)]) == ([], ["one", "two"], [])


def test_apparatus_sized_lines_at_the_foot_are_trailing():
    assert _split([_w("body", 100), _w("note", 700, APPARATUS)]) == ([], ["body"], ["note"])


def test_apparatus_sized_lines_at_the_top_are_leading():
    assert _split([_w("quote", 60, APPARATUS), _w("body", 100)]) == (["quote"], ["body"], [])


def test_a_line_exactly_at_the_ceiling_is_not_body():
    assert _split([_w("body", 100), _w("edge", 700, CEILING)]) == ([], ["body"], ["edge"])


def test_a_line_just_over_the_ceiling_is_body():
    assert _split([_w("body", 100), _w("over", 700, CEILING + 0.1)]) == ([], ["body", "over"], [])


def test_small_lines_in_the_middle_stay_in_the_body():
    assert _split([_w("a", 100), _w("small", 120, APPARATUS), _w("b", 140)]) == ([], ["a", "small", "b"], [])


def test_a_page_of_only_apparatus_lines_is_all_trailing():
    assert _split([_w("x", 100, APPARATUS), _w("y", 120, APPARATUS)]) == ([], [], ["x", "y"])


def test_an_empty_page_gives_three_empty_regions():
    assert _split([]) == ([], [], [])


def test_a_closing_full_stop_at_body_size_does_not_make_a_footnote_line_body():
    note = [_w("1 Some note", 700, APPARATUS), _w(".", 700 + 0.0, BODY, x0=300.0)]
    assert _split([_w("body", 100)] + note) == ([], ["body"], ["1 Some note ."])


def test_a_line_with_no_word_at_all_is_judged_by_all_its_spans():
    assert _split([_w("body", 100), _w("...", 700, BODY)]) == ([], ["body", "..."], [])


def test_a_footnote_rule_pulls_the_trailing_region_up_to_it():
    elements = [_w("body", 100), _w("small body", 300, APPARATUS), _w("note", 700, APPARATUS)]
    assert _split(elements, rule_top=300.0) == ([], ["body"], ["small body", "note"])


def test_without_a_rule_the_same_small_line_stays_in_the_body_when_a_body_line_follows():
    elements = [_w("body", 100), _w("small", 300, APPARATUS), _w("after", 400), _w("note", 700, APPARATUS)]
    assert _split(elements) == ([], ["body", "small", "after"], ["note"])


def test_a_rule_below_the_footnotes_pushes_the_boundary_down_to_it():
    elements = [_w("body", 100), _w("note", 500, APPARATUS), _w("note2", 520, APPARATUS)]
    assert _split(elements, rule_top=600.0) == ([], ["body", "note", "note2"], [])


def test_a_line_one_point_above_the_rule_counts_as_under_it():
    elements = [_w("body", 100), _w("note", 299.5, APPARATUS)]
    assert _split(elements, rule_top=300.0) == ([], ["body"], ["note"])


def test_a_line_more_than_a_point_above_the_rule_does_not():
    elements = [_w("body", 100), _w("high", 298.0, BODY), _w("note", 320, APPARATUS)]
    assert _split(elements, rule_top=300.0) == ([], ["body", "high"], ["note"])


def test_everything_under_the_rule_is_trailing_once_its_first_line_is_apparatus_sized():
    elements = [_w("body", 100), _w("note", 310, APPARATUS), _w("big continuation", 330, BODY)]
    assert _split(elements, rule_top=300.0) == ([], ["body"], ["note", "big continuation"])


def test_the_first_line_under_the_rule_at_body_size_leaves_the_walk_as_it_was():
    elements = [_w("body", 100), _w("big", 310, BODY), _w("note", 330, APPARATUS)]
    assert _split(elements, rule_top=300.0) == ([], ["body", "big"], ["note"])


def test_a_rule_never_moves_the_boundary_up():
    elements = [_w("body", 100), _w("note", 500, APPARATUS)]
    assert _split(elements, rule_top=200.0) == ([], ["body"], ["note"])


def test_an_apparatus_line_two_points_above_the_rule_is_not_under_it():
    elements = [_w("body", 100), _w("high", 298.0, APPARATUS), _w("note", 320, APPARATUS)]
    assert _split(elements, rule_top=300.0) == ([], ["body", "high"], ["note"])


def test_a_line_exactly_one_point_above_the_rule_is_under_it():
    elements = [_w("body", 100), _w("edge", 299.0, APPARATUS), _w("note", 320, APPARATUS)]
    assert _split(elements, rule_top=300.0) == ([], ["body"], ["edge", "note"])


def test_a_line_is_judged_by_its_largest_word_so_a_small_marker_does_not_make_body_text_apparatus():
    line = [_w("Some body text", 700, BODY), _w("1", 700, APPARATUS - 3, x0=300.0)]
    assert _split([_w("body", 100)] + line) == ([], ["body", "Some body text 1"], [])


def test_a_digit_counts_as_a_word_character():
    note = [_w("12", 700, APPARATUS), _w(".", 700, BODY, x0=300.0)]
    assert _split([_w("body", 100)] + note) == ([], ["body"], ["12 ."])
