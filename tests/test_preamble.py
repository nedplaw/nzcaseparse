from __future__ import annotations

import pytest

from nzcaseparse.calibrate import calibrate
from nzcaseparse.preamble import find_preamble

from .factories import make_doc, word

LEFT = 100


def _line(text, top, page=1, **kw):
    """One line of 12pt words, left to right, as separate spans."""
    return [word(w, LEFT + i * 60, top, page=page, **kw) for i, w in enumerate(text.split())]


def _box(spans):
    return [min(e.bbox[0] for e in spans), min(e.bbox[1] for e in spans),
            max(e.bbox[2] for e in spans), max(e.bbox[3] for e in spans)]


def _build(lines, first_top=400, with_metadata=True, extra=None, page_h=None):
    """lines: [(text, top)] of preamble candidates. Returns (result, doc)."""
    meta = _line("Judge Smith", 100)
    first = _line("[1] Opening words", first_top)
    spans = list(meta) + [s for t, top in lines for s in _line(t, top)] + first + (extra or [])
    doc = make_doc({1: spans})
    result = {"paragraphs": [{"number": "1", "text": "Opening words",
                              "boxes": [{"page": 1, "bbox": _box(first)}]}],
              "headings": [], "footnote_markers": [], "footnotes": [], "appendices": [],
              "metadata": {"judge": "x", "provenance": {"judge": {"page": 1, "bbox": _box(meta)}}} if with_metadata
              else {}}
    return result, doc


def _find(lines, **kw):
    result, doc = _build(lines, **kw)
    return find_preamble(result, doc, calibrate(doc))


PROSE = [("Tena koutou katoa e te whanau", 200), ("ka nui te mihi ki a koutou", 215)]


def test_two_unowned_lines_between_metadata_and_paragraph_one_are_a_block():
    blocks = _find(PROSE)
    assert len(blocks) == 1
    assert blocks[0]["text"] == "Tena koutou katoa e te whanau ka nui te mihi ki a koutou"
    assert blocks[0]["boxes"][0]["page"] == 1 and len(blocks[0]["boxes"][0]["bbox"]) == 4
    assert blocks[0]["italic_runs"] == [] and blocks[0]["bold_runs"] == []


def test_no_numbered_paragraph_gives_nothing():
    result, doc = _build(PROSE)
    result["paragraphs"][0]["synthetic"] = True
    assert find_preamble(result, doc, calibrate(doc)) == []
    result["paragraphs"] = []
    assert find_preamble(result, doc, calibrate(doc)) == []


def test_no_metadata_above_the_paragraph_gives_nothing():
    assert _find(PROSE, with_metadata=False) == []


def test_lines_owned_by_an_item_are_not_preamble():
    result, doc = _build(PROSE)
    result["headings"] = [{"page": 1, "bbox": [90, 195, 700, 232], "text": "x"}]
    assert find_preamble(result, doc, calibrate(doc)) == []


def test_lines_above_the_last_metadata_field_are_not_preamble():
    lost_high = [("Lost words up here", 50), ("and more lost words", 65)]
    assert _find(lost_high) == []


def test_a_gap_over_one_and_a_half_line_heights_starts_a_new_block():
    far = [("First block line one", 200), ("First block line two", 215),
           ("Second block line one", 300), ("Second block line two", 315)]
    assert [b["text"] for b in _find(far)] == ["First block line one First block line two",
                                               "Second block line one Second block line two"]


def test_a_gap_at_exactly_the_limit_stays_in_the_block():
    height = 12 * 1.15
    top2 = 200 + height + height * 1.5
    assert len(_find([("Line one here", 200), ("Line two here", top2)])) == 1
    assert len(_find([("Line one here", 200), ("Line two here", top2 + 1)])) == 0  # two one-line blocks


def test_a_single_line_block_is_dropped():
    assert _find([("Only one line", 200)]) == []


def test_a_lost_line_opening_with_a_paragraph_marker_voids_the_whole_region():
    lines = PROSE + [("[2] A lost paragraph", 260)]
    assert _find(lines) == []


def _prose_with(second_line):
    return _find([("Good prose line", 200), (second_line, 215)])


def test_prose_passes_the_shape_tests():
    assert len(_prose_with("more good prose")) == 1


@pytest.mark.parametrize("line", [
    "see [12] above", "see [1] above",  # a pinpoint
    "BETWEEN the parties", "AND then something", "UNDER the Act", "IN THE MATTER of x",  # intituling
    "First Respondent",  # a party role
    "Appendix of words", "Schedule of words", "Table of Contents", "Contents page", "Para No heading",
    "words ..... 12", "words ……… 12",  # a dot leader
])
def test_excluded_line_shapes_void_the_whole_block(line):
    assert _prose_with(line) == []


@pytest.mark.parametrize("line", ["ANDREW went home", "Underwood said", "Contentsless words", "words .... x",
                                  "words …… x"])
def test_near_misses_are_still_prose(line):
    assert len(_prose_with(line)) == 1


def test_capitals_share_of_sixty_percent_or_more_is_not_prose():
    assert _prose_with("ABCDEF ghij") == []  # 6 of 10 letters
    assert len(_prose_with("ABCDE fghij")) == 1  # 5 of 10
    assert _prose_with("ABCDEFGHIJ") == []


def test_a_line_of_under_three_letters_is_not_tested_for_capitals():
    assert len(_prose_with("AB")) == 1


def test_lines_in_the_header_or_footer_band_are_skipped():
    # 12% of 792 is 95pt: the metadata sits at 100, so a header-band line is above the floor anyway; use the footer
    result, doc = _build([], first_top=760)
    extra = _line("Footer words here", 700) + _line("More footer words", 715)
    doc2 = make_doc({1: list(doc.elements) + extra})
    assert find_preamble(result, doc2, calibrate(doc2)) == []


def test_style_runs_are_found_in_the_block_text():
    italic = [word("Case", LEFT, 200, italic=True), word("name", LEFT + 60, 200, italic=True),
              word("said", LEFT + 120, 200)]
    result, doc = _build([("second line of the block", 215)], extra=italic)
    block = find_preamble(result, doc, calibrate(doc))[0]
    assert block["text"].startswith("Case name said")
    assert [r["text"] for r in block["italic_runs"]] == ["Case name"]
    assert block["bold_runs"] == []


def _scenario(pages, metadata_boxes, paragraph_box, headings=()):
    """pages: {page: spans}. metadata_boxes: [(page, bbox)]; paragraph_box: (page, bbox)."""
    doc = make_doc(pages)
    provenance = {f"f{i}": {"page": page, "bbox": list(bbox)} for i, (page, bbox) in enumerate(metadata_boxes)}
    result = {"paragraphs": [{"number": "1", "text": "x", "boxes": [{"page": paragraph_box[0],
                                                                      "bbox": list(paragraph_box[1])}]}],
              "headings": [{"page": p, "bbox": list(b), "text": "h"} for p, b in headings],
              "footnote_markers": [], "footnotes": [], "appendices": [],
              "metadata": {**{k: "v" for k in provenance}, "provenance": provenance}}
    return find_preamble(result, doc, calibrate(doc))


def _texts(blocks):
    return [b["text"] for b in blocks]


def test_only_metadata_fields_set_the_floor_not_other_owners():
    # a heading sits between the prose and [1]; lines above it still follow the metadata field
    prose = _line("Early prose line", 120) + _line("Second prose line", 135)
    heading = _line("Heading", 150)
    first = _line("[1] Opening words", 400)
    meta = _line("Judge Smith", 100)
    blocks = _scenario({1: meta + prose + heading + first}, [(1, _box(meta))], (1, _box(first)),
                       headings=[(1, _box(heading))])
    assert _texts(blocks) == ["Early prose line Second prose line"]


def test_the_floor_is_the_lowest_metadata_field_before_paragraph_one():
    meta_a, meta_b = _line("Judge Smith", 100), _line("Counsel Jones", 150)
    prose = _line("Early prose line", 120) + _line("Second prose line", 135)
    late = _line("Late prose line", 200) + _line("Second late line", 215)
    first = _line("[1] Opening words", 400)
    blocks = _scenario({1: meta_a + meta_b + prose + late + first}, [(1, _box(meta_a)), (1, _box(meta_b))],
                       (1, _box(first)))
    assert _texts(blocks) == ["Late prose line Second late line"]


def test_a_metadata_box_that_starts_after_paragraph_one_does_not_count():
    meta = _line("Judge Smith", 100)
    prose = _line("Early prose line", 200) + _line("Second prose line", 215)
    first = _line("[1] Opening words", 300)
    below = _line("Footer note", 500)  # a field printed after [1] must not push the floor past it
    blocks = _scenario({1: meta + prose + first + below}, [(1, _box(meta)), (1, _box(below))], (1, _box(first)))
    assert len(blocks) == 1


def test_a_metadata_box_that_straddles_paragraph_one_does_not_count_either():
    meta = _line("Judge Smith", 100)
    prose = _line("Early prose line", 200) + _line("Second prose line", 215)
    first = _line("[1] Opening words", 300)
    straddling = [100, 300, 600, 500]  # starts at [1]'s own top: not before it
    blocks = _scenario({1: meta + prose + first}, [(1, _box(meta)), (1, straddling)], (1, _box(first)))
    assert len(blocks) == 1


def test_a_line_beside_the_metadata_field_is_not_below_it():
    meta = _line("Judge Smith", 100)
    beside = [word("Stray", 400, 104), word("words", 460, 104)]
    prose = _line("Early prose line", 200) + _line("Second prose line", 215)
    first = _line("[1] Opening words", 400)
    blocks = _scenario({1: meta + beside + prose + first}, [(1, _box(meta))], (1, _box(first)))
    assert _texts(blocks) == ["Early prose line Second prose line"]


def test_a_line_whose_top_is_the_floor_or_the_ceiling_is_outside_the_region():
    meta = _line("Judge Smith", 100)
    on_floor = [word("OnFloor", 400, 190)]
    prose = _line("Middle prose one", 205) + _line("Middle prose two", 220)
    late = _line("Late prose one", 380) + _line("Late prose two", 395)
    on_ceiling = [word("OnCeiling", 400, 410)]
    first = _line("[1] Opening words", 410)
    blocks = _scenario({1: meta + on_floor + prose + late + on_ceiling + first}, [(1, [100, 100, 212, 190])],
                       (1, _box(first)))
    assert _texts(blocks) == ["Middle prose one Middle prose two", "Late prose one Late prose two"]


def test_a_line_with_no_words_is_ignored():
    meta = _line("Judge Smith", 100)
    lines = _line("First prose line", 200) + [word("--", LEFT, 215)] + _line("Third prose line", 230)
    first = _line("[1] Opening words", 400)
    blocks = _scenario({1: meta + lines + first}, [(1, _box(meta))], (1, _box(first)))
    assert _texts(blocks) == ["First prose line Third prose line"]


def test_header_and_footer_bands_of_an_earlier_page_are_skipped():
    meta = _line("Judge Smith", 100)
    header = _line("Running head words", 20, page=2) + _line("More head words", 35, page=2)
    body = _line("Body prose line one", 300, page=2) + _line("Body prose line two", 315, page=2)
    foot = _line("Running foot words", 740, page=2) + _line("More foot words", 755, page=2)
    first = _line("[1] Opening words", 100, page=3)
    blocks = _scenario({1: meta, 2: header + body + foot, 3: first}, [(1, _box(meta))], (3, _box(first)))
    assert _texts(blocks) == ["Body prose line one Body prose line two"]


def test_a_block_does_not_cross_a_page_break_and_each_page_has_its_own_box():
    meta = _line("Judge Smith", 100)
    p1 = _line("Page one line a", 600) + _line("Page one line b", 615)
    p2 = _line("Page two line a", 300, page=2) + _line("Page two line b", 315, page=2)
    first = _line("[1] Opening words", 500, page=2)
    blocks = _scenario({1: meta + p1, 2: p2 + first}, [(1, _box(meta))], (2, _box(first)))
    assert _texts(blocks) == ["Page one line a Page one line b", "Page two line a Page two line b"]
    assert [b["boxes"][0]["page"] for b in blocks] == [1, 2]


def test_boxes_are_rounded_to_two_places_and_text_whitespace_is_collapsed():
    meta = _line("Judge Smith", 100)
    odd = [word("Spaced   out    words", 100.126, 200.123), word("tail", 300.5, 200.123)]
    second = [word("next", 100.126, 215.123)]
    first = _line("[1] Opening words", 400)
    blocks = _scenario({1: meta + odd + second + first}, [(1, _box(meta))], (1, _box(first)))
    assert blocks[0]["text"] == "Spaced out words tail next"
    assert blocks[0]["boxes"][0]["bbox"][0] == 100.13 and blocks[0]["boxes"][0]["bbox"][1] == 200.12


def test_bold_runs_are_found_too():
    result, doc = _build([("second line of the block", 215)],
                         extra=[word("Mihi", LEFT, 200, bold=True), word("said", LEFT + 60, 200)])
    block = find_preamble(result, doc, calibrate(doc))[0]
    assert [r["text"] for r in block["bold_runs"]] == ["Mihi"]


def test_furniture_words_match_in_any_case():
    assert _prose_with("table of contents") == []
    assert _prose_with("appendix a") == []


def test_para_no_furniture_matches_without_a_space():
    assert _prose_with("ParaNo column") == []


def test_a_first_paragraph_with_no_boxes_is_skipped_and_the_first_box_sets_the_start():
    meta = _line("Judge Smith", 100)
    prose = _line("Early prose line", 200) + _line("Second prose line", 215)
    first = _line("[1] Opening words", 400)
    doc = make_doc({1: meta + prose + first})
    provenance = {"f": {"page": 1, "bbox": _box(meta)}}
    result = {"paragraphs": [{"number": "0", "text": "", "boxes": []},
                             {"number": "1", "text": "x", "boxes": [{"page": 1, "bbox": _box(first)},
                                                                    {"page": 1, "bbox": [0, 150, 5, 160]}]}],
              "headings": [], "footnote_markers": [], "footnotes": [], "appendices": [],
              "metadata": {"f": "v", "provenance": provenance}}
    assert len(find_preamble(result, doc, calibrate(doc))) == 1


def test_a_metadata_box_that_starts_before_paragraph_one_and_runs_past_it_hides_everything():
    meta = _line("Judge Smith", 100)
    prose = _line("Early prose line", 200) + _line("Second prose line", 215)
    first = _line("[1] Opening words", 300)
    blocks = _scenario({1: meta + prose + first}, [(1, _box(meta)), (1, [100, 250, 600, 500])], (1, _box(first)))
    assert blocks == []
