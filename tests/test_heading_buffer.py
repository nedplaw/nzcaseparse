from nzcaseparse.layout import Line
from nzcaseparse.paragraphs.heading_buffer import HeadingBuffer, caps_then_mixed
from tests.factories import word


def _line(text, top=100.0, x0=100.0, page=1, **style):
    return Line(page=page, elements=[word(text, x0, top, page=page, width=200.0, **style)])


# ── caps_then_mixed ──

def test_a_capitals_line_then_a_mixed_one_is_two_headings():
    assert caps_then_mixed("INTRODUCTION", "A brief outline of the cases")


def test_capitals_then_capitals_is_one_heading():
    assert not caps_then_mixed("FLEMING CROSS-APPEAL", "QUESTION (D)")


def test_a_mixed_line_first_is_not_the_pattern():
    assert not caps_then_mixed("Introduction", "A brief outline")
    assert not caps_then_mixed("Introduction", "OUTLINE")


def test_fewer_than_three_letters_is_not_capitals():
    assert not caps_then_mixed("AB", "mixed")
    assert caps_then_mixed("ABC", "mixed")


def test_digits_and_punctuation_are_not_counted_as_letters():
    assert caps_then_mixed("PART 1 - THE LAW", "Mixed")
    assert not caps_then_mixed("1 - 2 - 3", "Mixed")


def test_a_lower_case_letter_breaks_capitals():
    assert not caps_then_mixed("INTRODUCTIOn", "mixed")


def test_the_second_line_with_no_letters_counts_as_not_capitals():
    assert caps_then_mixed("INTRODUCTION", "123")


# ── flush ──

def test_flushing_an_empty_buffer_adds_nothing():
    buffer = HeadingBuffer()
    buffer.flush()
    assert buffer.headings == []


def test_flushing_closes_the_run_into_a_heading_and_empties_the_buffer():
    buffer = HeadingBuffer()
    buffer.start([_line("Background", 100, bold=True), _line("and facts", 114, bold=True)], "bold", True)
    buffer.flush()
    heading = buffer.headings[0]
    assert heading["text"] == "Background and facts"
    assert heading["before_paragraph"] is None
    assert heading["bold_runs"]
    assert buffer.lines == [] and buffer.style is None and buffer.from_structure_only is False


def test_a_run_wholly_inside_the_table_of_contents_is_dropped():
    buffer = HeadingBuffer([(1, (90.0, 95.0, 400.0, 130.0))])
    buffer.start([_line("Background", 100), _line("and facts", 114)], "bold")
    buffer.flush()
    assert buffer.headings == []
    assert buffer.lines == []


def test_a_run_with_one_line_outside_the_table_of_contents_is_kept():
    buffer = HeadingBuffer([(1, (90.0, 95.0, 400.0, 120.0))])
    buffer.start([_line("Background", 100), _line("and facts", 200)], "bold")
    buffer.flush()
    assert len(buffer.headings) == 1


def test_a_toc_box_on_another_page_does_not_count():
    buffer = HeadingBuffer([(2, (90.0, 95.0, 400.0, 130.0))])
    buffer.start([_line("Background", 100)], "bold")
    buffer.flush()
    assert len(buffer.headings) == 1


def test_in_toc_is_false_with_no_boxes():
    assert not HeadingBuffer().in_toc(_line("Background"))
    assert not HeadingBuffer(None).in_toc(_line("Background"))


# ── start ──

def test_starting_a_run_closes_the_one_before():
    buffer = HeadingBuffer()
    buffer.start([_line("First", 100)], "bold")
    buffer.start([_line("Second", 200)], "italic", True)
    assert [h["text"] for h in buffer.headings] == ["First"]
    assert buffer.style == "italic" and buffer.from_structure_only is True
    assert [line.text for line in buffer.lines] == ["Second"]


def test_start_copies_the_lines_it_is_given():
    lines = [_line("First", 100)]
    buffer = HeadingBuffer()
    buffer.start(lines, "bold")
    buffer.append(_line("more", 114))
    assert len(lines) == 1


# ── continues ──

def _open(style="bold", **kw):
    buffer = HeadingBuffer()
    buffer.start([_line("Second ground of appeal: did the", 100, **{style: True})], style)
    return buffer


def test_a_line_in_the_same_style_and_left_edge_continues_the_run():
    assert _open().continues(_line("decision maker give", 114), "bold")


def test_a_different_style_starts_a_new_heading():
    assert not _open().continues(_line("decision maker give", 114), "italic")


def test_a_left_edge_a_point_or_more_away_starts_a_new_heading():
    assert _open().continues(_line("x", 114, x0=100.9), "bold")
    assert not _open().continues(_line("x", 114, x0=101.0), "bold")
    assert not _open().continues(_line("x", 114, x0=99.0), "bold")


def test_the_left_edge_is_compared_with_the_last_line_not_the_first():
    buffer = _open()
    buffer.append(_line("more", 114, x0=100.8))
    assert buffer.continues(_line("x", 128, x0=101.5), "bold")


def test_capitals_then_mixed_case_is_not_a_continuation():
    buffer = HeadingBuffer()
    buffer.start([_line("INTRODUCTION", 100, bold=True)], "bold")
    assert not buffer.continues(_line("A brief outline", 114), "bold")


def test_capitals_are_tested_on_the_last_line_not_the_first():
    buffer = HeadingBuffer()
    buffer.start([_line("Introduction to the", 100, bold=True)], "bold")
    buffer.append(_line("SECOND PART", 114, bold=True))
    assert not buffer.continues(_line("Mixed again", 128), "bold")


# ── append ──

def test_appending_extends_the_run_and_keeps_the_structure_flag_once_set():
    buffer = _open()
    buffer.append(_line("more", 114), True)
    buffer.append(_line("again", 128), False)
    assert [line.text for line in buffer.lines][-2:] == ["more", "again"]
    assert buffer.from_structure_only is True


def test_appending_without_the_flag_leaves_it_false():
    buffer = _open()
    buffer.append(_line("more", 114))
    assert buffer.from_structure_only is False


# ── set_following_paragraph ──

def test_headings_with_no_paragraph_yet_get_the_number():
    buffer = HeadingBuffer()
    buffer.start([_line("First", 100)], "bold")
    buffer.start([_line("Second", 200)], "bold")
    buffer.flush()
    buffer.set_following_paragraph("1")
    buffer.start([_line("Third", 300)], "bold")
    buffer.flush()
    buffer.set_following_paragraph("9")
    assert [h["before_paragraph"] for h in buffer.headings] == ["1", "1", "9"]


# ── add_closed ──

def test_add_closed_records_one_line_as_a_heading_at_once():
    buffer = HeadingBuffer()
    buffer.add_closed(_line("Introduction"))
    assert [heading["text"] for heading in buffer.headings] == ["Introduction"]
    assert buffer.lines == []


def test_add_closed_first_closes_an_open_run():
    buffer = HeadingBuffer()
    buffer.start([_line("Background", top=50.0, bold=True)], "bold")
    buffer.add_closed(_line("Introduction"))
    assert [heading["text"] for heading in buffer.headings] == ["Background", "Introduction"]


def test_add_closed_drops_a_line_that_is_a_table_of_contents_row():
    buffer = HeadingBuffer(toc_boxes=[(1, (90.0, 90.0, 310.0, 120.0))])
    buffer.add_closed(_line("Introduction"))
    assert buffer.headings == []
