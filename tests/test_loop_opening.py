from nzcaseparse.calibrate import calibrate
from nzcaseparse.layout import Line
from nzcaseparse.paragraphs.heading_buffer import HeadingBuffer
from nzcaseparse.paragraphs.loop_context import LoopContext
from nzcaseparse.paragraphs.loop_opening import read_opening
from nzcaseparse.paragraphs.paragraph_text import append_line
from nzcaseparse.paragraphs.records import Paragraph
from tests.factories import filler_body_words, make_doc, word

MARGIN = 100.0
BANNER = (1, (50.0, 50.0, 500.0, 80.0))


def _line(text, top, x0=MARGIN, bold=False, size=12.0, width=200.0):
    return Line(page=1, elements=[word(text, x0, top, bold=bold, size=size, width=width)])


def _open_paragraph(number="1", *texts):
    paragraph = Paragraph(number=number, pages=[], boxes=[], text="")
    for n, text in enumerate(texts or ("Opening text here.",)):
        append_line(paragraph, _line(text, 10 + 14 * n), text)
    return paragraph


def _buffer_with_heading():
    buffer = HeadingBuffer()
    buffer.start([_line("Background", 200, bold=True)], "bold")
    return buffer


def _read(lines, index=0, current=None, buffer=None, order=(), suppression=(), reasons=()):
    doc = make_doc({1: filler_body_words() + [e for line in lines for e in line.elements]})
    context = LoopContext(
        doc=doc, lines=lines, thresholds=calibrate(doc), body_margin=MARGIN, toc_norm_set=set(),
        order_banner_boxes=list(order), suppression_banner_boxes=list(suppression),
        reasons_header_boxes=list(reasons))
    buffer = buffer or HeadingBuffer()
    return read_opening(index, context, buffer, current), buffer


# ── order banner ──

def test_a_line_inside_the_order_banner_is_skipped_before_a_paragraph_opens():
    opening, _ = _read([_line("[1] Whether the decision", 60)], order=[BANNER])
    assert opening.consumed
    assert opening.paragraph is None


def test_the_order_banner_skip_leaves_the_open_heading_run_alone():
    opening, buffer = _read([_line("B", 60)], order=[BANNER], buffer=_buffer_with_heading())
    assert opening.consumed
    assert [line.text for line in buffer.lines] == ["Background"]
    assert buffer.headings == []


def test_a_line_outside_the_order_banner_is_not_skipped():
    opening, _ = _read([_line("Some front matter", 300)], order=[BANNER])
    assert not opening.consumed


def test_the_order_banner_is_ignored_once_a_paragraph_is_open():
    opening, _ = _read([_line("Some text", 60)], order=[BANNER], current=_open_paragraph())
    assert not opening.consumed


# ── suppression banner ──

def test_a_line_inside_a_suppression_banner_is_skipped_even_when_it_starts_with_a_marker():
    opening, _ = _read([_line("[68] OF THE JUDGMENT OF THE COURT", 60)], suppression=[BANNER])
    assert opening.consumed
    assert opening.paragraph is None


def test_a_suppression_banner_line_closes_the_open_heading_run():
    opening, buffer = _read([_line("NOTE", 60)], suppression=[BANNER], buffer=_buffer_with_heading())
    assert opening.consumed
    assert buffer.lines == []
    assert [heading["text"] for heading in buffer.headings] == ["Background"]


def test_a_line_outside_the_suppression_banner_is_not_skipped():
    opening, _ = _read([_line("Some front matter", 300)], suppression=[BANNER])
    assert not opening.consumed


def test_the_suppression_banner_is_ignored_once_a_paragraph_is_open():
    opening, _ = _read([_line("Some text", 60)], suppression=[BANNER], current=_open_paragraph())
    assert not opening.consumed


# ── contents furniture and reasons headers inside a paragraph ──

def test_a_para_no_header_after_a_paragraph_has_opened_is_skipped_and_closes_the_run():
    opening, buffer = _read([_line("Para No", 300)], current=_open_paragraph(), buffer=_buffer_with_heading())
    assert opening.consumed
    assert opening.paragraph is None
    assert [heading["text"] for heading in buffer.headings] == ["Background"]


def test_a_table_of_contents_title_with_its_column_header_is_skipped():
    opening, _ = _read([_line("Table of Contents Para No.", 300)], current=_open_paragraph())
    assert opening.consumed


def test_a_bare_table_of_contents_title_is_skipped():
    opening, _ = _read([_line("TABLE OF CONTENTS", 300)], current=_open_paragraph())
    assert opening.consumed


def test_a_table_of_contents_title_with_more_text_is_not_skipped_here():
    opening, _ = _read([_line("Table of Contents of the Act", 300)], current=_open_paragraph())
    assert not opening.consumed


def test_a_para_no_header_before_a_paragraph_opens_is_not_skipped_here():
    opening, _ = _read([_line("Para No", 300)])
    assert not opening.consumed


def test_a_table_of_contents_title_before_a_paragraph_opens_is_not_skipped_here():
    opening, _ = _read([_line("Table of Contents", 300)])
    assert not opening.consumed


def test_a_line_inside_a_reasons_header_box_is_skipped_and_closes_the_run():
    opening, buffer = _read(
        [_line("(Given by Elias CJ)", 60)], current=_open_paragraph(), reasons=[BANNER],
        buffer=_buffer_with_heading())
    assert opening.consumed
    assert opening.paragraph is None
    assert [heading["text"] for heading in buffer.headings] == ["Background"]


def test_a_reasons_header_box_is_ignored_before_a_paragraph_opens():
    opening, _ = _read([_line("(Given by Elias CJ)", 60)], reasons=[BANNER])
    assert not opening.consumed


def test_a_line_outside_the_reasons_header_box_is_not_skipped():
    opening, _ = _read([_line("Some text", 300)], current=_open_paragraph(), reasons=[BANNER])
    assert not opening.consumed


# ── opening a paragraph ──

def test_a_marker_at_body_size_opens_a_paragraph_with_the_rest_of_the_line_as_text():
    opening, _ = _read([_line("[1] The appeal is allowed.", 100)])
    assert opening.consumed
    paragraph = opening.paragraph
    assert paragraph.number == "1"
    assert [member.text for member in paragraph.members] == ["The appeal is allowed."]
    assert paragraph.pages == [1]


def test_the_opening_line_keeps_all_its_spans():
    opening, _ = _read([_line("[1] The appeal is allowed.", 100)])
    assert len(opening.paragraph.members[0].elements) == 1


def test_a_marker_with_nothing_after_it_opens_a_paragraph_with_no_members():
    opening, _ = _read([_line("[1]", 100)])
    assert opening.paragraph.number == "1"
    assert opening.paragraph.members == []


def test_opening_a_paragraph_closes_the_open_heading_run():
    opening, buffer = _read([_line("[1] The appeal.", 300)], buffer=_buffer_with_heading())
    assert opening.paragraph is not None
    assert buffer.lines == []
    assert [heading["text"] for heading in buffer.headings] == ["Background"]


def test_opening_a_paragraph_gives_its_number_to_every_heading_still_without_one():
    buffer = HeadingBuffer()
    buffer.headings.append({"text": "Earlier", "before_paragraph": "7"})
    buffer.headings.append({"text": "Pending", "before_paragraph": None})
    buffer.start([_line("Background", 200, bold=True)], "bold")
    _read([_line("[1] The appeal.", 300)], buffer=buffer)
    assert [heading["before_paragraph"] for heading in buffer.headings] == ["7", "1", "1"]


def test_a_judge_led_first_paragraph_opens_before_any_paragraph_is_open():
    opening, _ = _read([_line("TIPPING J. [1] This appeal concerns costs.", 100)])
    assert opening.paragraph.number == "1"
    assert [member.text for member in opening.paragraph.members] == ["This appeal concerns costs."]


def test_a_judge_led_marker_is_not_tried_once_a_paragraph_is_open():
    opening, _ = _read([_line("TIPPING J. [1] This appeal concerns costs.", 100)], current=_open_paragraph())
    assert not opening.consumed


def test_a_judge_led_row_with_nothing_after_the_marker_does_not_open_a_paragraph():
    opening, _ = _read([_line("Elias CJ [1]", 100)])
    assert not opening.consumed


def test_a_marker_set_at_footnote_size_does_not_open_a_paragraph():
    opening, buffer = _read([_line("[33] Although the Judge", 100, size=10.0)], buffer=_buffer_with_heading())
    assert not opening.consumed
    assert [line.text for line in buffer.lines] == ["Background"]


def test_a_backward_reference_wrapped_onto_its_own_line_does_not_open_a_paragraph():
    lines = [_line("[3] The first.", 10), _line("[5] second.", 24), _line("[2] above.", 38)]
    opening, _ = _read(lines, index=2, current=_open_paragraph("5"))
    assert not opening.consumed


def test_the_next_number_after_the_open_paragraph_opens_one():
    lines = [_line("[1] The first.", 10), _line("[2] The second.", 100)]
    opening, _ = _read(lines, index=1, current=_open_paragraph("1"))
    assert opening.paragraph.number == "2"


def test_a_quotations_own_number_set_right_of_the_margin_does_not_open_a_paragraph():
    lines = [_line("[9] Quoted from the statute.", 100, x0=MARGIN + 30)]
    opening, _ = _read(lines, current=_open_paragraph("5"))
    assert not opening.consumed


def test_the_same_indented_number_opens_a_paragraph_when_none_is_open():
    opening, _ = _read([_line("[1] Quoted from the statute.", 100, x0=MARGIN + 30)])
    assert opening.paragraph is not None


def test_a_marker_not_opening_a_paragraph_leaves_the_run_alone_and_is_not_consumed():
    opening, buffer = _read([_line("An ordinary line", 100)], buffer=_buffer_with_heading())
    assert not opening.consumed
    assert opening.paragraph is None
    assert [line.text for line in buffer.lines] == ["Background"]
