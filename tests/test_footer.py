from nzcaseparse.metadata.footer import judgment_date_from_footer, set_footer
from nzcaseparse.metadata.model import Field, Metadata
from tests.factories import PAGE_H, make_doc, word

FOOTER = "SMITH v JONES [2020] NZSC 92 [30 January 2020]"


def _w(text, top, x0=113.0, page=1):
    return word(text, x0, top, width=len(text) * 6, page=page)


def _footer(doc):
    md = Metadata()
    set_footer(doc, md)
    return md


# -- set_footer -------------------------------------------------------------------

def test_the_page_one_footer_is_read_with_its_box():
    doc = make_doc({1: [_w("Some body text", 100), _w(FOOTER, 740)]})
    md = _footer(doc)
    field = md.fields["footer"]
    assert field.value == FOOTER
    assert (field.page, field.bbox[1]) == (1, 740)


def test_a_footer_that_wraps_over_two_lines_is_joined():
    doc = make_doc({1: [_w("Some body text", 100), _w("SMITH v JONES", 726), _w("[2020] NZSC 92 [30 January 2020]", 740)]})
    assert _footer(doc).fields["footer"].value == "SMITH v JONES [2020] NZSC 92 [30 January 2020]"


def test_a_footer_above_the_bottom_band_is_not_read():
    doc = make_doc({1: [_w(FOOTER, PAGE_H * 0.5)]})
    md = _footer(doc)
    assert "footer" not in md.fields and md.unverified == ["footer"]


def test_a_line_just_inside_the_band_counts_and_one_just_outside_does_not():
    inside = make_doc({1: [_w(FOOTER, PAGE_H * 0.78 + 1)]})
    outside = make_doc({1: [_w(FOOTER, PAGE_H * 0.78 - 1)]})
    assert "footer" in _footer(inside).fields and "footer" not in _footer(outside).fields


def test_a_line_exactly_on_the_edge_of_the_band_counts():
    doc = make_doc({1: [_w(FOOTER, 0.78 * PAGE_H)]})
    assert "footer" in _footer(doc).fields


def test_the_footers_box_covers_all_of_its_lines():
    doc = make_doc({1: [_w("Some body text", 100), _w("SMITH v JONES", 726), _w("[2020] NZSC 92 [30 January 2020]", 740)]})
    field = _footer(doc).fields["footer"]
    assert field.bbox[1] == 726 and field.bbox[3] == 740 + 12 * 1.15


def test_bottom_text_that_is_not_a_footer_is_unverified():
    doc = make_doc({1: [_w("Some body text", 740)]})
    assert _footer(doc).unverified == ["footer"]


def test_a_page_with_no_text_has_no_footer():
    doc = make_doc({1: []})
    assert _footer(doc).unverified == ["footer"]


def test_only_page_one_is_read():
    doc = make_doc({1: [_w("Some body text", 100)], 2: [_w(FOOTER, 740)]})
    assert "footer" not in _footer(doc).fields


def test_the_band_is_a_fraction_of_the_pages_own_height():
    doc = make_doc({1: [_w(FOOTER, 700)]}, height=1000.0)
    assert "footer" not in _footer(doc).fields
    doc = make_doc({1: [_w(FOOTER, 790)]}, height=1000.0)
    assert "footer" in _footer(doc).fields


# -- judgment_date_from_footer --------------------------------------------------------

def _md(footer=FOOTER, judgment_date=None, unverified=()):
    md = Metadata()
    if footer is not None:
        md.fields["footer"] = Field(value=footer, page=1, bbox=(1.0, 2.0, 3.0, 4.0), boxes=[{"page": 1, "bbox": (1.0, 2.0, 3.0, 4.0)}])
    if judgment_date is not None:
        md.fields["judgment_date"] = Field(value=judgment_date)
    md.unverified.extend(unverified)
    return md


def test_the_date_at_the_end_of_the_footer_is_the_judgment_date_boxed_on_the_footer():
    md = _md(unverified=["judgment_date", "coram"])
    judgment_date_from_footer(md)
    field = md.fields["judgment_date"]
    assert (field.value, field.page, field.bbox, field.boxes) == ("30 January 2020", 1, (1.0, 2.0, 3.0, 4.0), md.fields["footer"].boxes)
    assert md.unverified == ["coram"]


def test_a_judgment_date_already_read_is_left_alone():
    md = _md(judgment_date="1 May 2019", unverified=["coram"])
    judgment_date_from_footer(md)
    assert md.fields["judgment_date"].value == "1 May 2019"


def test_with_no_footer_nothing_happens():
    md = _md(footer=None, unverified=["judgment_date"])
    judgment_date_from_footer(md)
    assert "judgment_date" not in md.fields and md.unverified == ["judgment_date"]


def test_a_footer_with_no_trailing_bracketed_date_gives_nothing():
    for footer in ["SMITH v JONES [2020] NZSC 92", "SMITH v JONES [30 January 2020] more", "SMITH v JONES [30 jan 2020]"]:
        md = _md(footer=footer)
        judgment_date_from_footer(md)
        assert "judgment_date" not in md.fields


def test_trailing_spaces_after_the_bracket_are_allowed():
    md = _md(footer=FOOTER + "  ")
    judgment_date_from_footer(md)
    assert md.fields["judgment_date"].value == "30 January 2020"


def test_a_one_digit_day_is_taken():
    md = _md(footer="SMITH v JONES [2020] NZSC 92 [5 February 2020]")
    judgment_date_from_footer(md)
    assert md.fields["judgment_date"].value == "5 February 2020"


def test_without_an_unverified_entry_nothing_is_removed():
    md = _md(unverified=["coram"])
    judgment_date_from_footer(md)
    assert md.unverified == ["coram"]
