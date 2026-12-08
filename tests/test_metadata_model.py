from nzcaseparse.layout import Line
from nzcaseparse.metadata.model import Field, Metadata
from tests.factories import word


def _line(text, top, page=1, x0=100.0, width=100.0):
    return Line(page=page, elements=[word(text, x0, top, width=width, page=page)])


def test_a_field_set_from_lines_records_the_union_box_of_each_page():
    md = Metadata()
    md.set("counsel", "A for B", [_line("one", 100, x0=100, width=50), _line("two", 120, x0=120, width=60)])
    f = md.fields["counsel"]
    assert f.value == "A for B"
    assert f.boxes == [{"page": 1, "bbox": (100, 100, 180, 120 + 12 * 1.15)}]
    assert (f.page, f.bbox) == (1, f.boxes[0]["bbox"])


def test_lines_on_two_pages_give_one_box_per_page_and_the_first_page_is_the_main_one():
    md = Metadata()
    md.set("counsel", "x", [_line("a", 700, page=1), _line("b", 80, page=2)])
    f = md.fields["counsel"]
    assert [b["page"] for b in f.boxes] == [1, 2]
    assert f.page == 1 and f.bbox == f.boxes[0]["bbox"]


def test_a_field_set_without_lines_has_no_box():
    md = Metadata()
    md.set("court", "IN THE HIGH COURT")
    f = md.fields["court"]
    assert (f.page, f.bbox, f.boxes) == (None, None, [])


def test_italic_and_bold_runs_are_kept_on_the_field():
    md = Metadata()
    md.set("order_banner", "x", None, italic_runs=[{"text": "A v B"}], bold_runs=[{"text": "ORDER"}])
    assert md.fields["order_banner"].italic_runs == [{"text": "A v B"}]
    assert md.fields["order_banner"].bold_runs == [{"text": "ORDER"}]


def test_an_empty_value_marks_the_field_unverified_and_stores_nothing():
    for empty in (None, "", []):
        md = Metadata()
        md.set("court", empty)
        assert md.fields == {} and md.unverified == ["court"]


def test_a_field_is_listed_unverified_once():
    md = Metadata()
    md.set("court", None)
    md.set("court", "")
    assert md.unverified == ["court"]


def test_an_empty_value_never_overwrites_or_unverifies_a_field_that_is_already_set():
    md = Metadata()
    md.set("given_by", "the Court")
    md.set("given_by", None)
    assert md.fields["given_by"].value == "the Court" and md.unverified == []


def test_a_later_value_replaces_an_earlier_one():
    md = Metadata()
    md.set("court", "first")
    md.set("court", "second")
    assert md.fields["court"].value == "second"


def test_setting_a_value_does_not_clear_an_earlier_unverified_mark():
    md = Metadata()
    md.set("court", None)
    md.set("court", "IN THE HIGH COURT")
    assert md.unverified == ["court"]


def test_to_dict_gives_values_provenance_and_the_unverified_list():
    md = Metadata()
    md.set("court", "IN THE HIGH COURT", [_line("IN THE HIGH COURT", 100)])
    md.set("counsel", "x", [_line("a", 700, page=1), _line("b", 80, page=2)], italic_runs=[{"text": "i"}], bold_runs=[{"text": "b"}])
    md.set("given_by", "the Court")   # no box
    md.set("judge", None)
    d = md.to_dict()
    assert (d["court"], d["counsel"], d["given_by"]) == ("IN THE HIGH COURT", "x", "the Court")
    assert d["unverified"] == ["judge"]
    assert set(d["provenance"]) == {"court", "counsel"}
    assert set(d["provenance"]["court"]) == {"page", "bbox"}
    assert len(d["provenance"]["counsel"]["boxes"]) == 2
    assert d["provenance"]["counsel"]["italic_runs"] == [{"text": "i"}]
    assert d["provenance"]["counsel"]["bold_runs"] == [{"text": "b"}]


def test_a_field_defaults_to_no_runs():
    assert Field(value="x").italic_runs == [] and Field(value="x").bold_runs == []
