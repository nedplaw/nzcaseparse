import pytest

from nzcaseparse.elements import Element
from nzcaseparse.footnote_blocks import detect_footnotes, line_openers, row_top
from nzcaseparse.layout import Line
from tests.test_footnote_blocks import FOOTER, NOTE_TOP, STEP, _detect, _note, _number, _page, _text, _texts
from tests.factories import filler_body_words, word


def _small_number(top, x=100.0):
    return word("7", x, top, size=7.0, width=6.0)


# which spans open a footnote


def test_a_figure_that_follows_the_number_on_its_row_is_text_even_inside_the_margin():
    result = _detect({1: _page(_number(27, NOTE_TOP), _text("17", NOTE_TOP, x=108.0), _text("reports", NOTE_TOP, x=125.0))},
                     body_left=100.0)
    assert _texts(result) == [(27, 1, "17 reports")]


def test_a_number_that_starts_a_continuation_line_to_the_right_of_the_margin_is_text():
    result = _detect({1: _page(*_note(1, "First line", NOTE_TOP), _text("12", NOTE_TOP + STEP, x=300.0),
                               _text("months", NOTE_TOP + STEP, x=315.0))}, body_left=100.0)
    assert _texts(result) == [(1, 1, "First line 12 months")]


def test_a_number_after_text_on_the_same_row_is_not_a_footnote_number():
    result = _detect({1: _page(*_note(1, "Real.", NOTE_TOP), _text("in", NOTE_TOP + STEP, x=100.0),
                               _text("5", NOTE_TOP + STEP, x=108.0))}, body_left=100.0)
    assert [f.number for f in result.footnotes] == [1]


def test_a_second_number_on_a_row_three_points_lower_opens_a_footnote_of_its_own():
    first, text, second = _small_number(700.0), _text("Text", 700.0), _small_number(703.0, x=300.0)
    assert line_openers([Line(page=1, elements=[first, text, second])]) == {id(first), id(second)}


def test_a_second_number_on_a_row_under_three_points_lower_is_text():
    first, text, second = _small_number(700.0), _text("Text", 700.0), _small_number(702.9, x=300.0)
    assert line_openers([Line(page=1, elements=[first, text, second])]) == {id(first)}


def test_a_row_opened_by_text_has_no_number_after_it():
    text, number = _text("in", 700.0, x=100.0), _small_number(700.0, x=108.0)
    assert line_openers([Line(page=1, elements=[text, number])]) == {id(text)}


# the row a number sits on


def test_the_row_of_a_number_is_the_highest_token_covering_most_of_its_height():
    number = word("1", 100.0, 704.5, size=7.0, width=6.0)  # 704.5 to 712.55
    tall = word("Text", 112.0, 700.0, size=10.0, width=20.0)  # 700 to 711.5: covers 87% of the number
    lower = word("more", 140.0, 703.0, size=10.0, width=20.0)  # 703 to 714.5: covers all of it
    assert row_top(number, [lower, tall]) == 700.0


def test_a_token_that_only_touches_the_number_is_not_on_its_row():
    number = word("2", 100.0, 711.4, size=7.0, width=6.0)
    above = word("previous line", 112.0, 700.0, size=10.0, width=60.0)  # ends at 711.5: a 0.1 sliver
    assert row_top(number, [above]) is None


def test_a_number_with_no_height_has_no_row():
    flat = Element(page=1, bbox=(100.0, 700.0, 106.0, 700.0), text="1", size=7.0)
    assert row_top(flat, [word("Text", 112.0, 700.0, size=10.0, width=20.0)]) is None


def test_the_previous_footnotes_last_line_is_not_pulled_into_a_number_that_only_touches_it():
    first = [*_note(1, "First line", NOTE_TOP), _text("second line of one", NOTE_TOP + STEP)]
    number = word("2", 100.0, NOTE_TOP + STEP + 11.4, size=7.0, width=6.0)
    second = _text("Next note.", NOTE_TOP + STEP + 11.4)
    assert _texts(_detect({1: _page(*first, number, second)})) == [
        (1, 1, "First line second line of one"), (2, 1, "Next note.")]


def test_text_set_well_above_a_raised_numbers_row_still_belongs_to_the_number():
    number = word("1", 100.0, 704.5, size=7.0, width=6.0)  # its text starts 4.5pt higher, covering 87% of it
    assert _texts(_detect({1: _page(number, _text("Text.", 700.0))})) == [(1, 1, "Text.")]


def test_a_short_token_just_above_a_numbers_row_is_part_of_that_footnote():
    number = word("1", 100.0, 700.0, size=7.0, width=6.0)  # 700 to 708.05
    sliver = Element(page=1, bbox=(112.0, 699.0, 140.0, 702.0), text="a", size=10.0)  # 3pt high, 2pt of it on the row
    text = _text("Text.", 700.0, x=150.0)
    assert _texts(_detect({1: _page(number, sliver, text)})) == [(1, 1, "a Text.")]


def test_a_short_token_just_above_the_first_row_does_not_continue_the_footnote_before():
    sliver = Element(page=2, bbox=(112.0, 699.0, 140.0, 702.0), text="a", size=10.0)
    result = _detect({
        1: _page(*_note(1, "Carries on", NOTE_TOP)),
        2: _page(_number(2, NOTE_TOP), sliver, _text("Text.", NOTE_TOP, x=150.0)),
    })
    assert _texts(result) == [(1, 1, "Carries on"), (2, 2, "a Text.")]


# sentence ends and page breaks


@pytest.mark.parametrize("ending", ["Why?", "Stop!", "(see above.)", "He said “no.”", "Cited at [7].", "Said 'no.'"])
def test_a_footnote_ending_a_sentence_does_not_carry_on(ending):
    result = _detect({1: _page(*_note(1, ending, NOTE_TOP)), 2: _page(_text("quoted text", NOTE_TOP))})
    assert _texts(result) == [(1, 1, ending)]


def test_unnumbered_text_above_the_first_number_of_a_page_continues_the_open_footnote():
    result = _detect({
        1: _page(*_note(1, "Carries on", NOTE_TOP)),
        2: _page(_text("to here.", NOTE_TOP - STEP), *_note(2, "Next.", NOTE_TOP)),
    })
    assert _texts(result) == [(1, 1, "Carries on to here."), (2, 2, "Next.")]
    assert result.reclaimed_lines == {}


def test_bold_runs_of_a_footnote_and_its_continuation_are_located():
    result = _detect({
        1: _page(_number(1, NOTE_TOP), _text("Note", NOTE_TOP, bold=True), _text("on", NOTE_TOP, x=140.0)),
        2: _page(_text("and bold end", NOTE_TOP, bold=True)),
    })
    footnote = result.footnotes[0]
    assert footnote.text == "Note on and bold end"
    assert [(r["start"], r["end"]) for r in footnote.bold_runs] == [(0, 4), (8, 20)]


def test_the_bold_runs_of_a_one_page_footnote_are_located():
    result = _detect({1: _page(_number(1, NOTE_TOP), _text("Note", NOTE_TOP, bold=True))})
    assert [(r["start"], r["end"]) for r in result.footnotes[0].bold_runs] == [(0, 4)]


def test_a_hyphen_at_the_end_of_a_printed_line_is_kept_and_the_break_removed():
    result = _detect({1: _page(*_note(1, "a long-", NOTE_TOP), _text("standing rule.", NOTE_TOP + STEP))})
    assert _texts(result) == [(1, 1, "a long-standing rule.")]


def test_a_footnote_opening_split_across_two_lines_is_put_back_together():
    italic = _text("Bullock v Condon", 686.0, italic=True)  # printed higher than its number and the rest
    number = word("13", 100.0, 690.9, size=7.0, width=8.0)
    rest = word("[1907] 1 KB 264.", 220.0, 690.9, size=10.0, width=80.0)
    result = _detect({1: _page(italic, number, rest)})
    assert _texts(result) == [(13, 1, "Bullock v Condon [1907] 1 KB 264.")]
    assert result.reclaimed_lines == {}


# page furniture


def test_a_footer_with_no_date_on_the_last_row_of_a_first_page_is_not_a_footnote_line():
    footer = word("SHAY v R [2020] NZSC 92", 100.0, 770.0, size=10.0, width=120.0)
    assert _texts(_detect({1: _page(*_note(1, "Text.", NOTE_TOP), footer)})) == [(1, 1, "Text.")]


def test_a_footer_with_an_unbracketed_date_is_not_part_of_the_last_footnote():
    footer = word("R V LOWE HC HAM T20514  10 November 2005", 100.0, 770.0, size=10.0, width=220.0)
    assert _texts(_detect({1: _page(*_note(1, "Text.", NOTE_TOP), footer)})) == [(1, 1, "Text.")]


# quoted text carried to the top of a page


def test_a_section_number_with_its_heading_beside_it_at_the_top_of_a_page_is_returned_as_body():
    elements = filler_body_words(top=100) + [word("6", 100.0, 40.0, size=10.0, width=6.0), _text("Interpretation", 40.0)]
    result = _detect({1: elements})
    assert [line.text for line in result.reclaimed_lines[1]] == ["6 Interpretation"]


def test_a_section_number_set_a_little_off_its_heading_at_the_top_of_a_page_is_returned_as_body():
    number = word("6", 100.0, 40.0, size=10.0, width=6.0)
    heading = word("Interpretation", 140.0, 43.5, size=10.0, width=70.0)
    result = _detect({1: filler_body_words(top=100) + [number, heading]})
    assert sorted(line.text for line in result.reclaimed_lines[1]) == ["6", "Interpretation"]


def test_a_lone_page_number_with_nothing_beside_it_at_the_top_of_a_page_is_not_returned_as_body():
    number = word("6", 100.0, 40.0, size=10.0, width=6.0)
    heading = word("Interpretation", 140.0, 45.0, size=10.0, width=70.0)  # 5pt lower: another row
    result = _detect({1: filler_body_words(top=100) + [number, heading]})
    assert [line.text for line in result.reclaimed_lines[1]] == ["Interpretation"]


def test_a_footer_that_wraps_at_the_top_of_a_page_is_not_returned_as_body():
    first = word("SMITH AND OTHERS v THE VERY LONG NAMED DEFENDANT LIMITED AND", 100.0, 30.0, size=10.0, width=330.0)
    second = word("ANOTHER [2020] NZSC 92 [30 January 2020]", 100.0, 41.5, size=10.0, width=200.0)
    assert _detect({1: filler_body_words(top=100) + [first, second]}).reclaimed_lines == {}


def test_a_footer_under_a_quoted_line_at_the_top_of_a_page_leaves_only_the_quoted_line_as_body():
    quote = _text("carried quote", 20.0, x=100.0)
    footer = word(FOOTER, 100.0, 60.0, size=10.0, width=230.0)
    result = _detect({1: filler_body_words(top=100) + [quote, footer]})
    assert [line.text for line in result.reclaimed_lines[1]] == ["carried quote"]


# the trailer over a page break


def test_firms_listed_on_the_next_page_are_read_after_a_trailer_that_was_not_closed():
    result = _detect({
        1: _page(_text("Solicitors:", NOTE_TOP, x=100.0), _text("Smith & Co, Auckland for Appellant", NOTE_TOP + STEP, x=100.0)),
        2: _page(_text("Jones Law, Wellington for Respondent", NOTE_TOP, x=100.0)),
    })
    assert [r["firm or name"] for r in result.solicitors] == ["Smith & Co, Auckland", "Jones Law, Wellington"]
    assert result.reclaimed_lines == {}


def test_text_after_the_trailer_closes_it_so_the_next_pages_lines_are_body():
    result = _detect({
        1: _page(_text("Solicitors:", NOTE_TOP, x=100.0), _text("Smith & Co, Auckland for Appellant", NOTE_TOP + STEP, x=100.0),
                 _text("Stray words", NOTE_TOP + 4 * STEP, x=100.0)),
        2: _page(_text("Jones Law, Wellington for Respondent", NOTE_TOP, x=100.0)),
    })
    assert [r["firm or name"] for r in result.solicitors] == ["Smith & Co, Auckland"]
    assert [line.text for line in result.reclaimed_lines[2]] == ["Jones Law, Wellington for Respondent"]


def test_only_the_last_line_of_a_page_counts_as_a_trailer_label_that_opens_the_next_pages_trailer():
    result = _detect({
        1: _page(*_note(1, "Carries on", NOTE_TOP)),
        2: _page(_text("to here.", NOTE_TOP, x=100.0), _text("Solicitors:", NOTE_TOP + STEP, x=100.0)),
        3: _page(_text("Jones Law, Wellington for Respondent", NOTE_TOP, x=100.0)),
    })
    assert [r["firm or name"] for r in result.solicitors] == ["Jones Law, Wellington"]


def test_text_after_the_continued_firms_is_a_warning_and_the_firms_are_not():
    result = _detect({
        1: _page(_text("Solicitors:", NOTE_TOP, x=100.0)),
        2: _page(_text("Jones Law, Wellington for Respondent", NOTE_TOP, x=100.0), _text("Stray words", NOTE_TOP + 4 * STEP, x=100.0)),
    })
    assert result.warnings == ["p2: footnote-region text with no number and no open footnote to continue: 'Stray words'"]
    assert [r["firm or name"] for r in result.solicitors] == ["Jones Law, Wellington"]


def test_a_fresh_label_on_a_page_after_an_open_trailer_gives_its_own_records():
    result = _detect({
        1: _page(_text("Solicitors:", NOTE_TOP, x=100.0)),
        2: _page(_text("Solicitors:", NOTE_TOP, x=100.0), _text("Jones Law, Wellington for Respondent", NOTE_TOP + STEP, x=100.0)),
    })
    assert [r["firm or name"] for r in result.solicitors] == ["Jones Law, Wellington"]
