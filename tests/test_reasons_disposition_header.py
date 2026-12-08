from nzcaseparse.layout import group_lines
from nzcaseparse.metadata.model import Metadata
from nzcaseparse.metadata.reasons_disposition_header import boxed_heading_keys, read_disposition_header
from tests.factories import make_doc, word


def _lines(*texts, x0=100.0, gap=30.0):
    elements = [word(text, x0, 100.0 + gap * i, width=len(text) * 6) for i, text in enumerate(texts)]
    return group_lines(make_doc({1: elements}).page_elements(1))


def _read(texts, md=None, index=0, **kwargs):
    return read_disposition_header(_lines(*texts, **kwargs), index, md or Metadata())


def test_a_court_heading_is_the_court_with_no_writer():
    header = _read(["REASONS OF THE COURT"])
    assert header.judges == ["the Court"] and header.inline_given_by == [] and header.wrap_line is None


def test_a_heading_that_names_a_judge_gives_that_judge():
    assert _read(["REASONS OF GLAZEBROOK J"]).judges == ["GLAZEBROOK J"]


def test_a_court_heading_with_a_trailing_description_is_still_the_court():
    assert _read(["JUDGMENT OF THE COURT GRANTING LEAVE TO INTERVENE"]).judges == ["the Court"]


def test_a_line_in_lower_case_is_not_a_heading():
    assert _read(["Reasons of the Court"]) is None


def test_a_line_that_is_not_a_heading_is_not_one():
    assert _read(["SOME OTHER CAPITALS"]) is None


def test_delivered_by_ending_the_heading_takes_the_names_on_the_next_line():
    lines = _lines("JUDGMENT OF THE COURT ON COSTS DELIVERED BY", "GLAZEBROOK J")
    header = read_disposition_header(lines, 0, Metadata())
    assert header.inline_given_by == ["GLAZEBROOK J"] and header.wrap_line is lines[1]


def test_delivered_by_with_the_writer_on_the_same_line():
    header = _read(["JUDGMENT OF THE COURT ON COSTS DELIVERED BY GLAZEBROOK J"])
    assert header.inline_given_by == ["GLAZEBROOK J"] and header.wrap_line is None


def test_delivered_by_ending_the_heading_with_a_next_line_that_is_not_a_list_gives_no_writer():
    header = _read(["JUDGMENT OF THE COURT ON COSTS DELIVERED BY", "Some prose"])
    assert header.inline_given_by == [] and header.wrap_line is None


def test_a_whole_attribution_on_the_next_line_is_the_writer_and_is_taken_in():
    lines = _lines("JUDGMENT OF THE COURT AS TO COSTS", "DELIVERED BY WILLIAM YOUNG J")
    header = read_disposition_header(lines, 0, Metadata())
    assert header.inline_given_by == ["WILLIAM YOUNG J"] and header.wrap_line is lines[1]


def test_an_attribution_line_that_is_not_a_judge_list_is_ignored():
    header = _read(["JUDGMENT OF THE COURT AS TO COSTS", "DELIVERED BY somebody"])
    assert header.inline_given_by == [] and header.wrap_line is None


def test_an_attribution_on_the_next_line_is_ignored_when_the_heading_has_its_own_delivered_by():
    lines = _lines("JUDGMENT OF THE COURT DELIVERED BY SMITH J", "DELIVERED BY JONES J")
    header = read_disposition_header(lines, 0, Metadata())
    assert header.inline_given_by == ["SMITH J"] and header.wrap_line is None


def _md(**fields):
    md = Metadata()
    for name, value in fields.items():
        md.set(name, value)
    return md


def test_a_bare_heading_is_the_panel():
    assert _read(["REASONS"], _md(coram=["A J", "B J"])).judges == ["A J", "B J"]


def test_a_bare_heading_with_no_panel_is_the_one_who_gave_the_judgment():
    assert _read(["REASONS"], _md(given_by="SMITH J")).judges == ["SMITH J"]
    assert _read(["REASONS"], _md()).judges == []


def test_a_bare_heading_after_an_individuals_judgment_is_that_individual():
    md = _md(judgment_type="individual", given_by="McGRATH J ON BAIL", coram=["A J", "B J"])
    assert _read(["REASONS"], md).judges == ["McGRATH J ON BAIL"]


def test_a_court_judgment_leaves_a_bare_heading_to_the_panel():
    md = _md(judgment_type="court", given_by="the Court", coram=["A J", "B J"])
    assert _read(["REASONS"], md).judges == ["A J", "B J"]


def test_an_individual_with_no_given_by_leaves_it_to_the_panel():
    assert _read(["REASONS"], _md(judgment_type="individual", coram=["A J"])).judges == ["A J"]


def test_a_summary_of_reasons_makes_a_bare_heading_unsigned():
    md = _md(summary_of_reasons_heading={"heading": "SUMMARY OF REASONS", "given_by": None}, coram=["A J"])
    assert _read(["REASONS"], md).judges == []


def test_a_summary_heading_that_is_empty_does_not_count():
    md = Metadata()
    md.fields["summary_of_reasons_heading"] = type("F", (), {"value": None})()
    md.fields["coram"] = type("F", (), {"value": ["A J"]})()
    assert _read(["REASONS"], md).judges == ["A J"]


def _boxed(name, line):
    md = Metadata()
    md.set(name, "x", [line])
    return md


def test_a_heading_already_boxed_by_given_by_or_disposition_heading_is_skipped():
    lines = _lines("REASONS OF THE COURT")
    for name in ("given_by", "disposition_heading"):
        assert read_disposition_header(lines, 0, _boxed(name, lines[0])) is None, name


def test_other_fields_boxes_do_not_skip_a_heading():
    lines = _lines("REASONS OF THE COURT")
    assert read_disposition_header(lines, 0, _boxed("court", lines[0])) is not None


def test_boxed_heading_keys_are_the_page_and_box_of_both_fields():
    lines = _lines("REASONS OF THE COURT")
    md = _boxed("given_by", lines[0])
    assert boxed_heading_keys(md) == {(1, tuple(lines[0].bbox))}


def test_a_line_inside_a_two_line_disposition_heading_box_is_skipped():
    lines = _lines("JUDGMENT OF THE COURT", "REASONS OF THE COURT", gap=14.0)
    md = Metadata()
    md.set("disposition_heading", "x", lines)
    assert read_disposition_header(lines, 1, md) is None


def test_a_line_just_outside_the_disposition_box_is_not_skipped():
    lines = _lines("JUDGMENT OF THE COURT", "REASONS OF THE COURT", gap=14.0)
    md = Metadata()
    md.set("disposition_heading", "x", lines[:1])
    assert read_disposition_header(lines, 1, md) is not None


def test_the_disposition_box_slack_is_half_a_point():
    page_lines = _lines("REASONS OF THE COURT")
    x0, y0, x1, y1 = page_lines[0].bbox
    for slack, expected_skipped in ((0.4, True), (0.6, False)):
        md = Metadata()
        md.fields["disposition_heading"] = type("F", (), {"value": "x", "boxes": [
            {"page": 1, "bbox": (x0 + slack, y0, x1, y1)}]})()
        assert (read_disposition_header(page_lines, 0, md) is None) is expected_skipped, slack


def test_a_box_on_another_page_does_not_skip_a_heading():
    lines = _lines("REASONS OF THE COURT")
    md = Metadata()
    md.fields["disposition_heading"] = type("F", (), {"value": "x", "boxes": [{"page": 2, "bbox": lines[0].bbox}]})()
    assert read_disposition_header(lines, 0, md) is not None


def test_a_heading_poking_out_above_or_right_of_the_disposition_box_is_not_skipped():
    lines = _lines("REASONS OF THE COURT")
    x0, y0, x1, y1 = lines[0].bbox
    for box in ((x0, y0 + 5.0, x1, y1), (x0, y0, x1 - 5.0, y1)):
        md = Metadata()
        md.fields["disposition_heading"] = type("F", (), {"value": "x", "boxes": [{"page": 1, "bbox": box}]})()
        assert read_disposition_header(lines, 0, md) is not None, box
