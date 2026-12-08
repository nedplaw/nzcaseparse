from nzcaseparse.layout import Line
from nzcaseparse.metadata.label_blocks import LabelScan, SecondaryLabel
from nzcaseparse.metadata.model import Metadata
from nzcaseparse.metadata.other_labels import set_other_labels
from tests.factories import word


def _line(text, top=100.0, page=1, x0=113.0, width=None):
    return Line(page=page, elements=[word(text, x0, top, width=width if width is not None else len(text) * 6, page=page)])


def _entry(label, *texts, top=100.0, page=1):
    return SecondaryLabel(label=label, values=list(texts), lines=[_line(t, top + 14 * i, page) for i, t in enumerate(texts)])


def _set(*entries):
    md = Metadata()
    set_other_labels(md, LabelScan(blocks={}, secondary=list(entries)))
    return md


def test_with_no_secondary_labels_the_field_is_absent_and_not_unverified():
    md = _set()
    assert "other_labels" not in md.fields and md.unverified == []


def test_each_secondary_label_is_one_entry_with_its_value_page_and_box():
    entry = _entry("Reissued", "5 May 2020", top=120.0, page=2)
    md = _set(entry)
    assert md.fields["other_labels"].value == [
        {"label": "Reissued", "value": "5 May 2020", "page": 2, "bbox": tuple(round(v, 2) for v in entry.lines[0].bbox)}]


def test_a_value_over_several_lines_is_joined_with_spaces_and_boxed_over_all_of_them():
    entry = _entry("Further submissions", "1 May", "2024", top=120.0)
    md = _set(entry)
    value = md.fields["other_labels"].value[0]
    assert value["value"] == "1 May 2024"
    assert value["bbox"][1] == round(entry.lines[0].bbox[1], 2) and value["bbox"][3] == round(entry.lines[1].bbox[3], 2)


def test_the_value_is_stripped():
    assert _set(_entry("Reissued", " 5 May ", ""))\
        .fields["other_labels"].value[0]["value"] == "5 May"


def test_a_label_with_no_value_text_has_an_empty_value():
    entry = SecondaryLabel(label="Reissued", values=[], lines=[_line("Reissued:")])
    assert _set(entry).fields["other_labels"].value[0]["value"] == ""


def test_the_entry_box_is_rounded_to_two_places():
    entry = SecondaryLabel(label="X", values=["y"], lines=[_line("y", top=100.123456, x0=113.987654, width=10.111111)])
    box = _set(entry).fields["other_labels"].value[0]["bbox"]
    assert all(round(v, 2) == v for v in box)
    assert box != entry.lines[0].bbox


def test_entries_keep_the_order_of_the_scan():
    md = _set(_entry("B", "2", top=100.0), _entry("A", "1", top=200.0))
    assert [e["label"] for e in md.fields["other_labels"].value] == ["B", "A"]


def test_the_field_is_boxed_over_the_entries_on_the_first_page_only():
    first = _entry("A", "1", top=100.0, page=1)
    second = _entry("B", "2", top=200.0, page=1)
    third = _entry("C", "3", top=100.0, page=2)
    field = _set(first, second, third).fields["other_labels"]
    assert field.page == 1
    assert len(field.boxes) == 1
    assert field.bbox == (min(first.lines[0].bbox[0], second.lines[0].bbox[0]), first.lines[0].bbox[1],
                          max(first.lines[0].bbox[2], second.lines[0].bbox[2]), second.lines[0].bbox[3])


def test_when_the_first_entry_is_on_a_later_page_that_page_is_used():
    field = _set(_entry("A", "1", page=3), _entry("B", "2", page=4)).fields["other_labels"]
    assert (field.page, len(field.boxes)) == (3, 1)


def test_the_first_page_is_that_of_the_first_line_of_the_first_entry():
    entry = SecondaryLabel(label="A", values=["1", "2"], lines=[_line("1", page=2), _line("2", top=20.0, page=3)])
    other = _entry("B", "3", page=3)
    field = _set(entry, other).fields["other_labels"]
    assert field.page == 2 and len(field.boxes) == 1


def test_the_label_is_passed_through_as_the_scan_gave_it():
    assert _set(_entry("Reissued ", "x")).fields["other_labels"].value[0]["label"] == "Reissued "


def test_an_entrys_page_is_that_of_its_first_line():
    entry = SecondaryLabel(label="A", values=["1", "2"], lines=[_line("1", page=2), _line("2", top=20.0, page=3)])
    assert _set(entry).fields["other_labels"].value[0]["page"] == 2


def test_the_entry_box_is_exactly_the_union_rounded_to_two_places():
    entry = SecondaryLabel(label="X", values=["y"], lines=[_line("y", top=100.123456, x0=113.987654, width=10.111111)])
    x0, top, x1, bottom = entry.lines[0].bbox
    assert _set(entry).fields["other_labels"].value[0]["bbox"] == (round(x0, 2), round(top, 2), round(x1, 2), round(bottom, 2))
    assert round(top, 2) != round(top, 1) and round(x0, 2) != round(x0, 1)


def test_the_field_box_covers_every_line_of_each_entry_on_the_first_page():
    entry = _entry("A", "1", "2", "3", top=100.0)
    field = _set(entry).fields["other_labels"]
    assert field.bbox == (min(l.bbox[0] for l in entry.lines), entry.lines[0].bbox[1],
                          max(l.bbox[2] for l in entry.lines), entry.lines[-1].bbox[3])
