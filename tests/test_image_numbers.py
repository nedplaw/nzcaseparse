from nzcaseparse.elements import Element
from nzcaseparse.image_numbers import number_image_paragraphs

ONE_DIGIT, TWO_DIGITS = 13.2, 19.2


def _image(top, width):
    return (114.0, top, 114.0 + width, top + 11.0)


def _body():
    return [Element(page=1, bbox=(149, 100, 500, 112), text="body", size=12.0)]


def _ten_fitting_pictures():
    widths = [ONE_DIGIT] * 9 + [TWO_DIGITS]
    return {1: [_image(100 + 40 * i, w) for i, w in enumerate(widths)]}


def test_pictures_are_numbered_by_position_when_their_widths_fit():
    widths = [ONE_DIGIT] * 9 + [TWO_DIGITS] * 3
    images = {1: [_image(100 + 40 * i, w) for i, w in enumerate(widths[:6])],
              2: [_image(100 + 40 * i, w) for i, w in enumerate(widths[6:])]}
    elements = _body()
    assert number_image_paragraphs(images, elements) is True
    numbers = [e.text for e in elements if e.font == "image"]
    assert numbers == [f"[{n}]" for n in range(1, 13)]


def test_numbered_pictures_take_the_body_size_of_their_page():
    images = _ten_fitting_pictures()
    elements = _body()
    number_image_paragraphs(images, elements)
    assert {e.size for e in elements if e.font == "image"} == {12.0}


def test_elements_stay_in_reading_order_after_pictures_are_added():
    images = _ten_fitting_pictures()
    elements = _body()
    number_image_paragraphs(images, elements)
    keys = [(e.page, e.bbox[1], e.bbox[0]) for e in elements]
    assert keys == sorted(keys)


def test_a_picture_with_the_wrong_width_means_none_are_used():
    widths = [ONE_DIGIT] * 12     # the tenth picture should be two digits wide
    images = {1: [_image(100 + 40 * i, w) for i, w in enumerate(widths)]}
    elements = _body()
    assert number_image_paragraphs(images, elements) is False
    assert not any(e.font == "image" for e in elements)


def test_text_markers_in_the_margin_mean_no_pictures_are_used():
    widths = [ONE_DIGIT] * 9 + [TWO_DIGITS] * 3   # every width fits, so only the text marker stops it
    images = {1: [_image(100 + 40 * i, w) for i, w in enumerate(widths)]}
    elements = [Element(page=1, bbox=(113, 100, 131, 112), text="[1]", size=12.0)]
    assert number_image_paragraphs(images, elements) is False


def test_too_few_pictures_are_not_used():
    images = {1: [_image(100 + 40 * i, ONE_DIGIT) for i in range(9)]}
    elements = _body()
    assert number_image_paragraphs(images, elements) is False


def test_pictures_outside_the_margin_column_are_not_candidates():
    images = {1: [(300.0, 100 + 40 * i, 313.2, 111 + 40 * i) for i in range(12)]}
    assert number_image_paragraphs(images, _body()) is False
