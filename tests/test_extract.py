from pathlib import Path

import pymupdf
import pytest

from nzcaseparse.extract import _line_elements, extract_document, repair_glyphs, undouble


# -- glyph clean-up ---------------------------------------------------------

def test_undouble_collapses_a_synthetic_bold_double_strike():
    assert undouble("CCrreeaattiioonn") == "Creation"


def test_undouble_leaves_ordinary_words_alone():
    assert undouble("Creation") == "Creation"
    assert undouble("Wellington") == "Wellington"


def test_undouble_leaves_short_doubled_words_alone():
    assert undouble("aabb") == "aabb"
    assert undouble("ee") == "ee"


def test_undouble_leaves_non_letters_alone():
    assert undouble("1122334455") == "1122334455"


def test_repair_glyphs_turns_greek_omicron_tonos_next_to_a_latin_letter_into_o_acute():
    assert repair_glyphs("Kόs JJ)") == "Kós JJ)"
    assert repair_glyphs("(Kόs P, Harrison and Winkelmann JJ)") == "(Kós P, Harrison and Winkelmann JJ)"


def test_repair_glyphs_leaves_real_greek_and_plain_text_alone():
    assert repair_glyphs("ό") == "ό"
    assert repair_glyphs("λόγος") == "λόγος"
    assert repair_glyphs("Kós") == "Kós"


# -- spans of one line, from PyMuPDF's own dictionary shape -----------------

def _raw(text, x0=100.0, flags=0, size=12.0):
    return {"text": text, "bbox": (x0, 100.0, x0 + 10.0, 112.0), "size": size, "font": "TimesNewRomanPSMT", "flags": flags}


def test_the_superscript_flag_is_bit_zero_of_the_span_flags():
    plain, raised, other_flag = (_line_elements({"spans": [_raw("1", flags=f)]}, 1)[0] for f in (0, 1, 2))
    assert (plain.superscript, raised.superscript, other_flag.superscript) == (False, True, False)


def test_a_whitespace_only_span_is_dropped_and_recorded_on_the_span_before_it():
    line = {"spans": [_raw("word", x0=100.0), _raw(" ", x0=130.0), _raw("next", x0=140.0)]}
    first, second = _line_elements(line, 1)
    assert (first.text, first.space_after) == ("word", True)
    assert (second.text, second.space_before) == ("next", True)


def test_a_whitespace_only_span_at_the_start_of_a_line_is_recorded_on_the_span_after_it():
    first, = _line_elements({"spans": [_raw(" ", x0=90.0), _raw("word", x0=100.0)]}, 1)
    assert first.space_before is True


def test_a_span_with_no_printed_whitespace_records_none():
    first, = _line_elements({"spans": [_raw("word")]}, 1)
    assert (first.space_before, first.space_after) == (False, False)


def test_whitespace_does_not_carry_from_one_line_to_the_next():
    first, = _line_elements({"spans": [_raw("one", x0=100.0), _raw(" ", x0=130.0)]}, 1)
    second, = _line_elements({"spans": [_raw("two", x0=100.0)]}, 1)
    assert first.space_after is True
    assert second.space_before is False


def test_glyph_clean_up_is_applied_to_each_span():
    first, = _line_elements({"spans": [_raw("CCrreeaattiioonn")]}, 1)
    assert first.text == "Creation"


# -- extract_document on a constructed PDF ----------------------------------

@pytest.fixture
def pdf_path(tmp_path) -> Path:
    doc = pymupdf.open()
    first = doc.new_page(width=595.2, height=841.8)
    first.insert_text((113, 100), "Appeal in ", fontsize=12, fontname="helv")
    first.insert_text((160, 100), "R v M", fontsize=12, fontname="tiit")
    first.insert_text((113, 130), "A second line of body text.", fontsize=11.456, fontname="helv")
    second = doc.new_page(width=612, height=792)
    second.insert_text((100, 100), "Page two.", fontsize=12, fontname="helv")
    path = tmp_path / "constructed.pdf"
    doc.save(path)
    doc.close()
    return path


def test_the_document_remembers_the_file_name_not_the_path(pdf_path):
    assert extract_document(pdf_path).source == "constructed.pdf"


def test_pages_are_numbered_from_one_with_their_own_size(pdf_path):
    pages = extract_document(pdf_path).pages
    assert [(p.number, round(p.width, 1), round(p.height, 1)) for p in pages] == [(1, 595.2, 841.8), (2, 612.0, 792.0)]


def test_every_span_carries_page_box_text_size_and_font(pdf_path):
    spans = extract_document(pdf_path).elements
    assert [(e.page, e.text) for e in spans] == [
        (1, "Appeal in"), (1, "R v M"), (1, "A second line of body text."), (2, "Page two.")]
    first = spans[0]
    assert first.size == 12.0
    assert first.bbox[0] == pytest.approx(113, abs=0.5)
    assert first.font is not None
    assert "ital" in spans[1].font.lower()


def test_size_is_rounded_to_two_places(pdf_path):
    assert extract_document(pdf_path).elements[2].size == 11.46


def test_whitespace_the_extractor_strips_is_recorded_on_the_span(pdf_path):
    first = extract_document(pdf_path).elements[0]
    assert first.text == "Appeal in"
    assert first.space_after is True
    assert first.space_before is False


def test_a_plain_file_is_not_marked_repaired_or_number_imaged(pdf_path):
    doc = extract_document(pdf_path)
    assert doc.repaired is False
    assert doc.numbers_from_images is False


def test_a_page_without_a_footnote_rule_has_none(pdf_path):
    assert [p.footnote_rule_top for p in extract_document(pdf_path).pages] == [None, None]


def test_a_missing_file_raises(tmp_path):
    with pytest.raises(Exception):
        extract_document(tmp_path / "absent.pdf")
