"""Heading levels in `nzcaseparse.markdown`: a heading's printed style gives its level."""

from nzcaseparse.markdown import render_markdown
from nzcaseparse.markdown.heading_levels import heading_level, heading_style
from tests.markdown_helpers import _doc, _heading, _para, _runs


def _bold(text, before="1"):
    return _heading(text, before, italic_runs=[], bold_runs=_runs(text, text))


def _italic(text, before="1"):
    return _heading(text, before, italic_runs=_runs(text, text), bold_runs=[])


# ── what a heading's style is ────────────────────────────────────────────

def test_a_heading_wholly_in_bold_is_bold():
    assert heading_style(_bold("Introduction")) == "bold"


def test_a_heading_wholly_in_italic_is_italic():
    assert heading_style(_italic("A miscarriage of justice?")) == "italic"


def test_a_heading_with_no_runs_is_plain():
    assert heading_style(_heading("Background", "1")) == "plain"


def test_bold_italic_counts_as_bold_as_the_parser_reads_it():
    heading = _heading("Result", "1", italic_runs=_runs("Result", "Result"), bold_runs=_runs("Result", "Result"))
    assert heading_style(heading) == "bold"


def test_an_italic_case_name_inside_plain_text_does_not_make_the_heading_italic():
    text = "The Erceg test"
    heading = _heading(text, "1", italic_runs=_runs(text, "Erceg"), bold_runs=[])
    assert heading_style(heading) == "plain"


def test_runs_that_together_cover_the_heading_count_as_one_style():
    text = "Part one"
    runs = [{"start": 0, "end": 4, "text": "Part", "boxes": []}, {"start": 5, "end": 8, "text": "one", "boxes": []}]
    assert heading_style(_heading(text, "1", italic_runs=[], bold_runs=runs)) == "bold"


def test_a_run_with_no_position_covers_nothing():
    runs = [{"text": "Background", "boxes": []}]
    assert heading_style(_heading("Background", "1", italic_runs=[], bold_runs=runs)) == "plain"


# ── what its level is ────────────────────────────────────────────────────

def test_bold_and_plain_headings_are_the_top_level():
    headings = [_bold("Introduction"), _heading("Background", "1")]
    assert [heading_level(h, headings) for h in headings] == [2, 2]


def test_an_italic_heading_sits_under_the_bold_ones():
    headings = [_bold("Discussion"), _italic("Conclusion")]
    assert [heading_level(h, headings) for h in headings] == [2, 3]


def test_a_document_with_only_italic_headings_has_them_at_the_top_level():
    headings = [_italic("The law"), _italic("Result")]
    assert [heading_level(h, headings) for h in headings] == [2, 2]


# ── what is printed ──────────────────────────────────────────────────────

def test_bold_heading_prints_at_level_two_without_redundant_bold():
    doc = _doc(paragraphs=[_para("1", "Text.")], headings=[_bold("Introduction")])
    assert "## Introduction\n" in render_markdown(doc)


def test_italic_heading_under_a_bold_one_prints_at_level_three_without_redundant_italic():
    doc = _doc(paragraphs=[_para("1", "Text."), _para("2", "More.")],
               headings=[_bold("Discussion", "1"), _italic("Conclusion", "2")])
    md = render_markdown(doc)
    assert "## Discussion\n" in md
    assert "### Conclusion\n" in md


def test_a_part_of_a_bold_heading_that_is_italic_keeps_its_italics():
    text = "The Erceg test"
    heading = _heading(text, "1", italic_runs=_runs(text, "Erceg"), bold_runs=_runs(text, text))
    assert "## The *Erceg* test\n" in render_markdown(_doc(paragraphs=[_para("1", "T.")], headings=[heading]))


def test_a_bold_italic_heading_prints_at_level_two_and_keeps_its_italics():
    heading = _heading("Result", "1", italic_runs=_runs("Result", "Result"), bold_runs=_runs("Result", "Result"))
    assert "## *Result*\n" in render_markdown(_doc(paragraphs=[_para("1", "T.")], headings=[heading]))


def test_a_heading_that_is_bold_in_part_keeps_its_bold_markers():
    text = "Section 5 applies"
    heading = _heading(text, "1", italic_runs=[], bold_runs=_runs(text, "Section 5"))
    assert "## **Section 5** applies\n" in render_markdown(_doc(paragraphs=[_para("1", "T.")], headings=[heading]))


def test_reasons_block_headings_stay_at_level_two():
    doc = _doc(
        paragraphs=[_para("1", "One."), _para("2", "Two.")],
        metadata={"reasons": [{"heading": "A J", "judges": ["A J"], "given_by": ["A J"], "start_paragraph": "1"},
                              {"heading": "B J", "judges": ["B J"], "given_by": ["B J"], "start_paragraph": "2"}]},
        headings=[_italic("Sub", "2")])
    md = render_markdown(doc)
    assert "## B J\n" in md
    assert "## Sub\n" in md
