from nzcaseparse.metadata.model import Metadata
from nzcaseparse.metadata.suppression_banner import set_suppression_banner
from tests.factories import make_doc, word

COURT = "IN THE SUPREME COURT OF NEW ZEALAND"
NOTE = "NOTE: PUBLICATION OF NAME PROHIBITED BY S 203."
PITCH = 14.0  # top to top of two ordinary consecutive lines of 12pt text
HEIGHT = 12 * 1.15


def _w(text, top, bold=True, page=1):
    return word(text, 113.0, top, width=len(text) * 6, bold=bold, page=page)


def _banner(doc):
    md = Metadata()
    set_suppression_banner(doc, md)
    return md


def _texts(md):
    return [b["text"] for b in md.fields["suppression_banners"].value]


def test_a_note_above_the_court_line_is_the_banner_with_its_box():
    md = _banner(make_doc({1: [_w(NOTE, 40), _w(COURT, 120)]}))
    field = md.fields["suppression_banner"]
    assert field.value == NOTE
    assert (field.page, field.bbox[1], field.bbox[3]) == (1, 40, 40 + HEIGHT)


def test_a_banner_that_wraps_over_lines_is_joined_with_single_spaces():
    md = _banner(make_doc({1: [_w("NOTE: PUBLICATION OF NAME", 40), _w("PROHIBITED BY S 203.", 40 + PITCH),
                               _w("SEE the link", 40 + 2 * PITCH), _w(COURT, 140)]}))
    assert md.fields["suppression_banner"].value == "NOTE: PUBLICATION OF NAME PROHIBITED BY S 203. SEE the link"
    assert len(md.fields["suppression_banners"].value) == 1


def test_the_banner_stops_at_the_court_line():
    md = _banner(make_doc({1: [_w(NOTE, 40), _w(COURT, 120), _w("BETWEEN", 150)]}))
    assert _texts(md) == [NOTE]
    assert md.fields["suppression_banners"].bbox[3] == 40 + HEIGHT


def test_a_page_with_no_banner_marks_both_fields_unverified():
    md = _banner(make_doc({1: [_w(COURT, 40), _w("BETWEEN", 70)]}))
    assert md.fields == {} and md.unverified == ["suppression_banner", "suppression_banners"]


def test_a_page_with_no_text_has_no_banner():
    assert _banner(make_doc({1: []})).unverified == ["suppression_banner", "suppression_banners"]


def test_a_court_line_at_the_top_leaves_a_later_note_out():
    md = _banner(make_doc({1: [_w(COURT, 40), _w(NOTE, 90)]}))
    assert "suppression_banner" not in md.fields


def test_a_bold_first_line_with_a_court_line_below_it_opens_the_banner_with_no_known_lead():
    md = _banner(make_doc({1: [_w("REDACTED VERSION TO ACCORD WITH THE HIGH COURT ORDER", 40), _w(COURT, 120)]}))
    assert md.fields["suppression_banner"].value == "REDACTED VERSION TO ACCORD WITH THE HIGH COURT ORDER"


def test_a_first_line_that_is_not_bold_and_has_no_known_lead_is_no_banner():
    md = _banner(make_doc({1: [_w("REDACTED VERSION", 40, bold=False), _w(COURT, 120)]}))
    assert "suppression_banner" not in md.fields


def test_a_first_line_that_is_not_bold_does_not_stop_a_known_lead_further_down():
    md = _banner(make_doc({1: [_w("Some stray line", 20, bold=False), _w(NOTE, 40), _w(COURT, 120)]}))
    assert _texts(md) == [NOTE]


def test_a_bold_first_line_opens_the_banner_ahead_of_a_known_lead_and_is_its_own_notice():
    md = _banner(make_doc({1: [_w("A STRAY BOLD LINE", 20), _w(NOTE, 40), _w(COURT, 120)]}))
    assert _texts(md) == ["A STRAY BOLD LINE", NOTE]


def test_a_bold_first_line_alone_with_no_court_line_is_not_a_banner():
    md = _banner(make_doc({1: [_w("SOMETHING BOLD", 40)]}))
    assert "suppression_banner" not in md.fields


def test_a_bold_line_that_is_the_court_line_itself_is_not_a_banner():
    md = _banner(make_doc({1: [_w(COURT, 40)]}))
    assert "suppression_banner" not in md.fields


def test_a_known_lead_with_no_court_line_runs_to_the_end_of_the_page():
    md = _banner(make_doc({1: [_w(NOTE, 40, bold=False), _w("more text", 40 + PITCH, bold=False)]}))
    assert _texts(md) == [NOTE + " more text"]


def test_an_order_prohibiting_publication_is_a_known_lead():
    md = _banner(make_doc({1: [_w("A line", 20, bold=False), _w("ORDER PROHIBITING PUBLICATION OF NAMES", 40, bold=False),
                               _w(COURT, 120, bold=False)]}))
    assert _texts(md) == ["ORDER PROHIBITING PUBLICATION OF NAMES"]


def test_a_second_known_lead_starts_a_second_notice_even_with_no_gap():
    md = _banner(make_doc({1: [_w(NOTE, 40), _w("NOTE: ANOTHER MATTER", 40 + PITCH), _w(COURT, 120)]}))
    assert _texts(md) == [NOTE, "NOTE: ANOTHER MATTER"]
    assert md.fields["suppression_banner"].value == NOTE


def test_a_large_gap_starts_a_new_notice_with_no_known_lead():
    md = _banner(make_doc({1: [_w("ORDER ONE", 40), _w("line two", 40 + PITCH), _w("ORDER TWO", 40 + PITCH + 3 * PITCH),
                               _w(COURT, 200)]}))
    assert _texts(md) == ["ORDER ONE line two", "ORDER TWO"]


def test_ordinary_lines_inside_a_notice_are_not_split_off():
    lines = [_w(f"line {i}", 40 + i * PITCH) for i in range(5)]
    md = _banner(make_doc({1: [_w(NOTE, 20)] + lines + [_w(COURT, 200)]}))
    assert len(_texts(md)) == 1


def test_the_gap_after_a_single_line_is_compared_with_that_lines_own_height():
    just_inside = make_doc({1: [_w("NOTE: ONE", 40), _w("two", 40 + HEIGHT * 1.8 - 0.1), _w(COURT, 200)]})
    just_over = make_doc({1: [_w("NOTE: ONE", 40), _w("two", 40 + HEIGHT * 1.8 + 0.1), _w(COURT, 200)]})
    assert len(_texts(_banner(just_inside))) == 1 and len(_texts(_banner(just_over))) == 2


def test_the_gap_after_two_or_more_lines_is_compared_with_their_median_pitch():
    tops = [40, 50, 60]  # a pitch of 10, less than one line's height of 13.8
    inside = make_doc({1: [_w("NOTE: ONE", tops[0]), _w("a", tops[1]), _w("b", tops[2]), _w("c", 60 + 17.9), _w(COURT, 200)]})
    over = make_doc({1: [_w("NOTE: ONE", tops[0]), _w("a", tops[1]), _w("b", tops[2]), _w("c", 60 + 18.1), _w(COURT, 200)]})
    assert len(_texts(_banner(inside))) == 1 and len(_texts(_banner(over))) == 2


def test_the_median_and_not_the_mean_pitch_sets_the_limit():
    # pitches 10, 10, 17.5: the median is 10 (limit 18), the mean 12.5 (limit 22.5); the next line is 20 below
    lines = [_w("NOTE: ONE", 40), _w("a", 50), _w("b", 60), _w("c", 77.5), _w("d", 97.5)]
    assert _texts(_banner(make_doc({1: lines + [_w(COURT, 300)]}))) == ["NOTE: ONE a b c", "d"]


def test_each_notice_has_its_own_page_and_box_rounded_to_two_places():
    md = _banner(make_doc({1: [_w(NOTE, 40.123), _w("NOTE: ANOTHER", 40.123 + PITCH), _w(COURT, 120)]}))
    first, second = md.fields["suppression_banners"].value
    assert first["page"] == 1 and first["bbox"][1] == 40.12
    assert second["bbox"][1] == 54.12 and isinstance(first["bbox"], tuple)


def test_the_banner_box_covers_the_first_notice_and_the_list_box_covers_all_of_them():
    md = _banner(make_doc({1: [_w(NOTE, 40), _w("NOTE: ANOTHER", 40 + PITCH), _w(COURT, 120)]}))
    assert md.fields["suppression_banner"].bbox[3] == 40 + HEIGHT
    assert md.fields["suppression_banners"].bbox[3] == 40 + PITCH + HEIGHT


def test_only_page_one_is_read():
    md = _banner(make_doc({1: [_w(COURT, 40)], 2: [_w(NOTE, 40), _w(COURT, 120)]}))
    assert "suppression_banner" not in md.fields


def test_a_notice_of_two_lines_uses_its_one_pitch_and_not_a_line_height():
    # a pitch of 10 gives a limit of 18; a line height of 13.8 would give 24.8, and the next line is 20 below
    md = _banner(make_doc({1: [_w("NOTE: ONE", 40), _w("two", 50), _w("three", 70), _w(COURT, 200)]}))
    assert _texts(md) == ["NOTE: ONE two", "three"]


def test_the_pitch_is_measured_from_line_tops_and_not_from_their_bottoms():
    small = word("a line set in smaller type than the rest", 113.0, 50, size=6, bold=True)
    doc = make_doc({1: [_w("NOTE: ONE", 40), small, _w("c", 50 + 17), _w(COURT, 200)]})
    assert len(_texts(_banner(doc))) == 1


def test_a_court_phrase_in_the_middle_of_a_line_still_ends_the_banner():
    md = _banner(make_doc({1: [_w("NOTE: ONE", 40), _w("see the case in the High Court of New Zealand", 54), _w("BETWEEN", 90)]}))
    assert _texts(md) == ["NOTE: ONE"]


def test_runs_of_spaces_inside_a_notice_are_collapsed():
    md = _banner(make_doc({1: [_w("NOTE:  two   spaces", 40), _w(COURT, 120)]}))
    assert _texts(md) == ["NOTE: two spaces"]


def test_a_notices_own_box_covers_all_of_its_lines():
    md = _banner(make_doc({1: [_w("NOTE: ONE", 40), _w("a longer second line", 40 + PITCH), _w(COURT, 120)]}))
    (banner,) = md.fields["suppression_banners"].value
    assert banner["bbox"] == (113.0, 40, 113.0 + 20 * 6, 40 + PITCH + HEIGHT)


def test_a_known_lead_on_the_court_line_itself_is_no_banner():
    md = _banner(make_doc({1: [_w("NOTE: IN THE SUPREME COURT OF NEW ZEALAND", 40, bold=False)]}))
    assert "suppression_banner" not in md.fields

