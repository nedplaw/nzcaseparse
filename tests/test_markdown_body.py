"""Headings, paragraphs and footnote placement in `nzcaseparse.markdown`."""

import pytest

from nzcaseparse.markdown import render_markdown
from tests.markdown_helpers import _doc, _para, _marker, _footnote, _heading, _runs, _footnoted_doc


# ── plain paragraphs ─────────────────────────────────────────────────────

def test_renders_plain_paragraph_with_number_prefix():
    doc = _doc(paragraphs=[_para("1", "Plain text with no markers.")])
    md = render_markdown(doc)
    assert "[1]\tPlain text with no markers." in md


def test_renders_paragraphs_in_order():
    doc = _doc(paragraphs=[_para("1", "First."), _para("2", "Second.")])
    md = render_markdown(doc)
    assert md.index("[1]\tFirst.") < md.index("[2]\tSecond.")


# ── footnote splicing ────────────────────────────────────────────────────

def test_splices_footnote_marker_at_char_offset():
    text = "The rule applies here."
    doc = _doc(
        paragraphs=[_para("1", text, marker_ids=["m1"])],
        footnote_markers=[_marker("m1", 1, len(text))],
        footnotes=[_footnote(1, "Smith v Jones [2020] NZSC 1.", referenced_by=["m1"])],
    )
    md = render_markdown(doc)
    assert "The rule applies here.[^1]" in md
    assert "[^1]: Smith v Jones [2020] NZSC 1." in md


def test_multiple_markers_in_one_paragraph_both_land_correctly():
    text = "First point. Second point."
    off1 = len("First point.")
    off2 = len(text)
    doc = _doc(
        paragraphs=[_para("1", text, marker_ids=["m1", "m2"])],
        footnote_markers=[_marker("m1", 1, off1), _marker("m2", 2, off2)],
        footnotes=[
            _footnote(1, "Case A.", referenced_by=["m1"]),
            _footnote(2, "Case B.", referenced_by=["m2"]),
        ],
    )
    md = render_markdown(doc)
    assert "First point.[^1] Second point.[^2]" in md


def test_marker_with_no_char_offset_is_skipped_inline_but_footnote_still_listed():
    """No `[^1]` in the body, so a `[^1]:` definition would be uncited: a
    footnote-aware viewer drops those. The text goes in a plain labelled
    block instead, so it is visible everywhere and says which paragraph it
    belongs to."""
    doc = _doc(
        paragraphs=[_para("4", "Text here.", marker_ids=["m1"])],
        footnote_markers=[_marker("m1", 1, None)],
        footnotes=[_footnote(1, "Some note.", referenced_by=["m1"])],
    )
    md = render_markdown(doc)
    assert "[^1]" not in md
    assert "## Footnotes not placed in the text\n\n**Footnote 1** (paragraph [4]): Some note.\n" in md


def test_footnote_with_no_marker_at_all_is_listed_in_the_same_block():
    doc = _doc(
        paragraphs=[_para("1", "Text here.")],
        footnotes=[_footnote(7, "Orphan note.")],
    )
    md = render_markdown(doc)
    assert "[^7]" not in md
    assert "**Footnote 7:** Orphan note.\n" in md


def test_unplaced_footnote_block_keeps_italics():
    text = "See Smith v Jones."
    doc = _doc(
        paragraphs=[_para("1", "Text here.", marker_ids=["m1"])],
        footnote_markers=[_marker("m1", 1, None)],
        footnotes=[_footnote(1, text, italic_runs=_runs(text, "Smith v Jones"), referenced_by=["m1"])],
    )
    assert "**Footnote 1** (paragraph [1]): See *Smith v Jones*." in render_markdown(doc)


def test_no_unplaced_block_when_every_footnote_sits_under_its_paragraph():
    text = "Fine."
    doc = _doc(
        paragraphs=[_para("1", text, marker_ids=["m1"])],
        footnote_markers=[_marker("m1", 1, len(text))],
        footnotes=[_footnote(1, "A case.", referenced_by=["m1"])],
    )
    assert "not placed" not in render_markdown(doc)


# ── footnote placement: each definition sits under the paragraph that cites it ──
#
# Why: a reader, or a program, may work on one part of the file at a time. A
# footnote 1,400 lines away from its paragraph is then out of reach.
# `[^n]:` definitions may sit anywhere in a Markdown file; a footnote-aware
# viewer still collects them into one list at the bottom of the page.

def test_footnote_definition_sits_directly_under_the_paragraph_that_cites_it():
    text1, text2 = "First rule.", "Second rule."
    doc = _doc(
        paragraphs=[_para("1", text1, marker_ids=["m1"]), _para("2", text2, marker_ids=["m2"])],
        footnote_markers=[_marker("m1", 1, len(text1)), _marker("m2", 2, len(text2))],
        footnotes=[_footnote(1, "Case A.", referenced_by=["m1"]), _footnote(2, "Case B.", referenced_by=["m2"])],
    )
    md = render_markdown(doc)
    assert "[1]\tFirst rule.[^1]\n\n[^1]: Case A.\n\n[2]\tSecond rule.[^2]\n\n[^2]: Case B.\n" in md


def test_several_footnotes_in_one_paragraph_are_separate_blocks_in_text_order():
    """Consecutive `[^n]:` lines with no blank line between them merge into
    one paragraph in a viewer that has no footnote support."""
    text = "First point. Second point."
    doc = _doc(
        paragraphs=[_para("1", text, marker_ids=["m2", "m1"])],
        footnote_markers=[_marker("m1", 1, len("First point.")), _marker("m2", 2, len(text))],
        footnotes=[_footnote(2, "Case B.", referenced_by=["m2"]), _footnote(1, "Case A.", referenced_by=["m1"])],
    )
    assert "[^1]: Case A.\n\n[^2]: Case B.\n" in render_markdown(doc)


def test_footnote_after_a_quote_that_ends_the_paragraph_sits_outside_the_blockquote():
    quote = "Rights must be respected."
    text = f"The court said: {quote}"
    doc = _doc(
        paragraphs=[_para("1", text, marker_ids=["m1"], quotes=[{"text": quote, "boxes": []}])],
        footnote_markers=[_marker("m1", 1, len(text))],
        footnotes=[_footnote(1, "At [7].", referenced_by=["m1"])],
    )
    assert "> Rights must be respected.[^1]\n\n[^1]: At [7].\n" in render_markdown(doc)


def test_footnotes_keep_their_printed_numbers():
    """Later footnotes say "above n 3"; renumbering per paragraph would break that."""
    text = "A rule."
    doc = _doc(
        paragraphs=[_para("6", text, marker_ids=["m9"])],
        footnote_markers=[_marker("m9", 9, len(text))],
        footnotes=[_footnote(9, "Senior Courts Act 2016, s 74(2)(a).", referenced_by=["m9"])],
    )
    assert "[6]\tA rule.[^9]\n\n[^9]: Senior Courts Act 2016, s 74(2)(a).\n" in render_markdown(doc)


def test_footnote_cited_from_two_paragraphs_is_defined_once_under_the_first():
    doc = _doc(
        paragraphs=[_para("1", "One.", marker_ids=["m1"]), _para("2", "Two.", marker_ids=["m1b"])],
        footnote_markers=[_marker("m1", 1, 4), _marker("m1b", 1, 4)],
        footnotes=[_footnote(1, "Shared.", referenced_by=["m1", "m1b"])],
    )
    md = render_markdown(doc)
    assert md.count("[^1]: Shared.") == 1
    assert md.index("[^1]: Shared.") < md.index("[2]\t")


def test_footnote_for_a_heading_marker_is_not_dropped():
    """A footnote cited by something that is not a numbered paragraph has no
    paragraph to sit under; it must still reach the output."""
    doc = _doc(
        paragraphs=[_para("1", "Body.")],
        footnote_markers=[_marker("mh", 3, None)],
        footnotes=[_footnote(3, "Heading note.", referenced_by=["mh"])],
    )
    assert "Heading note." in render_markdown(doc)


def test_no_line_of_dashes_directly_follows_text():
    """CommonMark reads `---` directly under a text line as a heading
    underline (setext), so every `---` needs a blank line above it."""
    text = "A rule."
    doc = _doc(
        paragraphs=[_para("1", text, marker_ids=["m1"])],
        footnote_markers=[_marker("m1", 1, len(text))],
        footnotes=[_footnote(1, "A case.", referenced_by=["m1"])],
        metadata={"footer": "Nation v Nation [2005] NZSC 14",
                  "solicitors": [{"firm or name": "Crown Law", "for": "Respondent"},
                                 {"firm or name": "Meredith Connell", "for": "Appellant"}]},
    )
    lines = render_markdown(doc).splitlines()
    for i, line in enumerate(lines):
        if line == "---" and i > 0:
            assert lines[i - 1] == "", f"line {i}: {lines[i - 1]!r} runs into ---"


def test_solicitor_lines_are_separate_paragraphs():
    doc = _doc(metadata={"solicitors": [{"firm or name": "Crown Law", "for": "Respondent"},
                                        {"firm or name": "Meredith Connell", "for": "Appellant"}]})
    assert "**Solicitors:** Crown Law for Respondent\n\n**Solicitors:** Meredith Connell for Appellant\n" in render_markdown(doc)


def test_viewer_without_footnote_support_shows_no_heading_made_of_footnotes():
    """The break this layout fixes: footnote lines with `---` right under
    them became one giant `<h2>` in any CommonMark viewer lacking footnote
    support (VS Code's built-in preview)."""
    markdown_it = pytest.importorskip("markdown_it")
    html = markdown_it.MarkdownIt("commonmark").render(render_markdown(_footnoted_doc()))
    assert "<h2>[^" not in html
    assert "[^2]: Case B." in html and "[^3]: Case C." in html


def test_viewer_with_footnote_support_lists_every_footnote_once_and_links_it():
    markdown_it = pytest.importorskip("markdown_it")
    footnote = pytest.importorskip("mdit_py_plugins.footnote")
    md = render_markdown(_footnoted_doc())
    html = markdown_it.MarkdownIt("commonmark").use(footnote.footnote_plugin).render(md)
    assert html.count('class="footnote-item"') == 3
    assert html.count('class="footnote-ref"') == 3
    assert html.index("Case B.") > html.index('class="footnotes"')   # collected into the bottom list


# ── headings ─────────────────────────────────────────────────────────────

def test_heading_inserted_before_matching_paragraph():
    doc = _doc(
        paragraphs=[_para("1", "Intro text."), _para("5", "Later text.")],
        headings=[_heading("Background", "5")],
    )
    md = render_markdown(doc)
    assert md.index("[1]\tIntro text.") < md.index("## Background") < md.index("[5]\tLater text.")


# ── multi-judgment reasons blocks ───────────────────────────────────────

def test_single_reasons_block_gets_no_heading():
    doc = _doc(
        paragraphs=[_para("1", "Only reasons.")],
        metadata={"reasons": [{"judges": ["Smith J"], "given_by": ["Smith J"], "start_paragraph": "1"}]},
    )
    md = render_markdown(doc)
    assert "## SMITH J" not in md


# ── headings and other places the JSON records runs ─────────────────────

def test_heading_without_runs_stays_plain():
    doc = _doc(paragraphs=[_para("1", "Text.")], headings=[_heading("Background", "1")])
    assert "## Background\n" in render_markdown(doc)


# ── preamble (2026-10-17) ────────────────────────────────────────────────

def test_preamble_prints_between_the_headings_it_sits_between():
    # 2022-NZHC-102 p2: "Mihi", the mihi itself, then "Introduction" and [1].
    mihi = {**_heading("Mihi", "1"), "page": 2, "bbox": (113, 73, 140, 86)}
    intro = {**_heading("Introduction", "1"), "page": 2, "bbox": (113, 433, 180, 446)}
    pre = [{"text": "Haere, haere, haere atu rā, e Ferro", "boxes": [{"page": 2, "bbox": [113, 111, 300, 138]}],
            "italic_runs": [], "bold_runs": []}]
    md = render_markdown(_doc(headings=[mihi, intro], preamble=pre,
                              paragraphs=[_para("1", "You appear for sentence.")]))
    assert md.index("## Mihi") < md.index("Haere, haere") < md.index("## Introduction") < md.index("[1]\t")


# ── exact lines ─────────────────────────────────────────────────────────

def test_preamble_and_headings_run_in_page_order_and_the_preamble_is_not_a_heading():
    doc = _doc(
        paragraphs=[_para("1", "One."), _para("2", "Two.")],
        preamble=[{"text": "Mihi text.", "boxes": [{"page": 2, "bbox": [0, 50, 1, 60]}]}],
        headings=[{"text": "Early", "page": 1, "bbox": [0, 300, 1, 310], "before_paragraph": "1"},
                  {"text": "Late", "page": 2, "bbox": [0, 200, 1, 210], "before_paragraph": "1"}])
    md = render_markdown(doc)
    assert md.index("## Early") < md.index("\nMihi text.\n") < md.index("## Late")
    assert md.count("Mihi text.") == 1


def test_a_marker_id_with_no_marker_is_ignored():
    doc = _doc(paragraphs=[_para("1", "Text.", marker_ids=["m1", "gone"])],
               footnote_markers=[_marker("m1", 1, 5)], footnotes=[_footnote(1, "Note.")])
    assert "Text.[^1]" in render_markdown(doc)


def test_an_unplaced_footnote_names_the_first_paragraph_that_cites_it():
    doc = _doc(
        paragraphs=[_para("1", "One.", marker_ids=["m1"]), _para("2", "Two.", marker_ids=["m2"])],
        footnote_markers=[_marker("m1", 1, None), _marker("m2", 1, None)],
        footnotes=[_footnote(1, "Note.")])
    assert "**Footnote 1** (paragraph [1]): Note.\n" in render_markdown(doc)


def test_the_first_footnote_of_a_number_is_the_one_placed():
    doc = _doc(paragraphs=[_para("1", "Text.", marker_ids=["m1"])], footnote_markers=[_marker("m1", 1, 5)],
               footnotes=[_footnote(1, "First."), _footnote(1, "Second.")])
    assert "[^1]: First.\n" in render_markdown(doc)


def test_a_marker_for_a_number_with_no_footnote_prints_the_marker_only():
    doc = _doc(paragraphs=[_para("1", "Text.", marker_ids=["m1"])], footnote_markers=[_marker("m1", 7, 5)])
    assert "[1]\tText.[^7]" in render_markdown(doc)


def test_unplaced_footnotes_are_listed_in_number_order():
    doc = _doc(paragraphs=[_para("1", "Text.")], footnotes=[_footnote(3, "C."), _footnote(1, "A."), _footnote(2, "B.")])
    md = render_markdown(doc)
    assert md.index("**Footnote 1:**") < md.index("**Footnote 2:**") < md.index("**Footnote 3:**")
