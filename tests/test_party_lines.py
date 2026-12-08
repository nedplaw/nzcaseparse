from nzcaseparse.elements import Element
from nzcaseparse.layout import Line
from nzcaseparse.metadata.party_lines import push_name_line, synthetic_line, synthetic_span
from tests.factories import word


def _line(text, top, size=12.0, page=1, x0=181.0):
    return Line(page=page, elements=[word(text, x0, top, size=size, width=len(text) * 6, page=page)])


# -- synthetic_line ------------------------------------------------------------

def test_a_synthetic_line_carries_the_new_text_with_the_source_box_and_size():
    source = _line("BETWEEN KHOI VAN NGUYEN", 100.0, size=11.0)
    made = synthetic_line(source, "KHOI VAN NGUYEN")
    assert made.text == "KHOI VAN NGUYEN"
    assert made.bbox == source.bbox and made.page == source.page
    assert made.elements[0].size == 11.0


def test_a_synthetic_line_keeps_the_first_font_that_is_printed():
    source = Line(page=1, elements=[Element(page=1, bbox=(0, 0, 5, 5), text="A", size=12.0, font=None),
                                    Element(page=1, bbox=(5, 0, 9, 5), text="B", size=12.0, font="Times")])
    assert synthetic_line(source, "X").elements[0].font == "Times"


def test_a_synthetic_line_from_a_line_with_no_size_has_no_size():
    source = Line(page=1, elements=[Element(page=1, bbox=(0, 0, 5, 5), text="A")])
    assert synthetic_line(source, "X").elements[0].size is None


# -- synthetic_span ------------------------------------------------------------

def test_a_synthetic_span_is_boxed_over_the_lines_on_the_first_page():
    a, b = _line("AAAA", 100.0), _line("BBBB", 115.0)
    made = synthetic_span([a, b], "AAAA BBBB")
    assert made.text == "AAAA BBBB"
    assert made.bbox == (181.0, 100.0, max(a.bbox[2], b.bbox[2]), b.bbox[3])


def test_a_synthetic_span_ignores_lines_on_later_pages():
    a, b = _line("AAAA", 100.0), _line("BBBB", 40.0, page=2)
    assert synthetic_span([a, b], "AAAA BBBB").bbox == a.bbox


def test_a_synthetic_span_takes_the_largest_font_size():
    a, b = _line("AAAA", 100.0, size=10.0), _line("BBBB", 115.0, size=12.0)
    assert synthetic_span([a, b], "x").elements[0].size == 12.0


# -- push_name_line ------------------------------------------------------------

def test_a_close_line_joins_the_last_group():
    groups = [[_line("A", 100.0)]]
    push_name_line(groups, _line("B", 114.0))
    assert [len(g) for g in groups] == [2]


def test_a_far_line_starts_a_new_group():
    groups = [[_line("A", 100.0)]]
    push_name_line(groups, _line("B", 128.0))
    assert [len(g) for g in groups] == [1, 1]


def test_the_first_line_starts_the_first_group():
    groups = []
    push_name_line(groups, _line("A", 100.0))
    assert [len(g) for g in groups] == [1]


def test_a_new_page_starts_a_new_group():
    groups = [[_line("A", 700.0)]]
    push_name_line(groups, _line("B", 60.0, page=2))
    assert [len(g) for g in groups] == [1, 1]
