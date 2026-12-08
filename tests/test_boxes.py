import copy

import pymupdf

from nzcaseparse.boxes import strip_boxes
from nzcaseparse.pipeline import parse_pdf

BOX = [1.0, 2.0, 3.0, 4.0]
PAGE_BOX = {"page": 1, "bbox": BOX}


def _keys_with_box(value):
    """Every dict key containing "box", anywhere in a nested value."""
    found = set()
    if isinstance(value, dict):
        for key, item in value.items():
            if "box" in key:
                found.add(key)
            found |= _keys_with_box(item)
    elif isinstance(value, list):
        for item in value:
            found |= _keys_with_box(item)
    return found


def test_every_box_key_of_the_result_is_removed():
    result = {
        "paragraphs": [{"number": "1", "pages": [1], "boxes": [PAGE_BOX], "text": "Some text.",
                        "quotes": [{"text": "q", "boxes": [PAGE_BOX]}],
                        "italic_runs": [{"start": 0, "end": 4, "text": "Some", "boxes": [PAGE_BOX]}]}],
        "headings": [{"text": "H", "page": 1, "bbox": BOX, "before_paragraph": "1"}],
        "footnote_markers": [{"id": "m1", "number": 1, "page": 1, "marker_bbox": BOX, "anchor_bbox": BOX}],
        "footnotes": [{"number": 1, "page": 1, "bbox": BOX, "line_boxes": [BOX], "boxes": [PAGE_BOX]}],
        "removed": [{"page": 1, "bbox": BOX, "text": "1", "reason": "page_number"}],
        "metadata": {
            "reasons": [{"given_by_bbox": BOX, "bbox": BOX}],
            "party_blocks": [{"bbox": BOX, "file_number_bbox": BOX, "file_number_boxes": [PAGE_BOX]}],
            "provenance": {"court": {"page": 1, "bbox": BOX, "raw": "COURT"}},
        },
    }
    assert _keys_with_box(strip_boxes(result)) == set()


def test_nothing_but_box_keys_is_removed():
    result = {
        "source": "a.pdf",
        "paragraphs": [{"number": "1", "pages": [1], "boxes": [PAGE_BOX], "text": "Some text.",
                        "italic_runs": [{"start": 0, "end": 4, "text": "Some", "boxes": [PAGE_BOX]}]}],
        "footnotes": [{"number": 1, "page": 2, "bbox": BOX, "line_boxes": [BOX], "text": "t", "referenced_by": ["m1"]}],
        "metadata": {"provenance": {"court": {"page": 1, "bbox": BOX, "raw": "COURT"}}, "court": "COURT"},
    }
    assert strip_boxes(result) == {
        "source": "a.pdf",
        "paragraphs": [{"number": "1", "pages": [1], "text": "Some text.",
                        "italic_runs": [{"start": 0, "end": 4, "text": "Some"}]}],
        "footnotes": [{"number": 1, "page": 2, "text": "t", "referenced_by": ["m1"]}],
        "metadata": {"provenance": {"court": {"page": 1, "raw": "COURT"}}, "court": "COURT"},
    }


def test_a_verification_reason_keeps_its_page_and_loses_its_box():
    result = {"verification": {"reasons": [{"check": "text_ledger", "code": "text_lost", "message": "m", "page": 3, "bbox": BOX}]}}
    assert strip_boxes(result) == {"verification": {"reasons": [{"check": "text_ledger", "code": "text_lost", "message": "m", "page": 3}]}}


def test_the_argument_is_left_untouched():
    result = {"paragraphs": [{"boxes": [PAGE_BOX], "text": "t"}], "removed": [{"bbox": BOX}]}
    before = copy.deepcopy(result)
    strip_boxes(result)
    assert result == before


def test_the_copy_shares_no_list_with_the_original():
    result = {"paragraphs": [{"marker_ids": ["m1"], "boxes": [PAGE_BOX]}]}
    stripped = strip_boxes(result)
    stripped["paragraphs"][0]["marker_ids"].append("m2")
    assert result["paragraphs"][0]["marker_ids"] == ["m1"]


def test_a_text_value_that_looks_like_a_key_is_not_touched():
    result = {"paragraphs": [{"text": "bbox boxes", "boxes": [PAGE_BOX]}], "metadata": {"unverified": ["bbox"]}}
    assert strip_boxes(result) == {"paragraphs": [{"text": "bbox boxes"}], "metadata": {"unverified": ["bbox"]}}


def test_a_key_that_merely_ends_in_box_is_a_box_key_but_one_that_contains_it_in_the_middle_is_not():
    assert strip_boxes({"x_bbox": 1, "y_boxes": 2, "inbox_count": 3, "boxer": 4}) == {"inbox_count": 3, "boxer": 4}


def test_the_page_sizes_at_the_top_of_the_result_go_but_a_paragraphs_own_pages_stay():
    result = {"pages": [{"page": 1, "width": 595.2, "height": 841.8}], "paragraphs": [{"number": "1", "pages": [1, 2]}],
              "appendices": [{"title": "A", "pages": [3]}]}
    assert strip_boxes(result) == {"paragraphs": [{"number": "1", "pages": [1, 2]}], "appendices": [{"title": "A", "pages": [3]}]}


def test_a_result_with_no_page_sizes_is_fine():
    assert strip_boxes({"source": "a.pdf"}) == {"source": "a.pdf"}


def test_a_scalar_and_an_empty_result_pass_through():
    assert strip_boxes({}) == {}
    assert strip_boxes({"a": None, "b": 0, "c": "x"}) == {"a": None, "b": 0, "c": "x"}


def test_a_real_parse_has_no_box_key_left_and_nothing_else_missing(tmp_path):
    document = pymupdf.open()
    page = document.new_page(width=595.2, height=841.8)
    lines = ["IN THE SUPREME COURT OF NEW ZEALAND", "SC 1/2020 [2020] NZSC 1", "BETWEEN A B", "Appellant", "AND C D", "Respondent",
             "[1] This is the first paragraph of the judgment and it has some words.",
             "[2] This is the second paragraph of the judgment and it has some words."]
    for index, text in enumerate(lines):
        page.insert_text((113.4, 90 + 20 * index), text, fontsize=12)
    document.save(tmp_path / "2020-NZSC-1.pdf")
    full = parse_pdf(tmp_path / "2020-NZSC-1.pdf")
    assert _keys_with_box(full), "the fixture should carry boxes, or this test proves nothing"
    stripped = strip_boxes(full)
    assert _keys_with_box(stripped) == set()
    assert [p["text"] for p in stripped["paragraphs"]] == [p["text"] for p in full["paragraphs"]]
    assert stripped["verification"]["status"] == full["verification"]["status"]
    assert set(stripped) == set(full) - {"pages"}
