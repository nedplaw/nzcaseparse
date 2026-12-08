from nzcaseparse.footnote_markers import Marker
from nzcaseparse.paragraphs.marker_association import associate_markers
from nzcaseparse.paragraphs.records import MemberLine, Paragraph


def _paragraph(number, members):
    paragraph = Paragraph(number=number, pages=[], boxes=[], text="")
    raw_length = 0
    for page, text, top in members:
        paragraph.members.append(MemberLine(page=page, text=text, bbox=(100.0, top, 300.0, top + 14.0),
                                            char_start=raw_length + (1 if raw_length else 0)))
        raw_length = paragraph.members[-1].char_start + len(text)
    return paragraph


def _marker(number=1, page=1, top=100.0, anchor_text=None, marker_id="m1"):
    return Marker(id=marker_id, number=number, page=page, marker_bbox=(250.0, top, 254.0, top + 9.0),
                  anchor_bbox=None, anchor_text=anchor_text)


def test_a_marker_goes_to_the_paragraph_and_line_it_sits_on():
    first, second = _paragraph("1", [(1, "first paragraph", 100.0)]), _paragraph("2", [(1, "second paragraph", 200.0)])
    marker = _marker(top=201.0, anchor_text="second")
    associate_markers([first, second], [marker])
    assert marker.paragraph == "2" and second.marker_ids == ["m1"] and first.marker_ids == []


def test_the_offset_is_after_the_anchor_text_on_its_line():
    paragraph = _paragraph("1", [(1, "the court held that", 100.0)])
    marker = _marker(top=100.0, anchor_text="court held")
    associate_markers([paragraph], [marker])
    assert marker.char_offset == len("the court held")


def test_the_last_occurrence_of_the_anchor_text_is_used():
    paragraph = _paragraph("1", [(1, "held that the court held", 100.0)])
    marker = _marker(anchor_text="held")
    associate_markers([paragraph], [marker])
    assert marker.char_offset == len("held that the court held")


def test_without_an_anchor_the_offset_is_the_end_of_the_line():
    paragraph = _paragraph("1", [(1, "first line", 100.0), (1, "second line", 120.0)])
    marker = _marker(top=120.0)
    associate_markers([paragraph], [marker])
    assert marker.char_offset == len("first line second line")


def test_an_anchor_not_found_on_the_line_falls_back_to_the_end_of_the_line():
    paragraph = _paragraph("1", [(1, "some text", 100.0)])
    marker = _marker(anchor_text="missing")
    associate_markers([paragraph], [marker])
    assert marker.char_offset == len("some text")


def test_the_offset_counts_in_the_finished_text_not_the_raw_text():
    paragraph = _paragraph("1", [(1, "a hyphen-", 100.0), (1, "ated word  here", 120.0)])
    marker = _marker(top=120.0, anchor_text="word")
    associate_markers([paragraph], [marker])
    # raw "a hyphen-\nated word  here" is "a hyphen-ated word here" once finished
    assert marker.char_offset == len("a hyphen-ated word")


def test_whitespace_collapsed_before_the_marker_shortens_the_offset():
    paragraph = _paragraph("1", [(1, "one    two", 100.0)])
    marker = _marker(anchor_text="two")
    associate_markers([paragraph], [marker])
    assert marker.char_offset == len("one two")


def test_a_marker_on_another_page_is_not_attached():
    paragraph = _paragraph("1", [(1, "text", 100.0)])
    marker = _marker(page=2)
    associate_markers([paragraph], [marker])
    assert marker.paragraph is None and marker.char_offset is None and paragraph.marker_ids == []


def test_a_marker_more_than_6pt_from_every_line_is_not_attached():
    paragraph = _paragraph("1", [(1, "text", 100.0)])
    far = _marker(top=106.5)
    associate_markers([paragraph], [far])
    assert far.paragraph is None


def test_a_marker_exactly_6pt_away_is_attached():
    paragraph = _paragraph("1", [(1, "text", 100.0)])
    near = _marker(top=106.0)
    associate_markers([paragraph], [near])
    assert near.paragraph == "1"


def test_the_nearest_line_wins_and_a_tie_goes_to_the_first():
    paragraph = _paragraph("1", [(1, "upper", 100.0), (1, "lower", 104.0)])
    nearer_lower = _marker(top=103.0)
    tie = _marker(top=102.0, marker_id="m2")
    associate_markers([paragraph], [nearer_lower, tie])
    assert nearer_lower.char_offset == len("upper lower") and tie.char_offset == len("upper")


def test_markers_are_listed_on_their_paragraph_in_order():
    paragraph = _paragraph("1", [(1, "text", 100.0)])
    associate_markers([paragraph], [_marker(marker_id="m1"), _marker(marker_id="m2")])
    assert paragraph.marker_ids == ["m1", "m2"]


def test_no_paragraphs_leave_the_markers_alone():
    marker = _marker()
    associate_markers([], [marker])
    assert marker.paragraph is None


def test_an_anchor_at_the_very_start_of_the_line_gives_the_offset_after_it():
    paragraph = _paragraph("1", [(1, "the court held that", 100.0)])
    marker = _marker(anchor_text="the")
    associate_markers([paragraph], [marker])
    assert marker.char_offset == 3


def test_leading_whitespace_in_the_raw_text_is_not_counted():
    paragraph = _paragraph("1", [(1, "   the court held", 100.0)])
    marker = _marker(anchor_text="court")
    associate_markers([paragraph], [marker])
    assert marker.char_offset == len("the court")


def test_trailing_whitespace_before_the_marker_is_counted():
    paragraph = _paragraph("1", [(1, "the court held", 100.0)])
    marker = _marker(anchor_text="the ")
    associate_markers([paragraph], [marker])
    assert marker.char_offset == len("the ")
