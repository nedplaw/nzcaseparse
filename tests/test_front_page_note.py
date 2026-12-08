from nzcaseparse.metadata.front_page_note import set_front_page_note
from nzcaseparse.metadata.model import Metadata
from tests.factories import PAGE_H, make_doc, word

NOTE_TOP = PAGE_H * 0.7  # below the 0.6 line the note must sit under
LINE_PITCH = 13.8  # one printed line of 12pt text: its height is 12 * 1.15


def _w(text, top, x0=113.0, page=1):
    return word(text, x0, top, width=len(text) * 6, page=page)


def _note(doc):
    md = Metadata()
    set_front_page_note(doc, md)
    return md


def test_a_starred_note_low_on_page_one_is_kept_with_its_box():
    doc = make_doc({1: [_w("* Chambers J died before this judgment was delivered.", NOTE_TOP)]})
    field = _note(doc).fields["coram_note"]
    assert field.value == "* Chambers J died before this judgment was delivered."
    assert (field.page, field.bbox[1]) == (1, NOTE_TOP)


def test_lines_that_wrap_under_the_note_are_joined_with_single_spaces():
    doc = make_doc({1: [_w("* Chambers J died before", NOTE_TOP),
                        _w("this judgment was delivered.", NOTE_TOP + LINE_PITCH)]})
    field = _note(doc).fields["coram_note"]
    assert field.value == "* Chambers J died before this judgment was delivered."
    assert field.bbox[3] == NOTE_TOP + LINE_PITCH + 12 * 1.15


def test_a_blank_line_ends_the_note():
    doc = make_doc({1: [_w("* Chambers J died.", NOTE_TOP), _w("Not part of it.", NOTE_TOP + 2 * LINE_PITCH)]})
    assert _note(doc).fields["coram_note"].value == "* Chambers J died."


def test_a_gap_just_under_the_limit_keeps_the_next_line_and_one_over_it_ends_the_note():
    height = 12 * 1.15
    close = make_doc({1: [_w("* A note.", NOTE_TOP), _w("more", NOTE_TOP + height + height * 0.9 - 0.1)]})
    far = make_doc({1: [_w("* A note.", NOTE_TOP), _w("more", NOTE_TOP + height + height * 0.9 + 0.1)]})
    assert _note(close).fields["coram_note"].value == "* A note. more"
    assert _note(far).fields["coram_note"].value == "* A note."


def test_the_running_footer_ends_the_note_and_is_not_part_of_it():
    doc = make_doc({1: [_w("* A note.", NOTE_TOP), _w("SMITH v JONES [2020] NZSC 92 [30 January 2020]", NOTE_TOP + LINE_PITCH)]})
    assert _note(doc).fields["coram_note"].value == "* A note."


def test_a_footer_whose_month_is_not_capitalised_still_ends_the_note():
    doc = make_doc({1: [_w("* A note.", NOTE_TOP), _w("SMITH v JONES [2020] NZSC 92 [30 january 2020]", NOTE_TOP + LINE_PITCH)]})
    assert _note(doc).fields["coram_note"].value == "* A note."


def test_a_footer_followed_by_trailing_spaces_ends_the_note():
    doc = make_doc({1: [_w("* A note.", NOTE_TOP), _w("X [30 January 2020]   ", NOTE_TOP + LINE_PITCH)]})
    assert _note(doc).fields["coram_note"].value == "* A note."


def test_a_bracketed_date_in_the_middle_of_a_line_does_not_end_the_note():
    doc = make_doc({1: [_w("* A note.", NOTE_TOP), _w("see [30 January 2020] above", NOTE_TOP + LINE_PITCH)]})
    assert _note(doc).fields["coram_note"].value == "* A note. see [30 January 2020] above"


def test_a_star_above_the_lower_part_of_the_page_is_not_a_note():
    doc = make_doc({1: [_w("* Chambers J died.", PAGE_H * 0.6 - 1)]})
    assert "coram_note" not in _note(doc).fields


def test_a_line_just_below_the_top_edge_of_the_note_area_counts():
    doc = make_doc({1: [_w("* Chambers J died.", PAGE_H * 0.6 + 1)]})
    assert "coram_note" in _note(doc).fields


def test_a_line_exactly_on_the_edge_of_the_note_area_does_not_count():
    doc = make_doc({1: [_w("* Chambers J died.", PAGE_H * 0.6)]})
    assert "coram_note" not in _note(doc).fields


def test_a_star_must_be_followed_by_a_capital_letter():
    doc = make_doc({1: [_w("* the note", NOTE_TOP)]})
    assert "coram_note" not in _note(doc).fields


def test_a_star_with_no_text_after_it_is_not_a_note():
    doc = make_doc({1: [_w("*", NOTE_TOP)]})
    assert "coram_note" not in _note(doc).fields


def test_a_star_with_no_space_before_the_capital_still_opens_the_note():
    doc = make_doc({1: [_w("*Chambers J died.", NOTE_TOP)]})
    assert _note(doc).fields["coram_note"].value == "*Chambers J died."


def test_a_line_that_only_contains_a_star_later_in_it_is_not_a_note():
    doc = make_doc({1: [_w("Counsel * Chambers J", NOTE_TOP)]})
    assert "coram_note" not in _note(doc).fields


def test_the_first_starred_line_is_the_one_taken():
    doc = make_doc({1: [_w("* First note.", NOTE_TOP), _w("* Second note.", NOTE_TOP + 4 * LINE_PITCH)]})
    assert _note(doc).fields["coram_note"].value == "* First note."


def test_only_page_one_is_read():
    doc = make_doc({1: [_w("Body text", 100)], 2: [_w("* A note.", NOTE_TOP)]})
    assert "coram_note" not in _note(doc).fields


def test_a_page_with_no_note_adds_nothing_and_is_not_unverified():
    md = _note(make_doc({1: [_w("Body text", NOTE_TOP)]}))
    assert md.fields == {} and md.unverified == []


def test_a_page_with_no_text_adds_nothing():
    md = _note(make_doc({1: []}))
    assert md.fields == {} and md.unverified == []


def test_runs_of_spaces_inside_the_note_are_collapsed():
    doc = make_doc({1: [_w("* A   note", NOTE_TOP)]})
    assert _note(doc).fields["coram_note"].value == "* A note"


def test_the_note_area_is_a_fraction_of_the_pages_own_height():
    tall = make_doc({1: [_w("* A note.", 1000)]}, height=2000)
    short = make_doc({1: [_w("* A note.", 1000)]}, height=1400)
    assert "coram_note" not in _note(tall).fields and "coram_note" in _note(short).fields


def test_lines_above_the_note_are_not_part_of_it():
    doc = make_doc({1: [_w("Body text", NOTE_TOP - LINE_PITCH), _w("* A note.", NOTE_TOP)]})
    assert _note(doc).fields["coram_note"].value == "* A note."


def test_a_footer_with_a_one_digit_day_ends_the_note():
    doc = make_doc({1: [_w("* A note.", NOTE_TOP), _w("X v Y [2020] NZSC 9 [3 January 2020]", NOTE_TOP + LINE_PITCH)]})
    assert _note(doc).fields["coram_note"].value == "* A note."
