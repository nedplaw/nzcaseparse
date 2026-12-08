from nzcaseparse.metadata.model import Field, Metadata
from nzcaseparse.tag_inputs import read_tag_inputs

BOX = (10.0, 20.0, 30.0, 40.0)


def _md(**fields):
    md = Metadata()
    md.fields = fields
    return md


def _entry(heading, page=1, bbox=BOX):
    return {"heading": heading, "paragraph": "1", "page": page, "bbox": list(bbox)}


def test_empty_metadata_gives_empty_inputs():
    inputs = read_tag_inputs(Metadata())
    assert inputs.toc_entries == [] and inputs.toc_headings == [] and inputs.toc_boxes == []
    assert inputs.order_banner is None and inputs.suppression_banners is None and inputs.reasons_header_boxes == []


def test_contents_headings_and_boxes_are_read_from_the_entries():
    entries = [_entry("Introduction"), _entry("Result", page=2, bbox=(1, 2, 3, 4)), {"heading": "Appendix", "paragraph": None}]
    inputs = read_tag_inputs(_md(table_of_contents=Field(value=entries)))
    assert inputs.toc_headings == ["Introduction", "Result", "Appendix"]
    assert inputs.toc_boxes == [(1, BOX), (2, (1, 2, 3, 4))]


def test_the_order_banner_gives_one_box_per_page():
    banner = Field(value="x", boxes=[{"page": 1, "bbox": BOX}, {"page": 2, "bbox": (1, 2, 3, 4)}])
    assert read_tag_inputs(_md(order_banner=banner)).order_banner == [(1, BOX), (2, (1, 2, 3, 4))]


def test_a_banner_with_no_boxes_is_none():
    assert read_tag_inputs(_md(order_banner=Field(value="x"))).order_banner is None


def test_index_rows_follow_the_order_banner_boxes():
    banner = Field(value="x", boxes=[{"page": 1, "bbox": BOX}])
    index = Field(value=[{"page": 1, "bbox": [5, 6, 7, 8]}])
    assert read_tag_inputs(_md(order_banner=banner, reasons_index=index)).order_banner == [(1, BOX), (1, (5, 6, 7, 8))]


def test_index_rows_alone_are_the_order_banner_when_there_is_none():
    index = Field(value=[{"page": 1, "bbox": [5, 6, 7, 8]}])
    assert read_tag_inputs(_md(reasons_index=index)).order_banner == [(1, (5, 6, 7, 8))]


def test_suppression_banners_are_page_and_box_pairs():
    field = Field(value=[{"page": 1, "bbox": BOX, "text": "x"}])
    assert read_tag_inputs(_md(suppression_banners=field)).suppression_banners == [(1, BOX)]
    assert read_tag_inputs(_md(suppression_banners=Field(value=[]))).suppression_banners is None


def test_reasons_header_boxes_hold_the_note_the_index_rows_and_each_block_header():
    fields = _md(
        coram_note=Field(value="*", page=1, bbox=(1, 1, 2, 2)),
        reasons_index=Field(value=[{"page": 2, "bbox": [3, 3, 4, 4]}]),
        reasons=Field(value=[
            {"page": 3, "bbox": [5, 5, 6, 6], "given_by_page": 3, "given_by_bbox": [7, 7, 8, 8]},
            {"page": None, "bbox": None, "given_by_page": 4, "given_by_bbox": [9, 9, 9.5, 9.5]},
        ]),
    )
    assert read_tag_inputs(fields).reasons_header_boxes == [
        (1, (1, 1, 2, 2)), (2, (3, 3, 4, 4)), (3, (5, 5, 6, 6)), (3, (7, 7, 8, 8)), (4, (9, 9, 9.5, 9.5)),
    ]


def test_a_note_with_no_box_is_left_out():
    assert read_tag_inputs(_md(coram_note=Field(value="*"))).reasons_header_boxes == []
