from nzcaseparse.footnote_blocks import Footnote
from nzcaseparse.footnote_markers import Marker
from nzcaseparse.paragraphs.records import Paragraph
from nzcaseparse.result_json import box, footnote_json, heading_json, marker_json, paragraph_json, quote_json


def _paragraph(**changes) -> Paragraph:
    fields = dict(number="3", pages=[2], boxes=[{"page": 2, "bbox": (1.234, 2.345, 3.456, 4.567)}], text="Some text.")
    fields.update(changes)
    return Paragraph(**fields)


def test_box_rounds_to_two_places_and_gives_a_list():
    assert box((1.234, 2.345, 3.456, 4.5678)) == [1.23, 2.35, 3.46, 4.57]


def test_no_box_is_none():
    assert box(None) is None


def test_paragraph_json_has_the_basic_fields():
    assert paragraph_json(_paragraph(marker_ids=["m1"])) == {
        "number": "3", "pages": [2], "boxes": [{"page": 2, "bbox": [1.23, 2.35, 3.46, 4.57]}],
        "text": "Some text.", "marker_ids": ["m1"], "quotes": [],
    }


def test_paragraph_json_leaves_out_empty_optional_fields():
    out = paragraph_json(_paragraph())
    assert not {"italic_runs", "bold_runs", "synthetic", "printed_number"} & out.keys()


def test_paragraph_json_keeps_style_runs_synthetic_flag_and_printed_number():
    italic = [{"text": "R v X", "boxes": []}]
    bold = [{"text": "Held", "boxes": []}]
    out = paragraph_json(_paragraph(italic_runs=italic, bold_runs=bold, synthetic=True, printed_number="2"))
    assert (out["italic_runs"], out["bold_runs"], out["synthetic"], out["printed_number"]) == (italic, bold, True, "2")


def test_paragraph_json_keeps_a_printed_number_of_empty_string():
    assert paragraph_json(_paragraph(printed_number=""))["printed_number"] == ""


def test_paragraph_json_writes_each_quote():
    quote = {"text": "q", "boxes": [{"page": 1, "bbox": (1.111, 2, 3, 4)}]}
    assert paragraph_json(_paragraph(quotes=[quote]))["quotes"] == [
        {"text": "q", "boxes": [{"page": 1, "bbox": [1.11, 2, 3, 4]}]}]


def test_quote_json_leaves_out_empty_style_runs():
    assert quote_json({"text": "q", "boxes": [], "italic_runs": [], "bold_runs": []}) == {"text": "q", "boxes": []}


def test_quote_json_keeps_style_runs():
    italic, bold = [{"text": "a"}], [{"text": "b"}]
    out = quote_json({"text": "q", "boxes": [], "italic_runs": italic, "bold_runs": bold})
    assert (out["italic_runs"], out["bold_runs"]) == (italic, bold)


def test_heading_json_has_the_basic_fields():
    heading = {"text": "Result", "page": 4, "bbox": (10.004, 20, 30, 40), "before_paragraph": "7", "extra": 1}
    assert heading_json(heading) == {"text": "Result", "page": 4, "bbox": [10.0, 20, 30, 40], "before_paragraph": "7"}


def test_heading_json_keeps_a_heading_with_no_paragraph():
    heading = {"text": "Result", "page": 1, "bbox": (1, 2, 3, 4), "before_paragraph": None}
    assert heading_json(heading)["before_paragraph"] is None


def test_heading_json_keeps_style_runs():
    heading = {"text": "R", "page": 1, "bbox": (1, 2, 3, 4), "before_paragraph": "1",
               "italic_runs": [{"text": "a"}], "bold_runs": [{"text": "b"}]}
    out = heading_json(heading)
    assert (out["italic_runs"], out["bold_runs"]) == ([{"text": "a"}], [{"text": "b"}])


def test_heading_json_leaves_out_empty_style_runs():
    heading = {"text": "R", "page": 1, "bbox": (1, 2, 3, 4), "before_paragraph": "1",
               "italic_runs": [], "bold_runs": []}
    assert not {"italic_runs", "bold_runs"} & heading_json(heading).keys()


def test_marker_json_has_every_field_and_rounds_boxes():
    marker = Marker("m2", 5, 3, (1.111, 2, 3, 4), (5.556, 6, 7, 8), "9", 12, "anchor")
    assert marker_json(marker) == {
        "id": "m2", "number": 5, "page": 3, "marker_bbox": [1.11, 2, 3, 4], "anchor_bbox": [5.56, 6, 7, 8],
        "anchor_text": "anchor", "paragraph": "9", "char_offset": 12,
    }


def test_marker_json_without_anchor_or_paragraph():
    out = marker_json(Marker("m1", 1, 1, (1, 2, 3, 4), None))
    assert (out["anchor_bbox"], out["anchor_text"], out["paragraph"], out["char_offset"]) == (None, None, None, None)


def _footnote(**changes) -> Footnote:
    fields = dict(number=4, page=2, text="See X.", bbox=(1.234, 2, 3, 4), line_boxes=[(1.234, 2, 3, 4), (5, 6, 7, 8.888)],
                  spans_pages=[2, 3], boxes=[{"page": 2, "bbox": (1.234, 2, 3, 4)}], referenced_by=["m4"])
    fields.update(changes)
    return Footnote(**fields)


def test_footnote_json_has_every_field_and_rounds_boxes():
    assert footnote_json(_footnote()) == {
        "number": 4, "page": 2, "bbox": [1.23, 2, 3, 4], "line_boxes": [[1.23, 2, 3, 4], [5, 6, 7, 8.89]],
        "text": "See X.", "spans_pages": [2, 3], "referenced_by": ["m4"],
        "boxes": [{"page": 2, "bbox": [1.23, 2, 3, 4]}],
    }


def test_footnote_json_leaves_out_empty_style_runs():
    assert not {"italic_runs", "bold_runs"} & footnote_json(_footnote()).keys()


def test_footnote_json_keeps_style_runs():
    out = footnote_json(_footnote(italic_runs=[{"text": "a"}], bold_runs=[{"text": "b"}]))
    assert (out["italic_runs"], out["bold_runs"]) == ([{"text": "a"}], [{"text": "b"}])
