from nzcaseparse.calibrate import Thresholds
from nzcaseparse.footnote_markers import Marker
from nzcaseparse.layout import Line
from nzcaseparse.paragraphs.tagging import tag_paragraphs
from tests.factories import APPARATUS, filler_body_words, make_doc, word

THRESHOLDS = Thresholds(body_size=12.0, apparatus_ceiling=11.04, superscript_ceiling=9.0)
MARGIN = 100.0
PITCH = 14.0


def _row(text, top, x0=MARGIN, bold=False, size=12.0, page=1):
    return word(text, x0, top, bold=bold, size=size, width=len(text) * 6, page=page)


def _tag(rows, markers=None, **options):
    """Tag a document whose body is `rows` (one printed line each), under a row of filler text that fixes the size."""
    doc = make_doc({1: filler_body_words(top=20) + rows})
    return tag_paragraphs(doc, THRESHOLDS, markers or [], **options)


def _tag_pages(rows_by_page, **options):
    elements = {page: rows for page, rows in rows_by_page.items()}
    elements[1] = filler_body_words(top=20) + elements[1]
    return tag_paragraphs(make_doc(elements), THRESHOLDS, [], **options)


def _texts(result):
    return [(paragraph.number, paragraph.text) for paragraph in result.paragraphs]


# ── paragraphs ──

def test_numbered_paragraphs_are_read_with_their_wrapped_lines():
    rows = [_row("[1] The appeal is", 100), _row("allowed.", 114), _row("[2] Costs follow.", 150)]
    assert _texts(_tag(rows)) == [("1", "The appeal is allowed."), ("2", "Costs follow.")]


def test_front_matter_before_the_first_paragraph_is_not_a_paragraph():
    result = _tag([_row("Some party name", 60), _row("[1] The appeal.", 100)])
    assert _texts(result) == [("1", "The appeal.")]


def test_a_paragraph_has_its_page_and_box():
    paragraph = _tag([_row("[1] The appeal.", 100)]).paragraphs[0]
    assert paragraph.pages == [1]
    assert paragraph.boxes[0]["page"] == 1


def test_a_line_inside_the_order_banner_before_the_first_paragraph_opens_no_paragraph():
    rows = [_row("[1] Whether the decision", 60), _row("[1] The appeal.", 150)]
    result = _tag(rows, order_banner=[(1, (50.0, 50.0, 500.0, 80.0))])
    assert _texts(result) == [("1", "The appeal.")]


def test_a_reasons_header_inside_a_paragraph_is_not_part_of_its_text():
    rows = [_row("[1] The appeal.", 100), _row("(Given by Elias CJ)", 130), _row("More text.", 160)]
    result = _tag(rows, reasons_header_boxes=[(1, (50.0, 128.0, 500.0, 146.0))])
    assert _texts(result) == [("1", "The appeal. More text.")]


def test_the_wrapped_end_of_a_judge_headers_writer_is_skipped_with_it():
    rows = [_row("[1] The appeal.", 100), _row("ELIAS CJ", 130), _row("(Given by Elias CJ)", 144),
            _row("More text.", 158)]
    assert _texts(_tag(rows)) == [("1", "The appeal. More text.")]


# ── headings ──

def test_a_bold_heading_between_paragraphs_comes_before_the_next_one():
    rows = [_row("[1] The appeal.", 100), _row("Background", 160, bold=True), _row("[2] Facts.", 200)]
    result = _tag(rows)
    assert [(heading["text"], heading["before_paragraph"]) for heading in result.headings] == [("Background", "2")]
    assert _texts(result) == [("1", "The appeal."), ("2", "Facts.")]


def test_a_heading_closes_when_the_document_ends():
    rows = [_row("[1] The appeal.", 100), _row("Result", 160, bold=True)]
    result = _tag(rows)
    assert [(heading["text"], heading["before_paragraph"]) for heading in result.headings] == [("Result", None)]


def test_headings_come_out_in_page_and_position_order():
    rows = [_row("Introduction", 60, bold=True), _row("[1] The appeal.", 100), _row("Result", 160, bold=True)]
    result = _tag(rows, toc_headings=["Introduction", "Result"])
    assert [heading["text"] for heading in result.headings] == ["Introduction", "Result"]


# ── what is cut off the end of a paragraph ──

def test_a_fused_lettered_heading_is_cut_off_and_belongs_to_the_next_paragraph():
    rows = [_row("[1] The appeal.", 100), _row("(a) Result", 114), _row("[2] Costs.", 150)]
    result = _tag(rows, toc_headings=["(a) Result"])
    assert _texts(result) == [("1", "The appeal."), ("2", "Costs.")]
    assert [(heading["text"], heading["before_paragraph"]) for heading in result.headings] == [("(a) Result", "2")]


def test_a_heading_on_a_table_of_contents_row_box_is_dropped_whether_fused_or_not():
    rows = [_row("[1] The appeal.", 100), _row("(a) Result", 114), _row("[2] Costs.", 150)]
    result = _tag(rows, toc_headings=["(a) Result"], toc_boxes=[(1, (90.0, 110.0, 400.0, 135.0))])
    assert result.headings == []
    assert _texts(result) == [("1", "The appeal."), ("2", "Costs.")]


def test_a_heading_on_another_page_than_a_contents_row_is_kept():
    rows = [_row("[1] The appeal.", 100), _row("(a) Result", 114), _row("[2] Costs.", 150)]
    result = _tag(rows, toc_headings=["(a) Result"], toc_boxes=[(2, (90.0, 110.0, 400.0, 135.0))])
    assert [heading["text"] for heading in result.headings] == ["(a) Result"]


def test_a_heading_just_outside_a_contents_row_box_is_kept():
    rows = [_row("[1] The appeal.", 100), _row("(a) Result", 114), _row("[2] Costs.", 150)]
    result = _tag(rows, toc_headings=["(a) Result"], toc_boxes=[(1, (90.0, 160.0, 400.0, 180.0))])
    assert [heading["text"] for heading in result.headings] == ["(a) Result"]


def test_a_solicitors_trailer_is_cut_off_the_last_paragraph_into_records():
    rows = [_row("[1] The appeal.", 100), _row("Solicitors:", 160), _row("Smith & Co, Auckland for the appellant", 174)]
    result = _tag(rows)
    assert _texts(result) == [("1", "The appeal.")]
    assert len(result.solicitors) == 1
    assert "Smith & Co" in result.solicitors[0]["firm or name"]


def test_a_paragraph_is_split_before_the_next_so_each_keeps_its_own_trailer():
    rows = [_row("[1] First.", 100), _row("Solicitors: Jones Ltd", 114), _row("[2] Second.", 200)]
    result = _tag(rows)
    assert _texts(result) == [("1", "First."), ("2", "Second.")]
    assert len(result.solicitors) == 1


def test_a_footnote_sized_run_inside_a_paragraph_is_a_quote():
    rows = [_row("[1] The Act says", 100), _row("quoted words here", 114, size=APPARATUS),
            _row("after the quote", 128)]
    paragraph = _tag(rows).paragraphs[0]
    assert len(paragraph.quotes) == 1


# ── markers ──

def test_each_marker_is_tied_to_the_paragraph_it_sits_in():
    rows = [_row("[1] First.", 100), _row("[2] The court held", 200)]
    marker = Marker(id="m1", number=1, page=1, marker_bbox=(180.0, 201.0, 184.0, 210.0), anchor_bbox=None,
                    anchor_text="court held")
    result = _tag(rows, markers=[marker])
    assert marker.paragraph == "2"
    assert result.paragraphs[1].marker_ids == ["m1"]


# ── a document with no numbered paragraph ──

def test_an_order_only_judgment_has_no_paragraphs():
    result = _tag([_row("A. The appeal is dismissed.", 100)])
    assert result.paragraphs == []


def test_an_order_only_judgments_solicitors_trailer_is_still_read():
    rows = [_row("A. The appeal is dismissed.", 100), _row("Solicitors:", 160),
            _row("Smith & Co, Auckland for the appellant", 174)]
    result = _tag(rows)
    assert result.paragraphs == []
    assert len(result.solicitors) == 1


def test_unnumbered_reasons_after_a_reasons_heading_become_paragraph_one():
    rows = [_row("A party name", 60), _row("REASONS", 100), _row("The appeal is dismissed", 130),
            _row("for these reasons.", 144)]
    paragraph = _tag(rows).paragraphs[0]
    assert paragraph.number == "1"
    assert paragraph.synthetic
    assert paragraph.text == "The appeal is dismissed for these reasons."


def test_unnumbered_reasons_leave_out_what_the_order_banner_holds():
    rows = [_row("REASONS", 100), _row("Real reasons.", 130), _row("Order text.", 160)]
    result = _tag(rows, order_banner=[(1, (50.0, 155.0, 500.0, 175.0))])
    assert result.paragraphs[0].text == "Real reasons."


def test_unnumbered_reasons_lose_a_solicitors_trailer_but_keep_its_records():
    rows = [_row("REASONS", 100), _row("Real reasons.", 130), _row("Solicitors:", 190),
            _row("Smith & Co, Auckland for the appellant", 204)]
    result = _tag(rows)
    assert result.paragraphs[0].text == "Real reasons."
    assert len(result.solicitors) == 1


def test_a_reasons_heading_with_nothing_after_it_gives_no_paragraph():
    assert _tag([_row("REASONS", 100)]).paragraphs == []


def test_numbered_paragraphs_are_never_joined_by_a_synthetic_one():
    rows = [_row("REASONS", 60), _row("[1] The appeal.", 100)]
    result = _tag(rows)
    assert [paragraph.synthetic for paragraph in result.paragraphs] == [False]


# ── what the caller's inputs reach ──

def test_a_line_inside_a_suppression_banner_opens_no_paragraph():
    rows = [_row("[68] OF THE JUDGMENT OF THE COURT", 60), _row("[1] The appeal.", 150)]
    result = _tag(rows, suppression_banners=[(1, (50.0, 50.0, 500.0, 80.0))])
    assert _texts(result) == [("1", "The appeal.")]


def test_lines_the_footnote_stage_handed_back_are_read_as_body():
    reclaimed = {1: [Line(page=1, elements=[_row("[2] Reclaimed.", 150)])]}
    result = _tag([_row("[1] The appeal.", 100)], reclaimed_lines=reclaimed)
    assert _texts(result) == [("1", "The appeal."), ("2", "Reclaimed.")]


def test_a_heading_wholly_on_a_contents_row_is_not_a_heading_though_it_is_not_fused():
    rows = [_row("[1] The appeal.", 100), _row("Background", 160, bold=True), _row("[2] Facts.", 200)]
    result = _tag(rows, toc_boxes=[(1, (0.0, 155.0, 50.0, 185.0))])
    assert result.headings == []


def test_a_near_match_in_the_contents_list_confirms_a_heading_by_its_words():
    rows = [_row("[1] The appeal.", 100), _row("The appeal now", 160, bold=True),
            _row("going on", 174, bold=True), _row("Result", 188, bold=True), _row("[2] Facts.", 230)]
    result = _tag(rows, toc_headings=["The appeal", "Result"])
    assert [heading["text"] for heading in result.headings] == ["The appeal now going on Result"]


def test_a_summary_of_reasons_span_lets_a_heading_stand_with_a_contents_list_that_lacks_it():
    rows = [_row("REASONS", 60), _row("First ground", 100, bold=True), _row("[1] The appeal.", 160)]
    unlisted = _tag(rows, toc_headings=["Other"])
    inside = _tag(rows, toc_headings=["Other"], summary_spans=[(1, 90.0, 1, 150.0)])
    assert unlisted.headings == []
    assert [heading["text"] for heading in inside.headings] == ["First ground"]


def test_the_paragraph_a_fused_heading_precedes_is_the_one_that_follows_it_not_the_last():
    rows = [_row("[1] The appeal.", 100), _row("(a) Result", 114), _row("[2] Costs.", 150), _row("[3] End.", 200)]
    result = _tag(rows, toc_headings=["(a) Result"])
    assert [heading["before_paragraph"] for heading in result.headings] == ["2"]


def test_headings_from_every_source_are_sorted_by_page_then_position():
    page_one = [_row("[1] The appeal.", 100), _row("(a) Result", 114), _row("[2] Costs.", 150),
                _row("Mid", 200, bold=True), _row("[3] More.", 240)]
    page_two = [_row("Later", 100, bold=True), _row("[4] End.", 140)]
    result = _tag_pages({1: page_one, 2: page_two}, toc_headings=["(a) Result"])
    assert [heading["text"] for heading in result.headings] == ["(a) Result", "Mid", "Later"]


def test_a_solicitors_firm_that_wraps_is_one_record_because_the_page_width_is_known():
    rows = [_row("[1] The appeal.", 100), _row("Solicitors:", 160), _row("Smith & Co,", 174),
            _row("Auckland for the appellant", 188)]
    assert len(_tag(rows).solicitors) == 1


def test_unnumbered_reasons_with_a_quoted_run_have_a_quote():
    rows = [_row("REASONS", 100), _row("The Act says", 130), _row("quoted words here", 144, size=APPARATUS),
            _row("after the quote", 158)]
    assert len(_tag(rows).paragraphs[0].quotes) == 1


def _fused_heading_with_box(box):
    rows = [_row("[1] The appeal.", 100), _row("(a) Result", 114), _row("[2] Costs.", 150)]
    return _tag(rows, toc_headings=["(a) Result"], toc_boxes=[(1, box)]).headings


def test_a_heading_a_half_point_outside_its_contents_row_box_is_still_that_row():
    assert _fused_heading_with_box((100.5, 114.5, 159.5, 127.3)) == []


def test_a_heading_poking_out_of_the_top_of_a_contents_row_box_is_kept():
    assert len(_fused_heading_with_box((90.0, 120.0, 400.0, 135.0))) == 1


def test_a_heading_poking_out_of_the_bottom_of_a_contents_row_box_is_kept():
    assert len(_fused_heading_with_box((90.0, 100.0, 400.0, 120.0))) == 1


def test_a_heading_poking_out_of_the_left_of_a_contents_row_box_is_kept():
    assert len(_fused_heading_with_box((120.0, 100.0, 400.0, 135.0))) == 1


def test_a_heading_poking_out_of_the_right_of_a_contents_row_box_is_kept():
    assert len(_fused_heading_with_box((90.0, 100.0, 140.0, 135.0))) == 1
