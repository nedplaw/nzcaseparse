from nzcaseparse.calibrate import calibrate
from nzcaseparse.layout import Line
from nzcaseparse.paragraphs.front_matter_lines import (
    COVER_END_LABEL, DISPOSITION_MARKER, LoopContext, FrontMatterState, read_front_matter_line)
from nzcaseparse.paragraphs.heading_buffer import HeadingBuffer
from tests.factories import filler_body_words, make_doc, word

MARGIN = 100.0


def _line(text, top, x0=MARGIN, bold=False, italic=False, width=200.0):
    return Line(page=1, elements=[word(text, x0, top, bold=bold, italic=italic, width=width)])


def _heading(text, top, x0=MARGIN):
    return _line(text, top, x0=x0, bold=True)


def _context(lines, toc=(), summary_spans=None):
    doc = make_doc({1: filler_body_words() + [e for line in lines for e in line.elements]})
    return LoopContext(
        doc=doc, lines=lines, thresholds=calibrate(doc), body_margin=MARGIN,
        toc_norm_set=set(toc), summary_spans=summary_spans)


def _read(lines, index, toc=(), state=None, buffer=None, summary_spans=None):
    context = _context(lines, toc, summary_spans)
    state = state or FrontMatterState()
    buffer = buffer or HeadingBuffer()
    skipped = read_front_matter_line(index, context, state, buffer)
    return skipped, state, buffer


def _texts(buffer):
    return [line.text for line in buffer.lines]


# ── patterns ──

def test_disposition_marker_matches_the_headings_and_a_bare_reasons():
    for text in ("JUDGMENT OF THE COURT", "REASONS", "REASONS FOR JUDGMENT", "INTERIM JUDGMENT OF X J",
                 "SENTENCING NOTES OF X J", "Judgment of the Court", "ORAL RULING"):
        assert DISPOSITION_MARKER.match(text), text


def test_disposition_marker_does_not_match_other_lines():
    for text in ("Introduction", "JUDGMENTAL", "THE JUDGMENT OF THE COURT", ""):
        assert not DISPOSITION_MARKER.match(text), text


def test_disposition_marker_takes_a_judge_title_the_list_lacks():
    assert DISPOSITION_MARKER.match("DECISION OF ASSOCIATE JUDGE SMITH")


def test_cover_end_label_matches_closing_labels():
    for text in ("Counsel: A Smith", "Solicitors: X", "Copy to: Y", "Copy for: Y", "Counsel/Solicitors:",
                 "copy to:"):
        assert COVER_END_LABEL.match(text), text
    assert not COVER_END_LABEL.match("Counsel for the appellant")


# ── the disposition heading ──

def test_a_disposition_line_sets_past_disposition():
    lines = [_line("JUDGMENT OF THE COURT", 100)]
    _, state, _ = _read(lines, 0)
    assert state.past_disposition
    assert state.last_disposition_idx is None


def test_a_disposition_line_ending_in_a_full_stop_is_prose():
    lines = [_line("JUDGMENT REMAINS IN FORCE.", 100)]
    _, state, _ = _read(lines, 0)
    assert not state.past_disposition


def test_a_disposition_line_ending_in_an_exclamation_mark_is_prose():
    _, state, _ = _read([_line("JUDGMENT REMAINS IN FORCE!", 100)], 0)
    assert not state.past_disposition


def test_a_reasons_heading_records_its_index():
    lines = [_line("Counsel", 80), _line("REASONS", 100)]
    _, state, _ = _read(lines, 1)
    assert state.last_disposition_idx == 1


def test_a_reasons_for_heading_records_its_index():
    _, state, _ = _read([_line("REASONS FOR JUDGMENT", 100)], 0)
    assert state.last_disposition_idx == 0


def test_the_reasons_date_label_is_not_the_reasons_heading():
    _, state, _ = _read([_line("REASONS: 5 May 2020", 100)], 0)
    assert state.past_disposition
    assert state.last_disposition_idx is None


def test_a_judgment_heading_does_not_record_an_index():
    _, state, _ = _read([_line("JUDGMENT OF THE COURT", 100)], 0)
    assert state.last_disposition_idx is None


def test_a_later_reasons_heading_replaces_the_index():
    lines = [_line("REASONS", 100), _line("REASONS", 200)]
    state = FrontMatterState()
    _read(lines, 0, state=state)
    _read(lines, 1, state=state)
    assert state.last_disposition_idx == 1


# ── the judge-list header ──

def test_a_judge_list_sets_past_judge_header():
    _, state, _ = _read([_line("GLAZEBROOK J", 100)], 0)
    assert state.past_judge_header


def test_a_judge_header_with_a_wrapped_writer_takes_the_next_line():
    lines = [_line("TIPPING AND MCGRATH JJ (DELIVERED BY WILLIAM", 100), _line("YOUNG J)", 114)]
    skipped, _, _ = _read(lines, 0)
    assert skipped == 1


def test_a_judge_header_with_a_closed_writer_takes_no_line():
    lines = [_line("TIPPING AND MCGRATH JJ (DELIVERED BY TIPPING J)", 100), _line("YOUNG J)", 114)]
    skipped, _, _ = _read(lines, 0)
    assert skipped == 0


def test_a_judge_header_on_the_last_line_takes_no_line():
    skipped, _, _ = _read([_line("TIPPING AND MCGRATH JJ (DELIVERED BY WILLIAM", 100)], 0)
    assert skipped == 0


def test_toc_furniture_clears_past_judge_header():
    state = FrontMatterState(past_judge_header=True)
    _read([_line("Table of Contents", 100)], 0, state=state)
    assert not state.past_judge_header


def test_other_lines_leave_past_judge_header_alone():
    state = FrontMatterState(past_judge_header=True)
    _read([_line("Introduction", 100)], 0, state=state)
    assert state.past_judge_header


def test_a_judge_list_is_never_a_heading():
    lines = [_heading("ELIAS CJ", 100)]
    state = FrontMatterState(past_disposition=True)
    _, _, buffer = _read(lines, 0, state=state)
    assert buffer.lines == []


# ── the cover end matter ──

def test_an_end_matter_label_before_the_disposition_heading_is_front_matter():
    state = FrontMatterState()
    _read([_line("Counsel: A Smith", 100)], 0, state=state)
    assert not state.in_cover_end_matter


def test_an_end_matter_label_after_the_disposition_heading_opens_the_end_matter():
    state = FrontMatterState(past_disposition=True)
    _read([_line("Counsel: A Smith", 100)], 0, state=state)
    assert state.in_cover_end_matter


def test_the_delivery_notice_opens_the_end_matter():
    state = FrontMatterState(past_disposition=True)
    _read([_line("This judgment was delivered by me on 5 May 2020", 100)], 0, state=state)
    assert state.in_cover_end_matter


def test_a_bold_line_closes_the_end_matter():
    state = FrontMatterState(past_disposition=True, in_cover_end_matter=True)
    _read([_heading("Introduction", 100)], 0, state=state)
    assert not state.in_cover_end_matter


def test_a_plain_line_leaves_the_end_matter_open():
    state = FrontMatterState(past_disposition=True, in_cover_end_matter=True)
    _read([_line("D Grove, Auckland", 100), _line("more", 114)], 0, state=state)
    assert state.in_cover_end_matter


def test_the_line_above_the_first_paragraph_closes_the_end_matter():
    lines = [_line("Introduction", 100), _line("[1] This appeal", 114)]
    state = FrontMatterState(past_disposition=True, in_cover_end_matter=True)
    _read(lines, 0, state=state)
    assert not state.in_cover_end_matter


def test_an_email_line_above_the_first_paragraph_does_not_close_the_end_matter():
    lines = [_line("Patterson, Auckland, andrea@patterson.co.nz", 100), _line("[1] This appeal", 114)]
    state = FrontMatterState(past_disposition=True, in_cover_end_matter=True)
    _read(lines, 0, state=state)
    assert state.in_cover_end_matter


def test_a_label_inside_the_end_matter_keeps_it_open_even_when_bold():
    state = FrontMatterState(past_disposition=True, in_cover_end_matter=True)
    _read([_heading("Counsel: A Smith", 100)], 0, state=state)
    assert state.in_cover_end_matter


def test_no_heading_is_taken_inside_the_end_matter():
    state = FrontMatterState(past_disposition=True, in_cover_end_matter=True)
    _, _, buffer = _read([_line("plain", 100), _line("Introduction", 114)], 0, state=state)
    assert buffer.lines == []


# ── a heading the table of contents lists ──

def test_a_listed_heading_is_collected():
    _, _, buffer = _read([_heading("Introduction", 100)], 0, toc={"introduction"})
    assert _texts(buffer) == ["Introduction"]
    assert buffer.style == "bold"


def test_a_heading_the_table_of_contents_does_not_list_is_not_collected_before_the_disposition_heading():
    _, _, buffer = _read([_heading("Background", 100)], 0, toc={"introduction"})
    assert buffer.lines == []


def test_a_listed_wrapped_heading_is_collected_whole_and_skips_its_lines():
    lines = [_heading("Should the jury have been", 100), _heading("directed?", 114)]
    skipped, _, buffer = _read(lines, 0, toc={"shouldthejuryhavebeendirected"})
    assert _texts(buffer) == ["Should the jury have been", "directed?"]
    assert skipped == 1


def test_a_line_listed_but_inside_a_table_of_contents_row_is_not_collected():
    context_lines = [_heading("Introduction", 100)]
    buffer = HeadingBuffer(toc_boxes=[(1, context_lines[0].bbox)])
    _, _, buffer = _read(context_lines, 0, toc={"introduction"}, buffer=buffer)
    assert buffer.lines == []


def test_a_listed_line_continues_an_open_run_of_the_same_style():
    lines = [_heading("Introduction", 100), _heading("and background", 114)]
    buffer = HeadingBuffer()
    buffer.start([lines[0]], "bold")
    _, _, buffer = _read(lines, 1, toc={"andbackground"}, buffer=buffer)
    assert _texts(buffer) == ["Introduction", "and background"]


def test_a_listed_line_of_another_style_starts_a_new_run():
    first = _heading("Introduction", 100)
    second = _line("Background", 114, italic=True)
    buffer = HeadingBuffer()
    buffer.start([first], "bold")
    _, _, buffer = _read([first, second], 1, toc={"background"}, buffer=buffer)
    assert _texts(buffer) == ["Background"]
    assert [h["text"] for h in buffer.headings] == ["Introduction"]


def test_a_capitals_line_then_a_mixed_one_is_two_headings():
    first = _heading("INTRODUCTION", 100)
    second = _heading("A brief outline", 114)
    buffer = HeadingBuffer()
    buffer.start([first], "bold")
    _, _, buffer = _read([first, second], 1, toc={"abriefoutline"}, buffer=buffer)
    assert _texts(buffer) == ["A brief outline"]


def test_a_line_that_is_not_a_heading_closes_the_run():
    first = _heading("Introduction", 100)
    buffer = HeadingBuffer()
    buffer.start([first], "bold")
    _, _, buffer = _read([first, _line("some prose here", 114)], 1, toc={"introduction"}, buffer=buffer)
    assert buffer.lines == []
    assert [h["text"] for h in buffer.headings] == ["Introduction"]


def test_the_judge_skip_and_the_run_skip_do_not_add_up():
    # A wrapped-writer judge header never matches the table of contents, so only the judge skip applies.
    lines = [_line("TIPPING AND MCGRATH JJ (DELIVERED BY WILLIAM", 100), _line("YOUNG J)", 114)]
    skipped, _, _ = _read(lines, 0, toc={"x"})
    assert skipped == 1


# ── a heading after the disposition heading, with nothing to confirm it ──

def _after_disposition(**kwargs):
    return FrontMatterState(past_disposition=True, **kwargs)


def test_a_real_heading_after_the_disposition_heading_is_collected_without_a_table_of_contents():
    _, _, buffer = _read([_heading("Introduction", 100)], 0, state=_after_disposition())
    assert _texts(buffer) == ["Introduction"]


def test_the_same_heading_before_the_disposition_heading_is_front_matter():
    _, _, buffer = _read([_heading("Introduction", 100)], 0)
    assert buffer.lines == []


def test_a_table_of_contents_that_does_not_list_it_blocks_the_unconfirmed_heading():
    _, _, buffer = _read([_heading("Introduction", 100)], 0, toc={"other"}, state=_after_disposition())
    assert buffer.lines == []


def test_a_judge_header_before_it_lifts_that_block():
    state = _after_disposition(past_judge_header=True)
    _, _, buffer = _read([_heading("The appeal", 100)], 0, toc={"other"}, state=state)
    assert _texts(buffer) == ["The appeal"]


def test_a_summary_of_reasons_span_lifts_that_block():
    span = [(1, 50.0, 1, 500.0)]
    _, _, buffer = _read(
        [_heading("First ground", 100)], 0, toc={"other"}, state=_after_disposition(), summary_spans=span)
    assert _texts(buffer) == ["First ground"]


def test_a_heading_outside_the_summary_span_stays_blocked():
    span = [(1, 150.0, 1, 500.0)]
    _, _, buffer = _read(
        [_heading("First ground", 100)], 0, toc={"other"}, state=_after_disposition(), summary_spans=span)
    assert buffer.lines == []


def test_an_indented_bold_line_is_not_a_real_heading():
    _, _, buffer = _read([_heading("Quoted sub-heading", 100, x0=140.0)], 0, state=_after_disposition())
    assert buffer.lines == []


def test_the_boundary_of_the_indent_is_twenty_five_points():
    _, _, at_edge = _read([_heading("Edge", 100, x0=125.0)], 0, state=_after_disposition())
    _, _, past_edge = _read([_heading("Edge", 100, x0=126.0)], 0, state=_after_disposition())
    assert _texts(at_edge) == ["Edge"]
    assert past_edge.lines == []


def test_the_boilerplate_disposition_heading_is_not_a_heading():
    _, _, buffer = _read([_heading("JUDGMENT OF THE COURT", 100)], 0)
    assert buffer.lines == []
    _, _, buffer = _read([_heading("JUDGMENT OF THE COURT", 100)], 0, state=_after_disposition())
    assert buffer.lines == []


def test_a_disposition_heading_with_extra_content_is_a_heading_even_centred():
    line = _heading("REASONS FOR DECLINING LEAVE TO APPEAL", 100, x0=250.0)
    _, _, buffer = _read([line], 0, state=_after_disposition())
    assert _texts(buffer) == ["REASONS FOR DECLINING LEAVE TO APPEAL"]


def test_a_given_by_line_is_not_a_heading():
    _, _, buffer = _read([_heading("(DELIVERED BY GAULT P)", 100)], 0, state=_after_disposition())
    assert buffer.lines == []


def test_toc_furniture_is_not_a_heading():
    _, _, buffer = _read([_heading("Table of Contents", 100)], 0, state=_after_disposition())
    assert buffer.lines == []


def test_a_judges_index_header_is_not_a_heading_before_the_first_paragraph():
    _, _, buffer = _read([_heading("Judgments", 100)], 0, state=_after_disposition())
    assert buffer.lines == []


def test_the_judgments_exclusion_is_exact():
    _, _, buffer = _read([_heading("Judgments reserved", 100)], 0, state=_after_disposition())
    assert _texts(buffer) == ["Judgments reserved"]


def test_a_bare_contents_title_is_not_a_heading_once_a_table_was_captured():
    state = _after_disposition(past_judge_header=True)
    _, _, buffer = _read([_heading("Contents", 100)], 0, toc={"other"}, state=state)
    assert buffer.lines == []


def test_contents_is_a_heading_when_there_is_no_table_of_contents():
    _, _, buffer = _read([_heading("Contents", 100)], 0, state=_after_disposition())
    assert _texts(buffer) == ["Contents"]


def test_a_wrapped_unconfirmed_heading_joins_one_run():
    lines = [_heading("Status of the Rules for the Treatment of", 100), _heading("Prisoners", 114)]
    state = _after_disposition()
    buffer = HeadingBuffer()
    _read(lines, 0, state=state, buffer=buffer)
    _read(lines, 1, state=state, buffer=buffer)
    assert _texts(buffer) == ["Status of the Rules for the Treatment of", "Prisoners"]


def test_an_end_matter_label_is_never_a_heading():
    state = _after_disposition()
    _, _, buffer = _read([_heading("Counsel: A Smith", 100)], 0, state=state)
    assert buffer.lines == []


def test_a_plain_line_after_the_disposition_heading_is_not_a_heading():
    _, _, buffer = _read([_line("Some plain prose", 100)], 0, state=_after_disposition())
    assert buffer.lines == []


def test_an_italic_heading_is_collected_with_its_style():
    _, _, buffer = _read([_line("Introduction", 100, italic=True)], 0, state=_after_disposition())
    assert buffer.style == "italic"


# ── cases that pin the patterns and edges ──

def test_disposition_marker_takes_each_qualifier_and_kind():
    for text in ("SUPPLEMENTARY JUDGMENT", "COMMENT", "TRIAL RULING", "PRE-TRIAL RULING",
                 "INTERIM OPEN JUDGMENT OF THE COURT", "COSTS JUDGMENT"):
        assert DISPOSITION_MARKER.match(text), text


def test_three_qualifiers_are_too_many():
    assert not DISPOSITION_MARKER.match("INTERIM OPEN DRAFT JUDGMENT")


def test_a_three_digit_paragraph_number_above_closes_the_end_matter():
    lines = [_line("Introduction", 100), _line("[100] This appeal", 114)]
    state = FrontMatterState(past_disposition=True, in_cover_end_matter=True)
    _read(lines, 0, state=state)
    assert not state.in_cover_end_matter


def test_a_line_with_a_plain_span_does_not_close_the_end_matter():
    line = Line(page=1, elements=[word("Bold", 100, 100, bold=True), word("plain", 140, 100)])
    state = FrontMatterState(past_disposition=True, in_cover_end_matter=True)
    _read([line, _line("more", 114)], 0, state=state)
    assert state.in_cover_end_matter


def test_a_blank_span_is_ignored_when_judging_whether_a_line_is_bold():
    line = Line(page=1, elements=[word("Bold", 100, 100, bold=True), word(" ", 140, 100)])
    state = FrontMatterState(past_disposition=True, in_cover_end_matter=True)
    _read([line, _line("more", 114)], 0, state=state)
    assert not state.in_cover_end_matter


def test_the_last_line_of_the_document_can_be_read_with_the_end_matter_open():
    state = FrontMatterState(past_disposition=True, in_cover_end_matter=True)
    _read([_line("D Grove, Auckland", 100)], 0, state=state)
    assert state.in_cover_end_matter


def test_an_italic_line_in_the_end_matter_is_not_a_heading():
    state = FrontMatterState(past_disposition=True, in_cover_end_matter=True)
    _, _, buffer = _read([_line("Introduction", 100, italic=True), _line("more", 114)], 0, state=state)
    assert buffer.lines == []


def test_a_column_header_word_clears_the_judge_flag_only_in_the_right_hand_column():
    state = FrontMatterState(past_judge_header=True)
    _read([_line("Para", 100, x0=500.0, width=30.0)], 0, state=state)
    assert not state.past_judge_header
    state = FrontMatterState(past_judge_header=True)
    _read([_line("Para", 100, x0=100.0, width=30.0)], 0, state=state)
    assert state.past_judge_header


def test_a_column_header_word_in_the_right_hand_column_is_not_a_heading():
    line = _heading("Para", 100, x0=100.0)
    right = Line(page=1, elements=[word("Para", 500.0, 100, bold=True, width=30.0)])
    state = FrontMatterState(past_disposition=True)
    _, _, left_buffer = _read([line], 0, state=state)
    _, _, right_buffer = _read([right], 0, state=FrontMatterState(past_disposition=True))
    assert _texts(left_buffer) == ["Para"]
    assert right_buffer.lines == []


def test_a_listed_line_inside_a_contents_row_consumes_no_following_lines():
    lines = [_heading("Should the jury have been", 100), _heading("directed?", 114)]
    buffer = HeadingBuffer(toc_boxes=[(1, lines[0].bbox)])
    skipped, _, _ = _read(lines, 0, toc={"shouldthejuryhavebeendirected"}, buffer=buffer)
    assert skipped == 0


def test_the_run_skip_replaces_the_judge_skip():
    lines = [_heading("TIPPING AND MCGRATH JJ (DELIVERED BY WILLIAM", 100), _heading("YOUNG J)", 114),
             _heading("tail", 128)]
    toc = {"tippingandmcgrathjj(deliveredbywilliamyoungj)tail"}
    skipped, _, buffer = _read(lines, 0, toc=toc)
    assert len(buffer.lines) == 3
    assert skipped == 2  # the run's two further lines; the judge header's one is not added to them
