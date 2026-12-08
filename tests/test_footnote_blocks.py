from nzcaseparse.calibrate import calibrate
from nzcaseparse.footnote_blocks import detect_footnotes
from tests.factories import filler_body_words, make_doc, word

NOTE_TOP = 700.0
STEP = 14.0  # a printed line of 10pt text is 11.5 tall: a 2.5pt gap
FOOTER = "SMITH v JONES [2020] NZSC 92 [30 January 2020]"


def _number(n, top, x=100.0):
    return word(str(n), x, top, size=7.0, width=6.0)


def _text(text, top, x=112.0, **kwargs):
    return word(text, x, top, size=10.0, width=len(text) * 5.0, **kwargs)


def _note(n, text, top, **kwargs):
    return [_number(n, top), _text(text, top, **kwargs)]


def _page(*elements):
    return filler_body_words() + list(elements)


def _detect(pages, body_left=None):
    doc = make_doc(pages)
    return detect_footnotes(doc, calibrate(doc), body_left)


def _texts(result):
    return [(f.number, f.page, f.text) for f in result.footnotes]


# blocks


def test_a_numbered_line_at_the_foot_is_a_footnote_with_its_number_page_and_text():
    result = _detect({1: _page(*_note(1, "See Smith v Jones.", NOTE_TOP))})
    assert _texts(result) == [(1, 1, "See Smith v Jones.")]
    assert result.footnotes[0].spans_pages == [1]
    assert result.warnings == []


def test_each_number_opens_its_own_footnote():
    result = _detect({1: _page(*_note(1, "First.", NOTE_TOP), *_note(2, "Second.", NOTE_TOP + STEP))})
    assert _texts(result) == [(1, 1, "First."), (2, 1, "Second.")]


def test_a_footnote_wrapped_over_two_lines_is_one_footnote_joined_with_a_space():
    result = _detect({1: _page(*_note(1, "First line", NOTE_TOP), _text("and its end.", NOTE_TOP + STEP))})
    assert _texts(result) == [(1, 1, "First line and its end.")]
    assert len(result.footnotes[0].line_boxes) == 2


def test_a_footnotes_box_covers_its_number_and_its_text():
    note = _note(1, "Text.", NOTE_TOP)
    footnote = _detect({1: _page(*note)}).footnotes[0]
    assert footnote.bbox == (100.0, NOTE_TOP, note[1].bbox[2], max(e.bbox[3] for e in note))
    assert footnote.boxes == [{"page": 1, "bbox": footnote.bbox}]


def test_a_figure_that_opens_the_footnote_text_is_text_not_a_new_footnote():
    result = _detect({1: _page(_number(27, NOTE_TOP), _text("17th", NOTE_TOP, x=112.0), _text("report", NOTE_TOP, x=140.0))},
                     body_left=100.0)
    assert _texts(result) == [(27, 1, "17th report")]


def test_a_lone_digit_with_no_text_is_not_a_footnote():
    result = _detect({1: _page(*_note(1, "Real.", NOTE_TOP), _number(2, NOTE_TOP + STEP))})
    assert [f.number for f in result.footnotes] == [1]


def test_a_number_set_lower_than_its_own_larger_text_still_takes_that_text():
    # the number's own box starts below its text's box, so a window starting at the number would lose the text
    first = [word("1", 100.0, NOTE_TOP + 2.6, size=6.5, width=5.0), word("First.", 112.0, NOTE_TOP, size=10.0, width=30.0)]
    second = [word("2", 100.0, NOTE_TOP + STEP + 2.6, size=6.5, width=5.0),
              word("Second.", 112.0, NOTE_TOP + STEP, size=10.0, width=35.0)]
    assert _texts(_detect({1: _page(*first, *second)})) == [(1, 1, "First."), (2, 1, "Second.")]


def test_an_italic_run_inside_a_footnote_is_located_in_its_text():
    footnote = _detect({1: _page(_number(1, NOTE_TOP), _text("See", NOTE_TOP),
                                 _text("Smith v Jones", NOTE_TOP, x=140.0, italic=True))}).footnotes[0]
    assert footnote.text == "See Smith v Jones"
    assert [(r["start"], r["end"]) for r in footnote.italic_runs] == [(4, 17)]


# the page's furniture


def test_the_running_footer_is_not_part_of_the_last_footnote():
    footer = word(FOOTER, 100.0, 770.0, size=10.0, width=230.0)
    assert _texts(_detect({1: _page(*_note(1, "Text.", NOTE_TOP), footer)})) == [(1, 1, "Text.")]


def test_a_page_number_under_the_footnotes_is_not_part_of_the_last_footnote():
    page_number = word("4", 520.0, 770.0, size=10.0, width=6.0)
    assert _texts(_detect({1: _page(*_note(1, "Text.", NOTE_TOP), page_number)})) == [(1, 1, "Text.")]


# a footnote carried over a page break


def test_a_footnote_that_does_not_end_a_sentence_continues_on_the_next_page():
    result = _detect({
        1: _page(*_note(1, "A long note that carries on", NOTE_TOP)),
        2: _page(_text("onto the next page.", NOTE_TOP)),
    })
    assert _texts(result) == [(1, 1, "A long note that carries on onto the next page.")]
    footnote = result.footnotes[0]
    assert footnote.spans_pages == [1, 2]
    assert [box["page"] for box in footnote.boxes] == [1, 2]
    assert footnote.bbox[1] == NOTE_TOP and footnote.page == 1
    assert len(footnote.line_boxes) == 2


def test_a_footnote_that_ends_a_sentence_does_not_take_the_next_pages_unnumbered_text():
    result = _detect({
        1: _page(*_note(1, "A complete note.", NOTE_TOP)),
        2: _page(_text("quoted text carried over", NOTE_TOP)),
    })
    assert _texts(result) == [(1, 1, "A complete note.")]
    assert [line.text for line in result.reclaimed_lines[2]] == ["quoted text carried over"]


def test_italic_runs_of_a_continued_footnote_are_located_in_the_whole_text():
    result = _detect({
        1: _page(*_note(1, "See", NOTE_TOP)),
        2: _page(_text("Smith v Jones", NOTE_TOP, italic=True)),
    })
    footnote = result.footnotes[0]
    assert footnote.text == "See Smith v Jones"
    assert [(r["start"], r["end"]) for r in footnote.italic_runs] == [(4, 17)]


def test_a_carry_is_dropped_on_a_page_that_has_text_but_no_footnote_number():
    # A footnote running over three pages loses its end: the middle page has no block, so nothing is carried on.
    result = _detect({
        1: _page(*_note(1, "Runs on", NOTE_TOP)),
        2: _page(_text("and on", NOTE_TOP)),
        3: _page(_text("and on again.", NOTE_TOP)),
    })
    assert _texts(result) == [(1, 1, "Runs on and on")]
    assert [line.text for line in result.reclaimed_lines[3]] == ["and on again."]


# text that only looked like apparatus


def test_a_region_of_text_with_no_number_and_no_open_footnote_is_returned_as_body():
    result = _detect({1: _page(_text("A quoted passage set small", NOTE_TOP))})
    assert result.footnotes == []
    assert [line.text for line in result.reclaimed_lines[1]] == ["A quoted passage set small"]


def test_text_above_the_first_footnote_number_is_returned_as_body():
    result = _detect({1: _page(_text("quote tail", NOTE_TOP - STEP), *_note(1, "Real note.", NOTE_TOP))})
    assert _texts(result) == [(1, 1, "Real note.")]
    assert [line.text for line in result.reclaimed_lines[1]] == ["quote tail"]


def test_a_quote_carried_to_the_top_of_a_page_is_returned_as_body():
    result = _detect({1: filler_body_words(top=100) + [_text("carried quote", 40.0)]})
    assert [line.text for line in result.reclaimed_lines[1]] == ["carried quote"]


def test_a_lone_page_number_at_the_top_of_a_page_is_not_returned_as_body():
    result = _detect({1: filler_body_words(top=100) + [word("7", 300.0, 40.0, size=10.0, width=6.0)]})
    assert result.reclaimed_lines == {}


def test_a_footer_repeated_at_the_top_of_a_page_is_not_returned_as_body():
    result = _detect({1: filler_body_words(top=100) + [word(FOOTER, 100.0, 30.0, size=10.0, width=230.0)]})
    assert result.reclaimed_lines == {}


# the solicitors trailer


def test_a_solicitors_trailer_with_no_footnotes_gives_its_records_and_no_footnote():
    result = _detect({1: _page(_text("Solicitors:", NOTE_TOP, x=100.0),
                               _text("Smith & Co, Auckland for Appellant", NOTE_TOP + STEP, x=100.0))})
    assert result.footnotes == []
    assert [(r["firm or name"], r["for"]) for r in result.solicitors] == [("Smith & Co, Auckland", "Appellant")]
    assert result.reclaimed_lines == {}


def test_a_trailer_label_last_on_a_page_opens_the_trailer_for_the_next_pages_firms():
    result = _detect({
        1: _page(_text("Solicitors:", NOTE_TOP, x=100.0)),
        2: _page(_text("Smith & Co, Auckland for Appellant", NOTE_TOP, x=100.0)),
    })
    assert [r["firm or name"] for r in result.solicitors] == ["Smith & Co, Auckland"]
    assert result.reclaimed_lines == {}


def test_text_after_the_trailer_with_no_footnote_to_continue_is_a_warning():
    result = _detect({1: _page(_text("Solicitors:", NOTE_TOP, x=100.0),
                               _text("Smith & Co, Auckland for Appellant", NOTE_TOP + STEP, x=100.0),
                               _text("Stray words", NOTE_TOP + 4 * STEP, x=100.0))})
    assert result.warnings == ["p1: footnote-region text with no number and no open footnote to continue: 'Stray words'"]
