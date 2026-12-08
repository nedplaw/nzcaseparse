import pymupdf
import pytest

from nzcaseparse.footnote_rule import find_footnote_rule

PAGE_WIDTH, PAGE_HEIGHT = 595.2, 841.8


def _page(rules, below_size=10, below_y=620, page_index=1, body_lines=20):
    """A document whose page `page_index` has 12pt body text, the given rules
    (each `(x0, x1, y)`), and one line of `below_size` text at `below_y`."""
    doc = pymupdf.open()
    for _ in range(page_index + 1):
        page = doc.new_page(width=PAGE_WIDTH, height=PAGE_HEIGHT)
        for k in range(body_lines):
            page.insert_text((113, 100 + k * 20), "Body text of the judgment runs on here.", fontsize=12)
        for x0, x1, y in rules:
            page.draw_line((x0, y), (x1, y), width=0.5)
        page.insert_text((135, below_y), "Attorney-General [2005] NZSC 38, [2006] 1 NZLR 289.", fontsize=below_size)
    return doc, doc[page_index]


# -- the short rule that opens a page's footnotes ---------------------------

def test_a_short_rule_at_the_left_margin_is_the_footnote_rule():
    _, page = _page([(113, 257, 603)])
    assert find_footnote_rule(page) == pytest.approx(603, abs=1.5)


def test_a_page_with_no_rule_has_no_footnote_rule():
    _, page = _page([])
    assert find_footnote_rule(page) is None


def test_a_rule_that_is_too_short_or_too_long_is_ignored():
    _, page = _page([(113, 150, 603), (113, 480, 640)], below_size=12)
    assert find_footnote_rule(page) is None


def test_a_thick_rect_is_not_a_rule():
    doc = pymupdf.open()
    page = doc.new_page(width=PAGE_WIDTH, height=PAGE_HEIGHT)
    page.draw_rect(pymupdf.Rect(113, 600, 257, 610), fill=(0, 0, 0))
    assert find_footnote_rule(page) is None


def test_a_short_centred_footer_rule_does_not_beat_the_rule_at_the_margin():
    _, page = _page([(113, 257, 603), (302, 393, 769)])
    assert find_footnote_rule(page) == pytest.approx(603, abs=1.5)


def test_with_no_rule_at_the_margin_the_lowest_short_rule_wins():
    _, page = _page([(185, 342, 400), (185, 342, 450)])
    assert find_footnote_rule(page) == pytest.approx(450, abs=1.5)


# -- the full-width continuation separator ----------------------------------

def test_a_full_width_rule_over_smaller_type_is_the_footnote_rule():
    _, page = _page([(113, 523, 603)], below_size=10)
    assert find_footnote_rule(page) == pytest.approx(603, abs=1.5)


def test_a_full_width_rule_over_body_size_type_is_not_a_footnote_rule():
    _, page = _page([(113, 523, 603)], below_size=12)
    assert find_footnote_rule(page) is None


def test_a_full_width_rule_on_page_one_is_not_a_footnote_rule():
    _, page = _page([(113, 523, 603)], below_size=9, page_index=0)
    assert find_footnote_rule(page) is None


def test_only_the_lowest_full_width_rule_is_considered():
    _, page = _page([(113, 523, 603), (113, 523, 500)], below_size=10)
    assert find_footnote_rule(page) == pytest.approx(603, abs=1.5)
