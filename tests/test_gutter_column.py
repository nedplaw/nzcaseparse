from nzcaseparse.gutter_column import GutterColumn, calibrate_gutter_column, strip_gutter_column
from nzcaseparse.layout import Line
from tests.factories import make_doc, word


def _row(top, number="10", side="right", text="the quoted line of text"):
    body = word(text, 100.0, top, width=200.0)
    if side == "right":
        return [body, word(number, 400.0, top, width=12.0)]
    return [word(number, 60.0, top, width=12.0), word(text, 100.0, top, width=200.0)]


def _doc(rows):
    return make_doc({1: [e for row in rows for e in row]})


def test_three_right_numbers_at_one_x_make_a_right_column():
    column = calibrate_gutter_column(_doc([_row(100.0 + 20 * i, "5") for i in range(3)]))
    assert column == GutterColumn(left=None, right=(396.0, 404.0))


def test_three_left_numbers_make_a_left_column():
    column = calibrate_gutter_column(_doc([_row(100.0 + 20 * i, "15", side="left") for i in range(3)]))
    assert column == GutterColumn(left=(56.0, 64.0), right=None)


def test_two_numbers_are_not_a_column():
    assert calibrate_gutter_column(_doc([_row(100.0 + 20 * i) for i in range(2)])) == GutterColumn()


def test_zero_counts_as_a_multiple_of_five():
    assert calibrate_gutter_column(_doc([_row(100.0 + 20 * i, "0") for i in range(3)])).right is not None


def test_a_number_that_is_not_a_multiple_of_five_does_not_make_a_column():
    assert calibrate_gutter_column(_doc([_row(100.0 + 20 * i, "7") for i in range(3)])) == GutterColumn()


def test_a_four_digit_number_does_not_make_a_column():
    assert calibrate_gutter_column(_doc([_row(100.0 + 20 * i, "1000") for i in range(3)])) == GutterColumn()


def test_a_number_run_into_its_text_does_not_make_a_column():
    rows = []
    for i in range(3):
        top = 100.0 + 20 * i
        rows.append([word("the quoted line of text", 100.0, top, width=200.0), word("10", 304.0, top, width=12.0)])
    assert calibrate_gutter_column(_doc(rows)) == GutterColumn()


def test_a_number_exactly_8pt_from_its_text_makes_a_column():
    rows = []
    for i in range(3):
        top = 100.0 + 20 * i
        rows.append([word("the quoted line of text", 100.0, top, width=200.0), word("10", 308.0, top, width=12.0)])
    assert calibrate_gutter_column(_doc(rows)).right == (304.0, 312.0)


def test_the_commonest_x_wins():
    rows = [_row(100.0 + 20 * i) for i in range(3)]
    rows.append([word("text", 100.0, 300.0, width=40.0), word("5", 450.0, 300.0, width=6.0)])
    assert calibrate_gutter_column(_doc(rows)).right == (396.0, 404.0)


def test_only_the_first_three_pages_are_read():
    elements = {n: [] for n in range(1, 6)}
    for page in (4, 5):
        elements[page] = [e for i in range(3) for e in _row(100.0 + 20 * i)]
    elements[1] = [word("text", 100.0, 100.0)]
    assert calibrate_gutter_column(make_doc(elements)) == GutterColumn()


def test_a_single_span_line_is_never_a_column_candidate():
    assert calibrate_gutter_column(_doc([[word("10", 400.0, 100.0 + 20 * i, width=12.0)] for i in range(4)])) == GutterColumn()


def test_a_number_in_the_column_is_stripped_from_the_end_of_its_line():
    line = Line(page=1, elements=_row(100.0)[0:2])
    stripped = strip_gutter_column(line, GutterColumn(right=(396.0, 404.0)))
    assert [e.text for e in stripped.elements] == ["the quoted line of text"]


def test_any_bare_number_in_the_column_is_stripped_not_only_multiples_of_five():
    line = Line(page=1, elements=_row(100.0, "7"))
    assert len(strip_gutter_column(line, GutterColumn(right=(396.0, 404.0))).elements) == 1


def test_a_number_in_the_column_is_stripped_from_the_start_of_its_line():
    line = Line(page=1, elements=_row(100.0, "15", side="left"))
    assert [e.text for e in strip_gutter_column(line, GutterColumn(left=(56.0, 64.0))).elements] == ["the quoted line of text"]


def test_a_number_outside_the_column_is_kept_and_the_same_line_returned():
    line = Line(page=1, elements=_row(100.0))
    assert strip_gutter_column(line, GutterColumn(right=(300.0, 308.0))) is line


def test_text_in_the_column_is_kept():
    line = Line(page=1, elements=[word("the", 100.0, 100.0, width=20.0), word("word", 400.0, 100.0, width=24.0)])
    assert strip_gutter_column(line, GutterColumn(right=(396.0, 404.0))) is line


def test_a_four_digit_number_in_the_column_is_kept():
    line = Line(page=1, elements=_row(100.0, "1000"))
    assert strip_gutter_column(line, GutterColumn(right=(396.0, 404.0))) is line


def test_a_line_of_one_span_is_never_stripped():
    line = Line(page=1, elements=[word("10", 400.0, 100.0, width=12.0)])
    assert strip_gutter_column(line, GutterColumn(left=(396.0, 404.0), right=(396.0, 404.0))) is line


def test_both_ends_can_be_stripped_from_one_line():
    line = Line(page=1, elements=[word("5", 60.0, 100.0, width=6.0), word("text of the line", 100.0, 100.0, width=100.0),
                                  word("10", 400.0, 100.0, width=12.0)])
    stripped = strip_gutter_column(line, GutterColumn(left=(56.0, 64.0), right=(396.0, 404.0)))
    assert [e.text for e in stripped.elements] == ["text of the line"]


def test_the_column_edges_are_inclusive():
    line = Line(page=1, elements=[word("text", 100.0, 100.0, width=40.0), word("10", 404.0, 100.0, width=12.0)])
    assert len(strip_gutter_column(line, GutterColumn(right=(396.0, 404.0))).elements) == 1


def _right_rows(gap, number="10", count=3):
    return [[word("the quoted line of text", 100.0, 100.0 + 20 * i, width=200.0),
             word(number, 300.0 + gap, 100.0 + 20 * i, width=12.0)] for i in range(count)]


def _left_rows(gap, number="10", count=3):
    return [[word(number, 60.0, 100.0 + 20 * i, width=12.0),
             word("the quoted line of text", 72.0 + gap, 100.0 + 20 * i, width=200.0)] for i in range(count)]


def test_a_right_number_7pt_from_its_text_is_not_a_column():
    assert calibrate_gutter_column(_doc(_right_rows(7.0))) == GutterColumn()


def test_a_left_number_7pt_from_its_text_is_not_a_column_and_8pt_is():
    assert calibrate_gutter_column(_doc(_left_rows(7.0))) == GutterColumn()
    assert calibrate_gutter_column(_doc(_left_rows(8.0))).left == (56.0, 64.0)


def test_a_three_digit_number_makes_a_column():
    assert calibrate_gutter_column(_doc(_right_rows(20.0, "105"))).right is not None


def test_a_column_on_the_third_page_is_found():
    rows = [e for row in _right_rows(20.0) for e in row]
    assert calibrate_gutter_column(make_doc({1: [word("text", 100.0, 50.0)], 2: [], 3: rows})).right is not None


def test_a_number_at_the_low_edge_of_the_column_is_stripped():
    line = Line(page=1, elements=[word("text", 100.0, 100.0, width=40.0), word("10", 396.0, 100.0, width=12.0)])
    assert len(strip_gutter_column(line, GutterColumn(right=(396.0, 404.0))).elements) == 1
