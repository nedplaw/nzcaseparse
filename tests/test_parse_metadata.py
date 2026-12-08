from nzcaseparse.calibrate import Thresholds
from nzcaseparse.metadata import parse_metadata
from tests.factories import make_doc, word

COURT = "IN THE SUPREME COURT OF NEW ZEALAND"
FOOTER = "SMITH v JONES [2020] NZSC 92 [30 January 2020]"


def _w(text, top, x0=113.0):
    return word(text, x0, top, width=len(text) * 6)


def test_the_front_matter_is_parsed_and_the_footer_added():
    doc = make_doc({1: [_w(COURT, 80), _w("[2020] NZSC 92", 94), _w("SMITH", 120), _w("v", 134), _w("JONES", 148), _w(FOOTER, 740)]})
    md = parse_metadata(doc)
    assert md.fields["court"].value == COURT
    assert md.fields["neutral_citation"].value == "[2020] NZSC 92"
    assert md.fields["footer"].value == FOOTER


def test_the_footer_date_is_the_judgment_date_when_no_label_gave_one():
    doc = make_doc({1: [_w(COURT, 80), _w(FOOTER, 740)]})
    md = parse_metadata(doc)
    assert md.fields["judgment_date"].value == "30 January 2020"
    assert "judgment_date" not in md.unverified


def test_a_labelled_judgment_date_is_kept():
    doc = make_doc({1: [_w(COURT, 80), _w("Judgment: 1 May 2019", 120), _w(FOOTER, 740)]})
    assert parse_metadata(doc).fields["judgment_date"].value == "1 May 2019"


def test_a_starred_note_on_page_one_becomes_coram_note():
    doc = make_doc({1: [_w(COURT, 80), _w("* Chambers J died before delivery.", 600), _w(FOOTER, 740)]})
    assert parse_metadata(doc).fields["coram_note"].value == "* Chambers J died before delivery."


def test_a_notice_above_the_court_line_becomes_the_suppression_banner():
    doc = make_doc({1: [_w("NOTE: PUBLICATION OF NAME PROHIBITED", 40), _w(COURT, 80), _w(FOOTER, 740)]})
    assert parse_metadata(doc).fields["suppression_banner"].value == "NOTE: PUBLICATION OF NAME PROHIBITED"



def test_a_judgment_heading_gives_the_type_and_the_judge():
    doc = make_doc({1: [_w(COURT, 80), _w("JUDGMENT OF THE COURT", 300), _w(FOOTER, 740)]})
    md = parse_metadata(doc)
    assert (md.fields["judgment_type"].value, md.fields["given_by"].value) == ("court", "the Court")


def test_the_table_of_contents_is_read_after_the_front_matter():
    doc = make_doc({1: [_w(COURT, 80), _w(FOOTER, 740), _w("Table of Contents", 200), _w("Introduction", 220),
                        word("[1]", 500.0, 220, width=24)]})
    md = parse_metadata(doc)
    assert [e["heading"] for e in md.fields["table_of_contents"].value] == ["Introduction"]


def test_thresholds_given_by_the_caller_are_used_in_place_of_a_fresh_calibration():
    elements = [_w(COURT, 80), _w(FOOTER, 740), _w("Table of Contents", 200), _w("Introduction", 220),
                word("[1]", 500.0, 220, width=24)]
    doc = make_doc({1: elements})
    doc.page(1).footnote_rule_top = 150.0
    assert "table_of_contents" in parse_metadata(doc, Thresholds(12.0, 20.0, 15.0)).unverified  # every line is a footnote
    assert parse_metadata(doc).fields["table_of_contents"].value  # calibrated here: 12pt text is the body


def test_the_reasons_index_is_read_after_the_table_of_contents():
    doc = make_doc({1: [_w(COURT, 80), _w(FOOTER, 740), _w("Glazebrook J [1]", 300), _w("Williams J [60]", 320)]})
    md = parse_metadata(doc)
    assert [e["judges"] for e in md.fields["reasons_index"].value] == [["Glazebrook J"], ["Williams J"]]


def test_a_bare_name_row_uses_the_coram_read_from_the_front_matter():
    doc = make_doc({1: [_w(COURT, 80), _w("Coram: Glazebrook J, Williams J", 100), _w(FOOTER, 740),
                        _w("Glazebrook J [1]", 300), _w("Williams [60]", 320)]})
    md = parse_metadata(doc)
    assert [e["judges"] for e in md.fields["reasons_index"].value] == [["Glazebrook J"], ["Williams"]]
