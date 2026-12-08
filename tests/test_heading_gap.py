from nzcaseparse.layout import Line
from nzcaseparse.paragraphs.heading_gap import gap_anomalous_heading
from nzcaseparse.paragraphs.records import MemberLine, Paragraph
from tests.factories import word

MARGIN = 100.0
PITCH = 20.0
ENTRIES = {"thefirstelement", "solicitors", "copyto"}


def _paragraph(*tops, page=1, heights=None):
    paragraph = Paragraph(number="1", pages=[], boxes=[], text="")
    for index, top in enumerate(tops):
        height = heights[index] if heights else 12.0
        paragraph.members.append(MemberLine(
            page=page, text="prose", bbox=(MARGIN, top, 400.0, top + height), char_start=0))
    return paragraph


def _line(text, top, x0=MARGIN, page=1):
    return Line(page=page, elements=[word(text, x0, top, page=page)])


def _anomalous(paragraph, line, entries=ENTRIES, margin=MARGIN):
    return gap_anomalous_heading(paragraph, line, margin, entries)


def test_a_toc_heading_after_a_large_gap_is_anomalous():
    assert _anomalous(_paragraph(100, 120, 140), _line("The first element", 140 + 2 * PITCH))


def test_an_ordinary_gap_is_not_anomalous():
    assert not _anomalous(_paragraph(100, 120, 140), _line("The first element", 160))


def test_a_gap_of_exactly_one_point_eight_pitches_is_not_anomalous():
    assert not _anomalous(_paragraph(100, 120, 140), _line("The first element", 140 + 36))


def test_a_gap_just_over_one_point_eight_pitches_is_anomalous():
    assert _anomalous(_paragraph(100, 120, 140), _line("The first element", 140 + 36.5))


def test_no_table_of_contents_means_never_anomalous():
    assert not _anomalous(_paragraph(100, 120, 140), _line("The first element", 200), entries=set())


def test_a_line_the_toc_does_not_list_is_not_anomalous():
    assert not _anomalous(_paragraph(100, 120, 140), _line("Resumed prose", 200))


def test_the_match_ignores_case_trailing_colon_and_a_pinpoint():
    paragraph = _paragraph(100, 120, 140)
    assert _anomalous(paragraph, _line("THE FIRST ELEMENT: [14]", 200))


def test_a_heading_indented_over_the_tolerance_is_not_anomalous():
    paragraph = _paragraph(100, 120, 140)
    assert not _anomalous(paragraph, _line("The first element", 200, x0=MARGIN + 25.1))


def test_a_heading_exactly_at_the_indent_tolerance_is_anomalous():
    paragraph = _paragraph(100, 120, 140)
    assert _anomalous(paragraph, _line("The first element", 200, x0=MARGIN + 25.0))


def test_a_solicitors_label_is_left_for_the_solicitors_split():
    assert not _anomalous(_paragraph(100, 120, 140), _line("Solicitors:", 200))


def test_a_copy_to_label_is_left_for_the_solicitors_split():
    assert not _anomalous(_paragraph(100, 120, 140), _line("Copy to:", 200))


def test_fewer_than_two_members_on_the_page_gives_no_pitch():
    assert not _anomalous(_paragraph(140), _line("The first element", 300))
    assert not _anomalous(_paragraph(), _line("The first element", 300))


def test_two_members_are_enough():
    assert _anomalous(_paragraph(120, 140), _line("The first element", 200))


def test_members_on_other_pages_do_not_count():
    paragraph = _paragraph(100, 120, 140, page=1)
    assert not _anomalous(paragraph, _line("The first element", 200, page=2))


def test_other_pages_members_do_not_mix_into_the_pitch():
    paragraph = _paragraph(100, 110, page=1)
    paragraph.members.extend(_paragraph(300, 320, page=2).members)
    assert _anomalous(paragraph, _line("The first element", 360, page=2))


def test_the_smallest_pitch_is_the_typical_one_not_the_last():
    # a list's wrap pitch is 20, its item-to-item pitch 38; a heading 38 below the last member is anomalous
    paragraph = _paragraph(100, 120, 158)
    assert _anomalous(paragraph, _line("The first element", 158 + 38))


def test_the_gap_is_measured_from_the_last_member_not_the_largest_top():
    paragraph = _paragraph(100, 120, 140)
    assert not _anomalous(paragraph, _line("The first element", 140 + 30))


def test_members_with_the_same_top_give_no_pitch():
    assert not _anomalous(_paragraph(120, 120), _line("The first element", 300))


def test_pitch_is_top_to_top_not_bottom_to_bottom():
    # tops 20 apart; the bottoms, with these heights, are 68 and 40 apart
    paragraph = _paragraph(100, 120, 140, heights=[12, 60, 80])
    assert _anomalous(paragraph, _line("The first element", 140 + 50))
