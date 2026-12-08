import copy
import json
from importlib import resources

import jsonschema
import pymupdf
import pytest

from nzcaseparse import cli
from nzcaseparse.boxes import strip_boxes
from nzcaseparse.pipeline import parse_pdf
from nzcaseparse.verify.report import unsupported_result

JUDGMENT_LINES = [
    "IN THE SUPREME COURT OF NEW ZEALAND", "SC 1/2020 [2020] NZSC 1", "BETWEEN A B", "Appellant", "AND C D", "Respondent",
    "[1] This is the first paragraph of the judgment and it has some words.",
    "[2] This is the second paragraph of the judgment and it has some words.",
]


def _schema() -> dict:
    return json.loads(resources.files("nzcaseparse").joinpath("data/judgment.schema.json").read_text(encoding="utf-8"))


def _pdf(path):
    document = pymupdf.open()
    page = document.new_page(width=595.2, height=841.8)
    for index, text in enumerate(JUDGMENT_LINES):
        page.insert_text((113.4, 90 + 20 * index), text, fontsize=12)
    document.save(path)
    return str(path)


def _roundtrip(value):
    return json.loads(json.dumps(value))


@pytest.fixture
def result(tmp_path):
    return _roundtrip(parse_pdf(_pdf(tmp_path / "2020-NZSC-1.pdf")))


def _errors(document):
    return list(jsonschema.Draft202012Validator(_schema()).iter_errors(document))


def test_the_schema_is_itself_a_valid_draft_2020_12_schema():
    jsonschema.Draft202012Validator.check_schema(_schema())


def test_a_parsed_judgment_with_boxes_validates(result):
    assert "calibration" in result
    assert _errors(result) == []


def test_the_text_only_copy_validates(result):
    assert _errors(_roundtrip(strip_boxes(result))) == []


def test_an_unsupported_stub_validates():
    assert _errors(_roundtrip(unsupported_result("x.pdf", "no_text_layer"))) == []


def test_the_files_the_cli_writes_validate(tmp_path):
    out = tmp_path / "out"
    cli.main([_pdf(tmp_path / "2020-NZSC-1.pdf"), "-o", str(out)])
    for name in ("judgment.json", "judgment.boxes.json"):
        assert _errors(json.loads((out / name).read_text(encoding="utf-8"))) == [], name


def test_an_unknown_top_level_key_is_rejected(result):
    result["surprise"] = 1
    assert _errors(result)


def test_an_unknown_metadata_field_is_rejected(result):
    result["metadata"]["surprise"] = "x"
    assert _errors(result)


def test_labels_may_name_the_four_front_page_fields(result):
    result["metadata"]["labels"] = {"coram": "Bench", "judgment_date": "Date of Judgment"}
    assert not _errors(result)


def test_labels_may_not_name_another_field(result):
    result["metadata"]["labels"] = {"court": "Court"}
    assert _errors(result)


def test_a_label_must_be_a_string(result):
    result["metadata"]["labels"] = {"coram": 3}
    assert _errors(result)


def test_a_missing_required_key_is_rejected(result):
    del result["paragraphs"]
    assert _errors(result)


def test_a_paragraph_number_must_be_a_string(result):
    result["paragraphs"][0]["number"] = 1
    assert _errors(result)


def test_a_box_must_have_four_numbers(result):
    broken = copy.deepcopy(result)
    broken["paragraphs"][0]["boxes"][0]["bbox"] = [1, 2, 3]
    assert _errors(broken)


def test_a_verification_status_outside_the_list_is_rejected(result):
    result["verification"]["status"] = "great"
    assert _errors(result)


def test_the_schema_is_packaged():
    text = (resources.files("nzcaseparse") / "data" / "judgment.schema.json").read_text(encoding="utf-8")
    assert json.loads(text)["$schema"].endswith("2020-12/schema")


@pytest.mark.parametrize("key", ["source_site", "source_url"])
def test_a_result_without_a_source_link_key_is_rejected(result, key):
    del result[key]
    assert _errors(result)


@pytest.mark.parametrize("key", ["source_site", "source_url"])
def test_a_stub_without_a_source_link_key_is_rejected(key):
    stub = unsupported_result("x.pdf", "no_text_layer")
    del stub[key]
    assert _errors(stub)


def test_the_parser_writes_null_for_a_link_it_was_not_given(result):
    assert (result["source_site"], result["source_url"]) == (None, None)


def test_a_linked_result_validates(result):
    result.update(source_site="jdo", source_url="https://example.org/a.pdf")
    assert _errors(result) == []
