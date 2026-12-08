from nzcaseparse.raw_text import add_raw_text
from tests.factories import make_doc, word


def _doc():
    return make_doc({1: [word("at", 100, 100), word("3.00", 130, 100), word("pm", 170, 100),
                         word("elsewhere", 100, 300)],
                     2: [word("Second", 100, 100), word("page", 160, 100)]})


def test_raw_is_the_spans_inside_the_entrys_box_joined_with_spaces():
    metadata = {"provenance": {"judgment_date": {"page": 1, "bbox": [95, 95, 200, 115]}}}
    add_raw_text(metadata, _doc())
    assert metadata["provenance"]["judgment_date"]["raw"] == "at 3.00 pm"


def test_every_provenance_entry_gets_its_own_raw():
    metadata = {"provenance": {"a": {"page": 1, "bbox": [95, 295, 200, 320]}, "b": {"page": 2, "bbox": [95, 95, 300, 115]}}}
    add_raw_text(metadata, _doc())
    assert (metadata["provenance"]["a"]["raw"], metadata["provenance"]["b"]["raw"]) == ("elsewhere", "Second page")


def test_an_entry_with_boxes_reads_each_of_them():
    metadata = {"provenance": {"x": {"page": 1, "bbox": [0, 0, 1, 1], "boxes": [
        {"page": 1, "bbox": [95, 295, 200, 320]}, {"page": 2, "bbox": [95, 95, 300, 115]}]}}}
    add_raw_text(metadata, _doc())
    assert metadata["provenance"]["x"]["raw"] == "elsewhere Second page"


def test_spans_come_in_the_documents_order_not_the_boxes_order():
    metadata = {"provenance": {"x": {"page": 1, "bbox": [0, 0, 1, 1], "boxes": [
        {"page": 2, "bbox": [95, 95, 300, 115]}, {"page": 1, "bbox": [95, 295, 200, 320]}]}}}
    add_raw_text(metadata, _doc())
    assert metadata["provenance"]["x"]["raw"] == "elsewhere Second page"


def test_a_box_with_no_text_gives_an_empty_raw():
    metadata = {"provenance": {"x": {"page": 1, "bbox": [400, 400, 500, 500]}}}
    add_raw_text(metadata, _doc())
    assert metadata["provenance"]["x"]["raw"] == ""


def test_span_whitespace_is_stripped_and_blank_spans_skipped():
    doc = make_doc({1: [word(" a ", 100, 100), word("  ", 130, 100), word("b", 150, 100)]})
    metadata = {"provenance": {"x": {"page": 1, "bbox": [90, 90, 300, 120]}}}
    add_raw_text(metadata, doc)
    assert metadata["provenance"]["x"]["raw"] == "a b"


def test_no_provenance_changes_nothing():
    metadata = {"provenance": {}}
    add_raw_text(metadata, _doc())
    assert metadata == {"provenance": {}}


def test_the_values_themselves_are_untouched():
    metadata = {"court": "X", "provenance": {"court": {"page": 1, "bbox": [95, 95, 200, 115]}}}
    add_raw_text(metadata, _doc())
    assert metadata["court"] == "X"
