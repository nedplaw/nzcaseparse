"""The label each field was printed under ("Coram", "Court", "Effective date of judgment"), kept as printed."""

from nzcaseparse.markdown import render_markdown
from tests.markdown_helpers import _doc
from tests.test_court_issued import COURT, _court, _line
from tests.test_label_blocks import _scan


# ── the scan keeps the label as printed ──────────────────────────────────

def test_a_primary_block_keeps_the_label_it_opened_with():
    scan = _scan("Hearings: 14 May 2015", "Bench: Elias CJ", "Representation: A Smith", "Judgement: 3 June 2015")
    assert {key: block.label for key, block in scan.blocks.items()} == {
        "hearing": "Hearings", "court": "Bench", "counsel": "Representation", "judgment": "Judgement"}


def test_the_label_keeps_its_printed_case():
    assert _scan("COUNSEL: A Smith").blocks["counsel"].label == "COUNSEL"


def test_a_label_printed_over_two_spaces_is_collapsed_to_one():
    assert _scan("Date  of  Judgment: 3 June 2015").blocks["judgment"].label == "Date of Judgment"


def test_a_second_counsel_label_does_not_replace_the_first():
    scan = _scan("Counsel: A Smith for the Appellant", "Appearance: B Jones for the Respondent")
    assert scan.blocks["counsel"].label == "Counsel"


def test_a_label_with_no_colon_is_kept_as_printed():
    assert _scan("Judgment 2 July 2013").blocks["judgment"].label == "Judgment"


# ── the metadata field ───────────────────────────────────────────────────

def test_labels_names_the_printed_label_of_each_field():
    md = _court([_line(COURT, 80), _line("Hearing: 14 May 2015", 120), _line("Court: Elias CJ, Tipping J", 134),
                 _line("Counsel: A Smith for the Appellant", 148), _line("Judgment: 3 June 2015", 162)])
    assert md.fields["labels"].value == {
        "hearing_date": "Hearing", "coram": "Court", "counsel": "Counsel", "judgment_date": "Judgment"}


def test_a_field_with_no_label_has_no_entry():
    md = _court([_line(COURT, 80), _line("Court: Elias CJ", 134)])
    assert md.fields["labels"].value == {"coram": "Court"}


def test_a_judgment_date_from_a_stand_in_label_keeps_that_label():
    md = _court([_line(COURT, 80), _line("Court: Elias CJ", 134), _line("Effective date of judgment: 3 June 2015", 148)])
    assert md.fields["labels"].value["judgment_date"] == "Effective date of judgment"
    assert "other_labels" not in md.fields


def test_a_judgment_date_printed_under_the_counsel_has_no_label_of_its_own():
    md = _court([_line(COURT, 80), _line("Counsel: A Smith for the Appellant", 120), _line("3 June 2015", 134)])
    assert md.fields["judgment_date"].value == "3 June 2015"
    assert md.fields["labels"].value == {"counsel": "Counsel"}


def test_with_no_labels_there_is_no_labels_field_and_it_is_not_unverified():
    md = _court([_line(COURT, 80)])
    assert "labels" not in md.fields
    assert "labels" not in md.unverified


def test_a_solicitors_label_is_not_one_of_the_four_and_is_not_recorded():
    md = _court([_line(COURT, 80), _line("Court: Elias CJ", 120), _line("Solicitors: Crown Law", 134)])
    assert md.fields["labels"].value == {"coram": "Court"}


def test_a_field_that_was_not_found_has_no_label():
    md = _court([_line(COURT, 80), _line("Counsel:", 120)])
    assert "labels" not in md.fields


# ── the Markdown table prints them as printed ────────────────────────────

def test_the_label_table_uses_the_printed_labels():
    doc = _doc(metadata={
        "hearing_date": "1 January 2024", "coram": ["Elias CJ"], "counsel": ["A for B"],
        "judgment_date": "30 January 2024",
        "labels": {"hearing_date": "Hearings", "coram": "Bench", "counsel": "Appearances",
                   "judgment_date": "Date of Judgment"}})
    lines = render_markdown(doc).splitlines()
    for label in ("Hearings", "Bench", "Appearances", "Date of Judgment"):
        assert any(line.startswith(f"| **{label}:** |") for line in lines)
    assert not any(line.startswith("| **Coram:**") for line in lines)


def test_a_field_with_no_printed_label_gets_the_usual_name():
    doc = _doc(metadata={"coram": ["Elias CJ"], "judgment_date": "30 January 2024", "labels": {"coram": "Court"}})
    lines = render_markdown(doc).splitlines()
    assert any(line.startswith("| **Court:** |") for line in lines)
    assert any(line.startswith("| **Judgment:** |") for line in lines)


def test_a_printed_label_is_escaped():
    doc = _doc(metadata={"coram": ["Elias CJ"], "labels": {"coram": "Cor*am"}})
    assert any(line.startswith("| **Cor\\*am:** |") for line in render_markdown(doc).splitlines())
