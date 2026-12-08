from nzcaseparse.paragraphs.records import MemberLine, Paragraph
from nzcaseparse.paragraphs.trailing_heading import match_toc_run_backward, split_trailing_heading
from tests.factories import word

MARGIN = 100.0
H = 12.0  # member height; prose pitch is 14 (gap above a line = 2)
ENTRIES = {"thefirstelement", "foundationsof", "(a)thedeedsdistinguished", "heading"}


def _member(text, top, x0=MARGIN, page=1, **style):
    return MemberLine(page=page, text=text, bbox=(x0, top, x0 + 300.0, top + H), char_start=0, size=12.0,
                      elements=[word(text, x0, top, width=300.0, page=page, **style)])


def _paragraph(*members):
    paragraph = Paragraph(number="5", pages=[], boxes=[], text="")
    paragraph.members.extend(members)
    return paragraph


def _prose(count=3, top=100.0, page=1):
    return [_member(f"prose {i}", top + 14 * i, page=page) for i in range(count)]


def _split(paragraph, entries=ENTRIES, margin=MARGIN):
    return split_trailing_heading(paragraph, "6", entries, margin)


# ── match_toc_run_backward ──

def test_a_single_trailing_line_matching_an_entry_is_a_run_of_one():
    members = _prose() + [_member("The first element", 200)]
    assert match_toc_run_backward(members, len(members), ENTRIES) == 1


def test_a_wrapped_heading_is_matched_over_its_lines():
    members = _prose() + [_member("Foundations", 200), _member("of", 212)]
    assert match_toc_run_backward(members, len(members), ENTRIES) == 2


def test_the_shortest_matching_run_wins():
    entries = {"heading", "prose2heading"}
    members = _prose() + [_member("heading", 200)]
    assert match_toc_run_backward(members, len(members), entries) == 1


def test_no_match_gives_zero():
    members = _prose()
    assert match_toc_run_backward(members, len(members), ENTRIES) == 0


def test_the_run_is_limited_to_four_lines():
    entries = {"abcde"}
    members = [_member(c, 100 + 12 * i) for i, c in enumerate("abcde")]
    assert match_toc_run_backward(members, 5, entries) == 0
    assert match_toc_run_backward(members, 5, {"bcde"}) == 4


def test_the_run_cannot_reach_before_the_first_member():
    members = [_member("a", 100), _member("b", 112)]
    assert match_toc_run_backward(members, 2, {"xab"}) == 0


def test_the_end_is_exclusive():
    members = [_member("heading", 100), _member("prose", 112)]
    assert match_toc_run_backward(members, 1, ENTRIES) == 1


# ── split_trailing_heading: the gap test ──

def test_a_heading_after_an_anomalous_gap_is_split_off():
    paragraph = _paragraph(*_prose(), _member("The first element", 100 + 14 * 2 + 40))
    heading = _split(paragraph)
    assert heading["text"] == "The first element"
    assert [m.text for m in paragraph.members] == ["prose 0", "prose 1", "prose 2"]


def test_the_heading_record_shape():
    paragraph = _paragraph(*_prose(), _member("The first element", 180, italic=True))
    heading = _split(paragraph)
    assert heading["page"] == 1
    assert heading["bbox"] == (MARGIN, 180, MARGIN + 300.0, 180 + H)
    assert heading["before_paragraph"] == "6"
    assert heading["italic_runs"][0]["text"] == "The first element"
    assert heading["bold_runs"] == []


def test_a_bold_heading_has_bold_runs():
    paragraph = _paragraph(*_prose(), _member("The first element", 180, bold=True))
    assert _split(paragraph)["bold_runs"][0]["text"] == "The first element"


def test_a_wrapped_heading_is_split_off_whole():
    paragraph = _paragraph(*_prose(), _member("Foundations", 180), _member("of", 192))
    heading = _split(paragraph)
    assert heading["text"] == "Foundations of"
    assert heading["bbox"] == (MARGIN, 180, MARGIN + 300.0, 192 + H)
    assert len(paragraph.members) == 3


def test_a_heading_with_an_ordinary_gap_and_no_prefix_is_left():
    paragraph = _paragraph(*_prose(), _member("The first element", 100 + 14 * 3))
    assert _split(paragraph) is None
    assert len(paragraph.members) == 4


def test_a_gap_of_exactly_one_point_eight_times_the_median_is_not_anomalous():
    # prose gaps (bottom to top) are 5; a heading 9 below the last line's bottom is exactly 1.8 times
    prose = [_member(f"prose {i}", 100 + 17 * i) for i in range(3)]
    paragraph = _paragraph(*prose, _member("The first element", 100 + 17 * 2 + H + 9.0))
    assert _split(paragraph) is None


def test_a_gap_just_over_one_point_eight_times_the_median_is_anomalous():
    paragraph = _paragraph(*_prose(), _member("The first element", 100 + 14 * 2 + H + 3.7))
    assert _split(paragraph) is not None


def test_no_trailing_match_gives_none():
    paragraph = _paragraph(*_prose())
    assert _split(paragraph) is None


def test_no_members_gives_none():
    assert _split(_paragraph()) is None


def test_a_paragraph_that_is_wholly_a_heading_is_left():
    paragraph = _paragraph(_member("The first element", 100))
    assert _split(paragraph) is None
    assert len(paragraph.members) == 1


def test_a_heading_opening_its_page_is_anomalous():
    paragraph = _paragraph(*_prose(page=1), _member("The first element", 60, page=2))
    assert _split(paragraph)["page"] == 2


def test_one_prior_member_uses_its_own_height_as_the_typical_gap():
    paragraph = _paragraph(_member("prose", 100), _member("The first element", 100 + H + 2 * H))
    assert _split(paragraph) is not None
    paragraph = _paragraph(_member("prose", 100), _member("The first element", 100 + H + 1.7 * H))
    assert _split(paragraph) is None


def test_an_unmeasurable_baseline_is_not_anomalous():
    # overlapping boxes give a negative median gap: never split on that
    overlapping = [_member(f"quote {i}", 100 + 10 * i) for i in range(4)]
    paragraph = _paragraph(*overlapping, _member("The first element", 100 + 10 * 3 + 30))
    assert _split(paragraph) is None


def test_the_last_anomalous_boundary_in_the_run_is_the_split():
    entries = ENTRIES | {"(a)thedeedsdistinguished"}
    paragraph = _paragraph(*_prose(), _member("(a) The deeds distinguished", 150),
                           _member("The first element", 200))
    heading = _split(paragraph, entries)
    assert heading["text"] == "The first element"
    assert paragraph.members[-1].text == "(a) The deeds distinguished"


def test_the_median_not_the_mean_sets_the_typical_gap():
    # same-page gaps 2, 2, 40: median 2, mean 14.7. A heading 10 below is anomalous by the median.
    members = [_member("a", 100), _member("b", 114), _member("c", 128), _member("d", 128 + H + 40)]
    paragraph = _paragraph(*members, _member("The first element", 128 + H + 40 + H + 10))
    assert _split(paragraph) is not None


# ── split_trailing_heading: the lettered-prefix fallback ──

def test_a_lettered_item_in_the_toc_at_ordinary_spacing_is_split_off():
    paragraph = _paragraph(*_prose(), _member("(a) The deeds distinguished", 100 + 14 * 3))
    heading = _split(paragraph)
    assert heading["text"] == "(a) The deeds distinguished"
    assert len(paragraph.members) == 3


def test_a_roman_and_a_numbered_prefix_count_too():
    for text, entry in (("(iii) Foundations of", "(iii)foundationsof"), ("(12) Foundations of", "(12)foundationsof")):
        paragraph = _paragraph(*_prose(), _member(text, 142))
        assert _split(paragraph, {entry}) is not None


def test_a_bare_letter_without_a_bracket_is_not_a_prefix():
    paragraph = _paragraph(*_prose(), _member("a Foundations of", 142))
    assert _split(paragraph, {"afoundationsof"}) is None


def test_a_lettered_item_indented_into_a_quote_is_left():
    paragraph = _paragraph(*_prose(), _member("(a) The deeds distinguished", 142, x0=MARGIN + 25.1))
    assert _split(paragraph) is None


def test_a_lettered_item_exactly_at_the_indent_tolerance_is_split():
    paragraph = _paragraph(*_prose(), _member("(a) The deeds distinguished", 142, x0=MARGIN + 25.0))
    assert _split(paragraph) is not None


def test_the_prefix_test_reads_the_first_line_of_a_wrapped_last_item():
    entries = {"(a)thedeedsdistinguished"}
    paragraph = _paragraph(*_prose(), _member("(a) The deeds", 142), _member("distinguished", 154))
    heading = _split(paragraph, entries)
    assert heading["text"] == "(a) The deeds distinguished"
    assert len(paragraph.members) == 3


def test_the_margin_is_the_callers():
    paragraph = _paragraph(*_prose(), _member("(a) The deeds distinguished", 142, x0=200.0))
    assert _split(paragraph, margin=200.0) is not None
    paragraph = _paragraph(*_prose(), _member("(a) The deeds distinguished", 142, x0=200.0))
    assert _split(paragraph, margin=100.0) is None


def test_a_leading_space_on_the_first_line_does_not_hide_the_prefix():
    # a paragraph's opening line keeps a space where its "[n]" was cut
    paragraph = _paragraph(*_prose(), _member(" (a) The deeds distinguished", 142))
    assert _split(paragraph) is not None


def test_a_prefix_in_capitals_counts():
    paragraph = _paragraph(*_prose(), _member("(A) The deeds distinguished", 142))
    assert _split(paragraph) is not None


def test_runs_of_whitespace_in_the_heading_collapse():
    paragraph = _paragraph(*_prose(), _member("The  first   element", 180))
    assert _split(paragraph)["text"] == "The first element"


def test_the_prefix_is_read_on_the_last_item_not_an_earlier_one():
    entries = {"(a)thedeedsdistinguished", "(b)foundationsof"}
    paragraph = _paragraph(*_prose(), _member("(a) The deeds distinguished", 142),
                           _member("(b) Foundations", 154), _member("of", 166))
    heading = _split(paragraph, entries)
    assert heading["text"] == "(b) Foundations of"
    assert [m.text for m in paragraph.members][-1] == "(a) The deeds distinguished"


def test_two_prior_members_use_the_median_gap_not_their_own_height():
    # one gap of 2 between two prior lines; a heading 5 below is over 1.8 times it, though under 1.8 heights
    paragraph = _paragraph(_member("a", 100), _member("b", 114), _member("The first element", 114 + H + 5))
    assert _split(paragraph) is not None


def test_abutting_prior_lines_give_no_typical_gap():
    abutting = [_member(f"a{i}", 100 + H * i) for i in range(3)]
    paragraph = _paragraph(*abutting, _member("The first element", 100 + H * 2 + H + 5))
    assert _split(paragraph) is None
