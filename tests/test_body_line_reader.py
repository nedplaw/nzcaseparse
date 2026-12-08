from nzcaseparse.calibrate import calibrate
from nzcaseparse.layout import Line
from nzcaseparse.paragraphs.body_line_reader import read_body_line
from nzcaseparse.paragraphs.heading_buffer import HeadingBuffer
from nzcaseparse.paragraphs.loop_context import LoopContext
from nzcaseparse.paragraphs.paragraph_text import append_line
from nzcaseparse.paragraphs.records import Paragraph
from nzcaseparse.paragraphs.toc_matching import normalize_heading
from tests.factories import filler_body_words, make_doc, word

MARGIN = 100.0


def _line(text, top, x0=MARGIN, bold=False, italic=False, size=12.0, width=200.0):
    return Line(page=1, elements=[word(text, x0, top, bold=bold, italic=italic, size=size, width=width)])


def _heading(text, top, x0=MARGIN, size=12.0):
    return _line(text, top, x0=x0, bold=True, size=size)


def _paragraph(*texts):
    """An open paragraph whose members sit at tops 10, 24, 38 ... (a 14pt pitch)."""
    paragraph = Paragraph(number="1", pages=[], boxes=[], text="")
    for n, text in enumerate(texts):
        append_line(paragraph, _line(text, 10 + 14 * n), text)
    return paragraph


def _read(lines, index, toc=(), current=None, buffer=None, summary_spans=None, toc_words=(), toc_boxes=None):
    doc = make_doc({1: filler_body_words() + [e for line in lines for e in line.elements]})
    context = LoopContext(
        doc=doc, lines=lines, thresholds=calibrate(doc), body_margin=MARGIN, toc_norm_set=set(toc),
        summary_spans=summary_spans, toc_word_lists=[list(words) for words in toc_words])
    current = current or _paragraph("Opening text here.")
    buffer = buffer or HeadingBuffer(toc_boxes)
    skipped = read_body_line(index, context, buffer, current)
    return skipped, current, buffer


def _member_texts(paragraph):
    return [member.text for member in paragraph.members]


# ── furniture ──

def test_table_of_contents_furniture_is_skipped_and_keeps_the_open_run():
    buffer = HeadingBuffer()
    buffer.start([_heading("Background", 60)], "bold")
    skipped, current, buffer = _read([_line("Table of Contents", 100)], 0, buffer=buffer)
    assert skipped == 0
    assert _member_texts(current) == ["Opening text here."]
    assert [line.text for line in buffer.lines] == ["Background"]


def test_a_judge_header_is_furniture_and_closes_the_open_run():
    buffer = HeadingBuffer()
    buffer.start([_heading("Background", 60)], "bold")
    skipped, current, buffer = _read([_line("ELIAS CJ", 100)], 0, buffer=buffer)
    assert skipped == 0
    assert _member_texts(current) == ["Opening text here."]
    assert buffer.lines == []
    assert [heading["text"] for heading in buffer.headings] == ["Background"]


def test_a_judge_header_whose_writer_wraps_takes_the_next_line_too():
    lines = [_line("TIPPING AND MCGRATH JJ (DELIVERED BY WILLIAM", 100), _line("YOUNG J)", 114)]
    skipped, current, _ = _read(lines, 0)
    assert skipped == 1
    assert _member_texts(current) == ["Opening text here."]


def test_a_judge_header_takes_the_given_by_line_under_it():
    lines = [_line("ELIAS CJ", 100), _line("(Given by Elias CJ)", 114)]
    skipped, current, _ = _read(lines, 0)
    assert skipped == 1
    assert _member_texts(current) == ["Opening text here."]


def test_a_judge_header_followed_by_prose_takes_nothing_more():
    lines = [_line("ELIAS CJ", 100), _line("The appeal is allowed.", 114)]
    skipped, _, _ = _read(lines, 0)
    assert skipped == 0


def test_a_judge_header_last_in_the_document_takes_nothing_more():
    skipped, _, _ = _read([_line("ELIAS CJ", 100)], 0)
    assert skipped == 0


# ── table-of-contents rows ──

def test_a_table_of_contents_row_is_skipped_and_closes_the_run():
    buffer = HeadingBuffer()
    buffer.start([_heading("Background", 60)], "bold")
    skipped, current, buffer = _read([_line("Introduction [5]", 100)], 0, toc=["introduction"], buffer=buffer)
    assert skipped == 0
    assert _member_texts(current) == ["Opening text here."]
    assert buffer.lines == []


def test_a_wrapped_table_of_contents_row_takes_its_following_lines():
    lines = [_line("The relevant policies and their", 100), _line("consequences [373]", 114)]
    skipped, current, _ = _read(lines, 0, toc=["therelevantpoliciesandtheirconsequences"])
    assert skipped == 1
    assert _member_texts(current) == ["Opening text here."]


def test_a_row_is_not_looked_for_without_a_table_of_contents():
    _, current, _ = _read([_line("Introduction [5]", 100)], 0)
    assert _member_texts(current) == ["Opening text here.", "Introduction [5]"]


def test_a_line_that_echoes_a_heading_without_a_pinpoint_is_not_a_row():
    _, current, _ = _read([_line("Introduction", 100)], 0, toc=["introduction"])
    assert _member_texts(current) == ["Opening text here.", "Introduction"]


# ── a styled heading-shaped line: with no table of contents ──

def test_a_flush_bold_line_is_a_heading_when_there_is_no_table_of_contents():
    skipped, current, buffer = _read([_heading("Background", 100)], 0)
    assert skipped == 0
    assert [line.text for line in buffer.lines] == ["Background"]
    assert _member_texts(current) == ["Opening text here."]
    assert not buffer.from_structure_only


def test_a_lower_case_line_is_prose_when_it_would_open_a_heading():
    _, current, buffer = _read([_heading("and so the appeal", 100)], 0)
    assert buffer.lines == []
    assert _member_texts(current) == ["Opening text here.", "and so the appeal"]
    assert not current.members[-1].quote_heading


def test_a_lower_case_line_continues_an_open_heading():
    first = _heading("Second ground of appeal: did the decision maker give", 100)
    second = _heading("consideration to the principles of the Treaty?", 114)
    _, _, buffer = _read([first, second], 1, buffer=_started([first]))
    assert [line.text for line in buffer.lines] == [first.text, second.text]


def _started(lines, style="bold", from_structure_only=False):
    buffer = HeadingBuffer()
    buffer.start(lines, style, from_structure_only)
    return buffer


def test_a_second_bold_line_at_the_same_edge_joins_the_run():
    first, second = _heading("Facts of the", 100), _heading("Court of Appeal", 114)
    _, _, buffer = _read([first, second], 1, buffer=_started([first]))
    assert len(buffer.lines) == 2


def test_a_change_of_style_starts_a_new_heading():
    first = _heading("Background", 100)
    second = _line("Climate change", 114, italic=True)
    _, _, buffer = _read([first, second], 1, buffer=_started([first]))
    assert [line.text for line in buffer.lines] == ["Climate change"]
    assert [heading["text"] for heading in buffer.headings] == ["Background"]


def test_a_line_inside_a_summary_of_reasons_is_trusted_on_structure_even_with_a_table_of_contents():
    spans = [(1, 0.0, 1, 500.0)]
    _, _, buffer = _read([_heading("First ground", 100)], 0, toc=["something else"], summary_spans=spans)
    assert [line.text for line in buffer.lines] == ["First ground"]
    assert not buffer.from_structure_only


# ── a styled heading-shaped line: with a table of contents ──

def test_a_line_the_contents_list_is_a_heading_and_is_not_marked_structure_only():
    _, _, buffer = _read([_heading("Background", 100)], 0, toc=["background"])
    assert [line.text for line in buffer.lines] == ["Background"]
    assert not buffer.from_structure_only


def test_a_wrapped_entry_is_captured_whole_and_its_lines_skipped():
    lines = [_heading("Alpha", 100), _heading("beta", 114)]
    skipped, _, buffer = _read(lines, 0, toc=["alphabeta"])
    assert skipped == 1
    assert [line.text for line in buffer.lines] == ["Alpha", "beta"]


def test_a_near_match_uses_the_word_lists():
    lines = [_heading("The appeal now", 100)]
    skipped, _, buffer = _read(lines, 0, toc=["unrelated"], toc_words=[["the", "appeal"]])
    assert [line.text for line in buffer.lines] == ["The appeal now"]
    assert buffer.from_structure_only is False


def test_a_line_not_in_the_contents_list_is_a_heading_by_structure_alone():
    _, _, buffer = _read([_heading("Wording that differs", 100)], 0, toc=["background"])
    assert [line.text for line in buffer.lines] == ["Wording that differs"]
    assert buffer.from_structure_only


def test_structure_alone_is_refused_when_the_line_above_is_an_unfinished_heading_shaped_line():
    above = _heading("Environmental Defence Society", 86)
    line = _heading("Inc v King Salmon", 100)
    _, current, buffer = _read([above, line], 1, toc=["background"])
    assert buffer.lines == []
    assert _member_texts(current)[-1] == "Inc v King Salmon"
    assert not current.members[-1].quote_heading


def test_a_line_above_ending_in_a_bracket_is_finished():
    above = _heading("Conclusion [249]", 86)
    line = _heading("Wording that differs", 100)
    _, _, buffer = _read([above, line], 1, toc=["background"])
    assert [text.text for text in buffer.lines] == ["Wording that differs"]


def test_a_line_above_ending_a_sentence_is_finished():
    above = _heading("It ended.", 86)
    _, _, buffer = _read([above, _heading("Wording that differs", 100)], 1, toc=["background"])
    assert len(buffer.lines) == 1


def test_a_line_above_that_is_not_flush_is_ignored():
    above = _heading("Environmental Defence Society", 86, x0=MARGIN + 40)
    _, _, buffer = _read([above, _heading("Wording that differs", 100)], 1, toc=["background"])
    assert len(buffer.lines) == 1


def test_the_line_above_is_not_looked_at_while_a_run_is_open():
    above = _heading("Environmental Defence Society", 86)
    line = _heading("inc v King Salmon", 100)
    _, _, buffer = _read([above, line], 1, toc=["background"], buffer=_started([above]))
    assert [item.text for item in buffer.lines] == [above.text, line.text]


def test_the_first_line_of_the_document_has_no_line_above():
    _, _, buffer = _read([_heading("Wording that differs", 100)], 0, toc=["background"])
    assert len(buffer.lines) == 1


def test_a_contents_match_of_one_line_that_opens_lower_case_is_prose():
    # Known quirk: a single-line exact match counts as structure-only for the lower-case guard.
    _, current, buffer = _read([_heading("the second ground", 100)], 0, toc=["thesecondground"])
    assert buffer.lines == []
    assert _member_texts(current)[-1] == "the second ground"


def test_an_upper_case_line_does_not_join_a_structure_only_run():
    first, second = _heading("Appendix One: costs", 100), _heading("Appendix Two: tables", 114)
    buffer = _started([first], from_structure_only=True)
    _, _, buffer = _read([first, second], 1, toc=["background"], buffer=buffer)
    assert [line.text for line in buffer.lines] == ["Appendix Two: tables"]
    assert [heading["text"] for heading in buffer.headings] == ["Appendix One: costs"]


def test_a_lower_case_line_joins_a_structure_only_run():
    first, second = _heading("Did the decision maker give", 100), _heading("adequate consideration?", 114)
    buffer = _started([first], from_structure_only=True)
    _, _, buffer = _read([first, second], 1, toc=["background"], buffer=buffer)
    assert len(buffer.lines) == 2
    assert buffer.from_structure_only


def test_a_structure_only_line_does_not_join_a_confirmed_run_when_upper_case():
    first, second = _heading("Appendix One", 100), _heading("Wording that differs", 114)
    _, _, buffer = _read([first, second], 1, toc=["appendixone"], buffer=_started([first]))
    assert [line.text for line in buffer.lines] == ["Wording that differs"]


def test_a_confirmed_run_takes_an_upper_case_line_when_neither_is_structure_only():
    first, second = _heading("Appendix One", 100), _heading("Appendix Two", 114)
    _, _, buffer = _read([first, second], 1, toc=["appendixone", "appendixtwo"], buffer=_started([first]))
    assert len(buffer.lines) == 2


# ── a styled heading-shaped line that is not a heading ──

def test_an_indented_bold_line_is_a_quoted_sub_heading():
    skipped, current, buffer = _read([_heading("Permissive considerations", 100, x0=MARGIN + 40)], 0)
    assert skipped == 0
    assert buffer.lines == []
    assert _member_texts(current)[-1] == "Permissive considerations"
    assert current.members[-1].quote_heading


def test_a_bold_line_set_at_footnote_size_is_a_table_cell_or_quote_heading():
    _, current, buffer = _read([_heading("GRAHAM", 100, size=10.0)], 0)
    assert buffer.lines == []
    assert current.members[-1].quote_heading


def test_a_styled_line_that_is_not_a_heading_closes_an_open_run_first():
    first = _heading("Background", 100)
    _, current, buffer = _read([first, _heading("Permissive", 114, x0=MARGIN + 40)], 1, buffer=_started([first]))
    assert buffer.lines == []
    assert [heading["text"] for heading in buffer.headings] == ["Background"]
    assert current.members[-1].quote_heading


# ── the closing line of a quoted sub-heading ──

def _quoted_heading_paragraph():
    paragraph = _paragraph("Opening text here.")
    append_line(paragraph, _heading("1. Whether the Court of Appeal", 24, x0=MARGIN + 40), "1. Whether the Court of Appeal",
                quote_heading=True)
    return paragraph


def test_a_bold_line_ending_a_sentence_closes_the_quoted_run():
    line = _heading("ingredients of the offence.", 38, x0=MARGIN + 40)
    skipped, current, _ = _read([line], 0, current=_quoted_heading_paragraph())
    assert skipped == 0
    assert current.members[-1].text == "ingredients of the offence."
    assert current.members[-1].quote_heading


def test_a_closing_line_does_not_flush_an_open_run():
    first = _heading("Background", 10)
    line = _heading("ingredients of the offence.", 38, x0=MARGIN + 40)
    _, _, buffer = _read([line], 0, current=_quoted_heading_paragraph(), buffer=_started([first]))
    assert [item.text for item in buffer.lines] == ["Background"]


def test_a_line_at_another_indent_does_not_close_the_run():
    line = _heading("ingredients of the offence.", 38, x0=MARGIN)
    _, current, _ = _read([line], 0, current=_quoted_heading_paragraph())
    assert not current.members[-1].quote_heading


def test_a_line_in_another_style_does_not_close_the_run():
    line = _line("ingredients of the offence.", 38, x0=MARGIN + 40, italic=True)
    _, current, _ = _read([line], 0, current=_quoted_heading_paragraph())
    assert not current.members[-1].quote_heading


def test_a_long_line_does_not_close_the_run():
    line = _heading("x" * 101 + ".", 38, x0=MARGIN + 40)
    _, current, _ = _read([line], 0, current=_quoted_heading_paragraph())
    assert not current.members[-1].quote_heading


def test_a_quoted_run_needs_the_last_member_to_be_a_quote_heading():
    line = _heading("ingredients of the offence.", 38, x0=MARGIN)
    _, current, _ = _read([line], 0, current=_paragraph("Opening text here."))
    assert not current.members[-1].quote_heading


# ── a heading found by its gap ──

def test_an_unstyled_contents_entry_after_a_gap_is_a_heading():
    current = _paragraph("First line of prose.", "Second line of prose.")
    skipped, current, buffer = _read([_line("Alpha", 120)], 0, toc=["alpha"], current=current)
    assert skipped == 0
    assert [heading["text"] for heading in buffer.headings] == ["Alpha"]
    assert _member_texts(current) == ["First line of prose.", "Second line of prose."]


def test_the_gap_heading_closes_an_open_run_first():
    current = _paragraph("First line of prose.", "Second line of prose.")
    _, _, buffer = _read([_line("Alpha", 120)], 0, toc=["alpha"], current=current, buffer=_started([
        _heading("Background", 5)]))
    assert [heading["text"] for heading in buffer.headings] == ["Background", "Alpha"]


def test_a_contents_entry_with_no_gap_is_prose():
    current = _paragraph("First line of prose.", "Second line of prose.")
    _, current, buffer = _read([_line("Alpha", 40)], 0, toc=["alpha"], current=current)
    assert buffer.headings == []
    assert _member_texts(current)[-1] == "Alpha"


def test_a_long_unstyled_line_after_a_gap_is_not_a_gap_heading():
    current = _paragraph("First line of prose.", "Second line of prose.")
    long_text = ("Alpha " * 20).strip()
    _, current, buffer = _read([_line(long_text, 120)], 0, toc=[normalize_heading(long_text)], current=current)
    assert buffer.headings == []


# ── prose ──

def test_an_ordinary_line_is_added_to_the_paragraph():
    skipped, current, buffer = _read([_line("More of the reasons.", 100)], 0)
    assert skipped == 0
    assert _member_texts(current) == ["Opening text here.", "More of the reasons."]
    assert buffer.headings == []


def test_an_ordinary_line_closes_an_open_run():
    first = _heading("Background", 100)
    _, _, buffer = _read([first, _line("More of the reasons.", 114)], 1, buffer=_started([first]))
    assert buffer.lines == []
    assert [heading["text"] for heading in buffer.headings] == ["Background"]


def test_an_italic_case_name_with_a_sentence_end_is_prose():
    _, current, buffer = _read([_line("Smith v Jones.", 100, italic=True)], 0)
    assert buffer.lines == []
    assert _member_texts(current)[-1] == "Smith v Jones."


# ── cases found by mutation ──

def test_a_line_above_ending_in_a_question_mark_is_finished():
    above = _heading("Was it so?", 86)
    _, _, buffer = _read([above, _heading("Wording that differs", 100)], 1, toc=["background"])
    assert len(buffer.lines) == 1


def test_a_column_header_word_at_the_right_is_furniture():
    skipped, current, _ = _read([_line("Para", 100, x0=400.0)], 0)
    assert skipped == 0
    assert _member_texts(current) == ["Opening text here."]


def test_an_entry_that_ends_in_a_full_stop_after_a_gap_is_prose():
    current = _paragraph("First line of prose.", "Second line of prose.")
    _, current, buffer = _read([_line("Alpha.", 120)], 0, toc=["alpha"], current=current)
    assert buffer.headings == []
    assert _member_texts(current)[-1] == "Alpha."


def test_a_bold_line_at_exactly_the_apparatus_size_is_not_a_heading():
    ceiling = calibrate(make_doc({1: filler_body_words()})).apparatus_ceiling
    _, current, buffer = _read([_heading("Wording", 100, size=ceiling)], 0)
    assert buffer.lines == []
    assert current.members[-1].quote_heading


def test_a_line_with_one_body_size_span_is_at_body_size():
    mixed = Line(page=1, elements=[word("Back", MARGIN, 100, bold=True, size=12.0, width=40),
                                   word("ground", MARGIN + 40, 100, bold=True, size=10.0, width=60)])
    _, _, buffer = _read([mixed], 0)
    assert len(buffer.lines) == 1


def test_a_wrapped_entry_may_open_lower_case():
    lines = [_heading("alpha", 100), _heading("beta", 114)]
    skipped, _, buffer = _read(lines, 0, toc=["alphabeta"])
    assert skipped == 1
    assert len(buffer.lines) == 2


def test_a_wrapped_entry_is_not_marked_structure_only():
    lines = [_heading("Alpha", 100), _heading("beta", 114)]
    _, _, buffer = _read(lines, 0, toc=["alphabeta"])
    assert not buffer.from_structure_only


def test_a_line_on_a_contents_row_is_trusted_on_shape_not_matched_against_the_list():
    line = _heading("Wording that differs", 100)
    _, _, buffer = _read([line], 0, toc=["background"], toc_boxes=[(1, (90.0, 90.0, 310.0, 120.0))])
    assert len(buffer.lines) == 1
    assert not buffer.from_structure_only


def test_a_line_above_with_no_text_is_not_an_unfinished_line():
    above = _line("", 86, bold=True)
    _, _, buffer = _read([above, _heading("Wording that differs", 100)], 1, toc=["background"])
    assert len(buffer.lines) == 1


def test_a_structure_only_line_marks_the_run_it_joins():
    first, second = _heading("Background", 100), _heading("adequate consideration", 114)
    _, _, buffer = _read([first, second], 1, toc=["background"], buffer=_started([first]))
    assert len(buffer.lines) == 2
    assert buffer.from_structure_only


def test_a_confirmed_upper_case_line_does_not_join_a_structure_only_run():
    first, second = _heading("Wording that differs", 100), _heading("Appendix Two", 114)
    buffer = _started([first], from_structure_only=True)
    _, _, buffer = _read([first, second], 1, toc=["appendixtwo"], buffer=buffer)
    assert [line.text for line in buffer.lines] == ["Appendix Two"]


def test_an_unstyled_line_after_a_paragraph_with_no_members_is_prose():
    empty = Paragraph(number="1", pages=[], boxes=[], text="")
    _, current, _ = _read([_line("More of the reasons.", 100)], 0, current=empty)
    assert _member_texts(current) == ["More of the reasons."]


def test_a_closing_line_of_exactly_the_longest_length_still_closes_the_run():
    line = _heading("x" * 99 + ".", 38, x0=MARGIN + 40)
    _, current, _ = _read([line], 0, current=_quoted_heading_paragraph())
    assert current.members[-1].quote_heading
