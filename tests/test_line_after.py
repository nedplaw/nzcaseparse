from nzcaseparse.layout import group_lines
from nzcaseparse.metadata.line_after import line_after
from tests.factories import make_doc, word

FOOTER = "SMITH v JONES [2020] NZSC 92 [30 January 2020]"


def _w(text, top, page=1):
    return word(text, 113.0, top, width=len(text) * 6, page=page)


def _after(pages, index, page=1):
    doc = make_doc(pages)
    lines = group_lines(doc.page_elements(page))
    found = line_after(doc, lines, index, page)
    return found.text if found else None


def test_the_next_line_on_the_page_is_returned():
    assert _after({1: [_w("A", 100), _w("B", 114)]}, 0) == "B"


def test_the_running_footer_is_skipped():
    assert _after({1: [_w("A", 700), _w(FOOTER, 740)], 2: [_w("Next page", 100)]}, 0) == "Next page"


def test_a_line_that_looks_like_a_footer_is_skipped_even_when_it_is_not_in_the_footer_run():
    assert _after({1: [_w("A", 100), _w(FOOTER, 114), _w("C", 300)]}, 0) == "C"


def test_when_only_the_footer_is_left_the_first_line_of_the_next_page_is_returned():
    assert _after({1: [_w("A", 700), _w(FOOTER, 740)], 2: [_w("First", 100), _w("Second", 114)]}, 0) == "First"


def test_the_last_page_has_no_line_after_its_last_line():
    assert _after({1: [_w("A", 100)]}, 0) is None


def test_an_empty_next_page_gives_none():
    assert _after({1: [_w("A", 100)], 2: []}, 0) is None


def test_a_footer_that_wraps_over_two_lines_is_skipped():
    pages = {1: [_w("A", 700), _w("SMITH v JONES", 726), _w("[2020] NZSC 92 [30 January 2020]", 740)], 2: [_w("Next page", 100)]}
    assert _after(pages, 0) == "Next page"
