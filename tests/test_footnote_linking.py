"""Pairing markers with footnotes, and finding the references the first marker pass cannot see."""
from nzcaseparse.calibrate import calibrate
from nzcaseparse.footnote_linking import link_footnotes
from tests.factories import filler_body_words, make_doc, word

NOTE_TOP = 700.0
STEP = 14.0


def _text(text, top, x=100.0, size=10.0, **kwargs):
    return word(text, x, top, size=size, width=len(text) * 5.0, **kwargs)


def _note(n, text, top=NOTE_TOP):
    return [word(str(n), 100.0, top, size=7.0, width=6.0), _text(text, top, x=112.0)]


def _cited(n, top=300.0):
    """A body line citing footnote `n` with an ordinary raised marker."""
    return [_text("body text.", top, size=12.0),
            word(str(n), 160.0, top, size=8.0, width=5.0, superscript=True)]


def _page(*elements):
    return filler_body_words() + list(elements)


def _link(pages):
    doc = make_doc(pages)
    return link_footnotes(doc, calibrate(doc))


def _references(result):
    return [(f.number, f.page, f.referenced_by) for f in result.footnotes]


# the ordinary pairing


def test_a_marker_is_paired_with_the_footnote_of_its_number_on_its_page():
    result = _link({1: _page(*_cited(1), *_note(1, "A note."))})
    assert _references(result) == [(1, 1, ["m1"])]
    assert [m.id for m in result.markers] == ["m1"]
    assert result.warnings == []


def test_the_same_number_on_two_pages_pairs_each_page_with_its_own():
    result = _link({1: _page(*_cited(1), *_note(1, "First.")), 2: _page(*_cited(1), *_note(1, "Second."))})
    assert _references(result) == [(1, 1, ["m1"]), (1, 2, ["m2"])]


def test_two_markers_for_one_footnote_are_both_listed():
    result = _link({1: _page(*_cited(1, 300.0), *_cited(1, 330.0), *_note(1, "A note."))})
    assert _references(result) == [(1, 1, ["m1", "m2"])]


def test_a_footnote_pushed_to_the_next_page_is_paired_with_the_marker_before_it():
    result = _link({1: _page(*_cited(2)), 2: _page(*_note(2, "Pushed over."))})
    assert _references(result) == [(2, 2, ["m1"])]
    assert result.warnings == []


def test_a_next_page_footnote_is_not_taken_when_that_page_cites_the_number_itself():
    result = _link({1: _page(*_cited(2)), 2: _page(*_cited(2), *_note(2, "Its own."))})
    assert _references(result) == [(2, 2, ["m2"])]
    assert result.warnings == ["p1: in-text marker 2 has no footnote block on its page"]


def test_a_footnote_two_pages_on_is_not_taken():
    result = _link({1: _page(*_cited(2)), 2: _page(), 3: _page(*_note(2, "Too far."))})
    assert _references(result) == [(2, 3, [])]
    assert result.warnings == ["p1: in-text marker 2 has no footnote block on its page",
                               "p3: footnote 2 has no in-text marker referencing it"]


def test_a_footnote_that_runs_over_a_page_is_not_reported_as_unreferenced():
    result = _link({1: _page(*_note(1, "Runs on")), 2: _page(_text("to here.", NOTE_TOP))})
    assert result.footnotes[0].spans_pages == [1, 2]
    assert result.warnings == []


def test_the_footnote_stages_warnings_come_first_and_its_results_are_passed_on():
    result = _link({1: _page(_text("Solicitors:", NOTE_TOP),
                             _text("Smith & Co, Auckland for Appellant", NOTE_TOP + STEP),
                             _text("Stray words", NOTE_TOP + 4 * STEP)),
                    2: _page(*_cited(9))})
    assert result.warnings[0].startswith("p1: footnote-region text with no number")
    assert result.warnings[1] == "p2: in-text marker 9 has no footnote block on its page"
    assert [r["firm or name"] for r in result.solicitors] == ["Smith & Co, Auckland"]


# references the first pass cannot see


def _quote_above_the_notes(*marker_elements, top=NOTE_TOP - 2 * STEP):
    """A quoted line set small just above the footnotes: the first pass reads it as apparatus."""
    return [_text("quoted words", top), *marker_elements]


def _raised(text, x=165.0, top=NOTE_TOP - 2 * STEP, size=7.0, superscript=True):
    return word(text, x, top, size=size, width=len(text) * 4.0, superscript=superscript)


def test_a_raised_number_in_quoted_text_returned_as_body_is_paired():
    result = _link({1: _page(*_quote_above_the_notes(_raised("1")), *_note(1, "A note."))})
    assert _references(result) == [(1, 1, ["m1"])]
    marker = result.markers[0]
    assert (marker.number, marker.page, marker.anchor_text) == (1, 1, "quoted words")
    assert marker.anchor_bbox is not None
    assert result.warnings == []


def test_a_raised_bracketed_number_is_read_the_same_way():
    result = _link({1: _page(*_quote_above_the_notes(_raised("[1]")), *_note(1, "A note."))})
    assert _references(result) == [(1, 1, ["m1"])]


def test_a_number_the_extractor_did_not_flag_counts_when_its_foot_is_raised():
    result = _link({1: _page(*_quote_above_the_notes(_raised("1", superscript=False)), *_note(1, "A note."))})
    assert _references(result) == [(1, 1, ["m1"])]


def test_an_unflagged_number_on_the_baseline_is_not_a_reference():
    level = word("1", 165.0, NOTE_TOP - 2 * STEP + 3.45, size=7.0, width=4.0)  # same foot as the 10pt text
    result = _link({1: _page(*_quote_above_the_notes(level), *_note(1, "A note."))})
    assert _references(result) == [(1, 1, [])]


def test_a_number_too_big_to_be_a_marker_is_not_a_reference():
    result = _link({1: _page(*_quote_above_the_notes(_raised("1", size=9.5)), *_note(1, "A note."))})
    assert _references(result) == [(1, 1, [])]


def test_another_number_is_not_a_reference_to_this_footnote():
    result = _link({1: _page(*_quote_above_the_notes(_raised("12")), *_note(1, "A note."))})
    assert _references(result) == [(1, 1, [])]


def test_a_marker_that_opens_its_line_follows_the_last_word_of_the_line_above():
    above = _text("end of the line above", NOTE_TOP - 3 * STEP)
    opening = _raised("[1]", x=100.0)
    after = _text("and on", NOTE_TOP - 2 * STEP, x=130.0)
    result = _link({1: _page(above, opening, after, *_note(1, "A note."))})
    assert [m.anchor_text for m in result.markers] == ["end of the line above"]


def test_a_marker_that_opens_the_first_quoted_line_has_no_anchor():
    opening = _raised("[1]", x=100.0)
    after = _text("and on", NOTE_TOP - 2 * STEP, x=130.0)
    result = _link({1: _page(opening, after, *_note(1, "A note."))})
    assert [(m.anchor_text, m.anchor_bbox) for m in result.markers] == [(None, None)]


def test_a_quote_set_between_body_lines_is_searched_too():
    # A bracketed number opening its line is refused by the first pass, and found by the second.
    above = _text("a quoted line", 300.0)
    opening = word("[1]", 100.0, 314.0, size=7.0, width=12.0, superscript=True)
    quote = _text("more of the quote", 314.0, x=130.0)
    below = _text("body again", 340.0, size=12.0)
    result = _link({1: _page(above, opening, quote, below, *_note(1, "A note."))})
    assert _references(result) == [(1, 1, ["m1"])]
    assert result.markers[0].anchor_text == "a quoted line"


def test_a_line_set_at_body_size_is_not_searched():
    opening = word("[1]", 100.0, 314.0, size=7.0, width=12.0, superscript=True)
    body = _text("a body line", 314.0, x=130.0, size=12.0)
    result = _link({1: _page(opening, body, _text("below", 340.0, size=12.0), *_note(1, "A note."))})
    assert _references(result) == [(1, 1, [])]


def test_the_first_candidate_in_reading_order_wins():
    first = word("[1]", 100.0, 314.0, size=7.0, width=12.0, superscript=True)
    quote = _text("quote between body lines", 314.0, x=130.0)
    below = _text("body again", 340.0, size=12.0)
    reclaimed = _quote_above_the_notes(_raised("1"))
    result = _link({1: _page(first, quote, below, *reclaimed, *_note(1, "A note."))})
    assert [m.marker_bbox for m in result.markers] == [first.bbox]


def test_a_footnote_already_referenced_is_not_given_an_embedded_marker_too():
    result = _link({1: _page(*_cited(1), *_quote_above_the_notes(_raised("1")), *_note(1, "A note."))})
    assert _references(result) == [(1, 1, ["m1"])]
    assert len(result.markers) == 1


def test_embedded_markers_are_numbered_after_the_ordinary_ones():
    result = _link({1: _page(*_cited(1), *_quote_above_the_notes(_raised("2")),
                             *_note(1, "One."), *_note(2, "Two.", NOTE_TOP + STEP))})
    assert _references(result) == [(1, 1, ["m1"]), (2, 1, ["m2"])]


def test_the_lines_handed_back_as_body_are_passed_on():
    result = _link({1: _page(*_quote_above_the_notes(), *_note(1, "A note."))})
    assert [line.text for line in result.reclaimed_lines[1]] == ["quoted words"]


def test_the_documents_body_margin_keeps_an_indented_numbered_quote_from_being_a_footnote():
    paragraph = _text("[1]", 100.0, size=12.0)
    quoted = [word("6", 135.0, NOTE_TOP, size=7.0, width=6.0), _text("A quoted section.", NOTE_TOP, x=147.0)]
    assert _link({1: _page(paragraph, *quoted)}).footnotes == []


def test_a_footnote_that_runs_over_a_page_is_not_searched_for_an_embedded_reference():
    result = _link({1: _page(*_quote_above_the_notes(_raised("1")), *_note(1, "Runs on")),
                    2: _page(_text("to here.", NOTE_TOP))})
    assert _references(result) == [(1, 1, [])]


def test_a_footnote_with_no_reference_does_not_stop_the_search_for_the_next_ones():
    result = _link({1: _page(*_quote_above_the_notes(_raised("2")),
                             *_note(1, "One."), *_note(2, "Two.", NOTE_TOP + STEP))})
    assert _references(result) == [(1, 1, []), (2, 1, ["m1"])]


def test_a_number_the_extractor_flagged_counts_even_when_its_foot_is_level():
    level = word("1", 165.0, NOTE_TOP - 2 * STEP + 3.45, size=7.0, width=4.0, superscript=True)
    result = _link({1: _page(*_quote_above_the_notes(level), *_note(1, "A note."))})
    assert _references(result) == [(1, 1, ["m1"])]
