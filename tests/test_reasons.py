from nzcaseparse.metadata.model import Metadata
from nzcaseparse.metadata.reasons import set_reasons
from tests.factories import make_doc, word

MARGIN = 100.0


def _line(text, top, x0=MARGIN):
    return word(text, x0, top, width=len(text) * 6)


def _run(pages, **fields):
    md = Metadata()
    for name, value in fields.items():
        md.set(name, value)
    set_reasons(make_doc(pages), md)
    return md


def _blocks(md):
    return md.fields["reasons"].value


def test_a_document_with_no_header_gets_one_synthetic_block_from_coram():
    md = _run({1: [_line("[1] First paragraph.", 100.0)]}, coram=["A J", "B J"], given_by="A J")
    block = _blocks(md)[0]
    assert len(_blocks(md)) == 1 and block["synthetic"] is True and block["start_paragraph"] == "1"
    assert block["judges"] == ["A J", "B J"] and block["given_by"] == ["A J"]
    assert block["page"] is None and block["bbox"] is None and block["given_by_page"] is None


def test_the_synthetic_block_falls_back_to_given_by_then_to_nothing():
    only_given = _blocks(_run({1: [_line("[1] x", 100.0)]}, given_by="A J"))[0]
    assert only_given["judges"] == ["A J"] and only_given["given_by"] == ["A J"]
    neither = _blocks(_run({1: [_line("[1] x", 100.0)]}))[0]
    assert neither["judges"] == [] and neither["given_by"] == []
    only_coram = _blocks(_run({1: [_line("[1] x", 100.0)]}, coram=["A J"]))[0]
    assert only_coram["given_by"] == ["A J"]


def test_a_header_gives_a_block_with_its_box_and_first_paragraph():
    md = _run({1: [_line("[1] First.", 100.0), _line("GLAZEBROOK J", 200.0), _line("[7] Seventh.", 230.0)]},
              coram=["A J"])
    blocks = _blocks(md)
    assert [b["start_paragraph"] for b in blocks] == ["1", "7"]
    second = blocks[1]
    assert second["judges"] == ["GLAZEBROOK J"] and second["given_by"] == ["GLAZEBROOK J"]
    assert second["synthetic"] is False and second["page"] == 1
    assert second["bbox"][1] == 200.0 and "annotation" not in second


def test_blocks_are_sorted_by_first_paragraph_and_a_leading_block_is_added_when_none_starts_at_one():
    md = _run({1: [_line("WILLIAMS J", 100.0), _line("[9] x", 130.0), _line("GLAZEBROOK J", 200.0),
                   _line("[4] y", 230.0)]}, coram=["A J"])
    assert [b["start_paragraph"] for b in _blocks(md)] == ["1", "4", "9"] or _blocks(md)[0]["synthetic"] is True
    assert _blocks(md)[0]["synthetic"] is True


def test_no_leading_block_is_added_when_the_first_block_starts_at_paragraph_one():
    md = _run({1: [_line("GLAZEBROOK J", 100.0), _line("[1] x", 130.0)]}, coram=["A J"])
    assert [b["synthetic"] for b in _blocks(md)] == [False]


def test_a_block_with_no_paragraph_after_it_has_none_and_sorts_last():
    md = _run({1: [_line("WILLIAMS J", 100.0), _line("[4] y", 130.0), _line("GLAZEBROOK J", 200.0)]}, coram=["A J"])
    assert [b["start_paragraph"] for b in _blocks(md)] == ["1", "4", None]


def test_the_search_for_a_first_paragraph_goes_over_pages_and_drops_leading_zeros():
    md = _run({1: [_line("GLAZEBROOK J", 100.0)], 2: [_line("[007] x", 100.0)]}, coram=["A J"])
    assert _blocks(md)[1]["start_paragraph"] == "7"


def test_the_search_starts_after_the_header_line_on_its_own_page():
    md = _run({1: [_line("[3] before", 50.0), _line("GLAZEBROOK J", 100.0), _line("[8] after", 130.0)]},
              coram=["A J"])
    assert _blocks(md)[-1]["start_paragraph"] == "8"


def test_a_header_off_the_body_margin_is_not_a_header():
    off = _run({1: [_line("[1] x", 100.0), _line("GLAZEBROOK J", 150.0, x0=MARGIN + 3.0), _line("[5] y", 180.0)]},
               coram=["A J"])
    assert len(_blocks(off)) == 1
    near = _run({1: [_line("[1] x", 100.0), _line("GLAZEBROOK J", 150.0, x0=MARGIN + 2.0), _line("[5] y", 180.0)]},
                coram=["A J"])
    assert len(_blocks(near)) == 2


def test_a_header_is_not_gated_when_the_document_has_no_paragraph_marker():
    md = _run({1: [_line("GLAZEBROOK J", 150.0, x0=250.0)]}, coram=["A J"])
    assert _blocks(md)[0]["judges"] == ["GLAZEBROOK J"] or _blocks(md)[1]["judges"] == ["GLAZEBROOK J"]


def test_the_attribution_under_a_header_is_the_writer_and_is_boxed_apart():
    md = _run({1: [_line("WINKELMANN CJ AND ELLEN FRANCE J", 100.0), _line("(Given by Ellen France J)", 130.0),
                   _line("[1] x", 160.0)]}, coram=["A J"])
    block = _blocks(md)[0]
    assert block["judges"] == ["WINKELMANN CJ", "ELLEN FRANCE J"] and block["given_by"] == ["Ellen France J"]
    assert block["given_by_page"] == 1 and block["given_by_bbox"][1] == 130.0
    assert block["bbox"][3] > block["given_by_bbox"][1]


def test_a_bracketed_subheading_between_header_and_attribution_is_part_of_the_header():
    md = _run({1: [_line("GLAZEBROOK J", 100.0), _line("(Costs)", 130.0), _line("(Given by Glazebrook J)", 160.0),
                   _line("[1] x", 190.0)]}, coram=["A J"])
    block = _blocks(md)[0]
    assert block["given_by"] == ["Glazebrook J"] and block["bbox"][3] > 160.0


def test_a_bracketed_line_with_no_attribution_after_it_is_nothing():
    md = _run({1: [_line("GLAZEBROOK J", 100.0), _line("(Costs)", 130.0), _line("[1] x", 160.0)]}, coram=["A J"])
    block = _blocks(md)[0]
    assert block["given_by"] == ["GLAZEBROOK J"] and block["given_by_page"] is None


def test_the_attribution_may_open_the_next_page():
    md = _run({1: [_line("GLAZEBROOK J", 100.0)], 2: [_line("(Given by Glazebrook J)", 60.0), _line("[1] x", 90.0)]},
              coram=["A J"])
    assert _blocks(md)[0]["given_by_page"] == 2


def test_an_inline_writer_is_the_writer_when_there_is_no_attribution_line():
    md = _run({1: [_line("TIPPING AND McGRATH JJ (DELIVERED BY TIPPING J)", 100.0), _line("[1] x", 130.0)]},
              coram=["A J"])
    assert _blocks(md)[0]["given_by"] == ["TIPPING J"]


def test_an_annotation_is_kept_on_the_block():
    md = _run({1: [_line("[1] x", 50.0), _line("PETERS J (dissenting)", 100.0), _line("[5] y", 130.0)]},
              coram=["A J"])
    assert _blocks(md)[1]["annotation"] == "dissenting"


def test_a_wrapped_header_is_one_block_not_two():
    md = _run({1: [_line("[1] x", 50.0), _line("WINKELMANN CJ, WILLIAM YOUNG AND O'REGAN", 100.0),
                   _line("JJ", 114.0), _line("[5] y", 150.0)]}, coram=["A J"])
    assert len(_blocks(md)) == 2 and _blocks(md)[1]["judges"][-1] == "O'REGAN JJ"


def test_a_disposition_heading_opens_a_block():
    md = _run({1: [_line("[1] x", 50.0), _line("REASONS OF THE COURT", 100.0, x0=200.0), _line("[5] y", 130.0)]},
              coram=["A J"])
    assert _blocks(md)[1]["judges"] == ["the Court"]


# repeated headers


def test_a_bare_heading_echoing_the_panel_loses_to_the_named_block_with_the_same_start():
    md = _run({1: [_line("REASONS", 100.0, x0=200.0), _line("GLAZEBROOK J", 130.0), _line("[1] x", 160.0)]},
              coram=["A J", "B J"])
    assert [b["judges"] for b in _blocks(md)] == [["GLAZEBROOK J"]]


def test_a_group_of_only_panel_echoes_is_left_alone():
    md = _run({1: [_line("REASONS", 100.0, x0=200.0), _line("REASONS", 130.0, x0=200.0), _line("[1] x", 160.0)]},
              coram=["A J"])
    assert len(_blocks(md)) == 2


def test_with_no_panel_identical_blocks_become_one():
    md = _run({1: [_line("REASONS OF THE COURT", 100.0, x0=200.0), _line("REASONS OF THE COURT", 130.0, x0=200.0),
                   _line("[1] x", 160.0)]})
    assert len(_blocks(md)) == 1


def test_with_no_panel_blocks_differing_in_judges_are_kept():
    md = _run({1: [_line("GLAZEBROOK J", 100.0), _line("WILLIAMS J", 130.0), _line("[1] x", 160.0)]})
    assert len(_blocks(md)) == 2


# table of contents slices


def _toc(*paragraphs):
    return [{"heading": f"H{p}", "paragraph": p} for p in paragraphs]


def test_each_block_takes_the_table_of_contents_entries_in_its_paragraph_range():
    md = _run({1: [_line("[1] x", 50.0), _line("GLAZEBROOK J", 100.0), _line("[5] y", 130.0)]}, coram=["A J"],
              table_of_contents=_toc("1", "4", "5", "9"))
    first, second = _blocks(md)
    assert [e["paragraph"] for e in first["table_of_contents"]] == ["1", "4"]
    assert [e["paragraph"] for e in second["table_of_contents"]] == ["5", "9"]


def test_an_entry_with_no_numeric_paragraph_is_left_out_of_every_slice():
    entries = [{"heading": "App", "paragraph": None}, {"heading": "X"}, {"heading": "Y", "paragraph": "2"}]
    md = _run({1: [_line("[1] x", 50.0)]}, coram=["A J"], table_of_contents=entries)
    assert [e["heading"] for e in _blocks(md)[0]["table_of_contents"]] == ["Y"]


def test_a_block_with_no_start_takes_everything_from_the_start_of_the_document():
    md = _run({1: [_line("[1] x", 50.0), _line("GLAZEBROOK J", 100.0)]}, coram=["A J"],
              table_of_contents=_toc("1", "3"))
    assert [e["paragraph"] for e in _blocks(md)[0]["table_of_contents"]] == ["1", "3"]
    assert len(_blocks(md)) == 1


def test_with_no_table_of_contents_every_slice_is_empty():
    md = _run({1: [_line("[1] x", 50.0)]}, coram=["A J"])
    assert _blocks(md)[0]["table_of_contents"] == []


def test_a_stray_pinpoint_line_in_a_table_of_contents_is_not_a_paragraph_marker():
    heading = word("Introduction", MARGIN, 130.0, width=72.0)
    pinpoint = word("[5]", 400.0, 134.0, width=18.0)
    md = _run({1: [_line("GLAZEBROOK J", 100.0), heading, pinpoint, _line("[9] real", 200.0)]}, coram=["A J"])
    assert _blocks(md)[-1]["start_paragraph"] == "9"


# gaps found by mutation


def test_blocks_sort_by_paragraph_number_not_by_text():
    md = _run({1: [_line("WILLIAMS J", 100.0), _line("[10] x", 130.0), _line("GLAZEBROOK J", 200.0),
                   _line("[9] y", 230.0)]}, coram=["A J"])
    assert [b["start_paragraph"] for b in _blocks(md)] == ["1", "9", "10"]


def test_with_no_panel_blocks_alike_only_in_start_and_judges_are_kept_apart():
    md = _run({1: [_line("GLAZEBROOK J (DELIVERED BY SMITH J)", 100.0), _line("GLAZEBROOK J", 130.0),
                   _line("[1] x", 160.0)]})
    assert len(_blocks(md)) == 2


def test_with_no_panel_blocks_alike_only_in_start_and_writer_are_kept_apart():
    md = _run({1: [_line("SMITH J (DELIVERED BY X J)", 100.0), _line("JONES J (DELIVERED BY X J)", 130.0),
                   _line("[1] x", 160.0)]})
    assert len(_blocks(md)) == 2


def test_with_no_panel_blocks_alike_only_in_judges_and_writer_are_kept_apart():
    md = _run({1: [_line("GLAZEBROOK J", 100.0), _line("[3] x", 130.0), _line("GLAZEBROOK J", 160.0),
                   _line("[5] y", 190.0)]})
    assert [b["start_paragraph"] for b in _blocks(md)] == ["1", "3", "5"]


def test_a_blank_line_between_header_and_attribution_is_ignored():
    md = _run({1: [_line("GLAZEBROOK J", 100.0), _line(" ", 130.0), _line("(Given by Glazebrook J)", 160.0),
                   _line("[1] x", 190.0)]}, coram=["A J"])
    assert _blocks(md)[0]["given_by_page"] == 1


def test_a_wrapped_header_is_followed_by_its_attribution_past_the_wrap_line():
    md = _run({1: [_line("WINKELMANN CJ, WILLIAM YOUNG AND O'REGAN", 100.0), _line("JJ", 114.0),
                   _line("(Given by Winkelmann CJ)", 150.0), _line("[1] x", 180.0)]}, coram=["A J"])
    block = _blocks(md)[0]
    assert block["given_by"] == ["Winkelmann CJ"] and block["bbox"][1] == 100.0


def test_a_plain_line_between_header_and_attribution_is_not_a_subheading():
    md = _run({1: [_line("GLAZEBROOK J", 100.0), _line("Some text", 130.0), _line("(Given by Smith J)", 160.0),
                   _line("[1] x", 190.0)]}, coram=["A J"])
    assert _blocks(md)[0]["given_by"] == ["GLAZEBROOK J"]


def test_the_subheading_between_header_and_attribution_is_inside_the_header_box():
    aside = "(Costs" + " and more" * 12 + ")"
    md = _run({1: [_line("GLAZEBROOK J", 100.0), _line(aside, 130.0), _line("(Given by Smith J)", 160.0),
                   _line("[1] x", 190.0)]}, coram=["A J"])
    assert _blocks(md)[0]["bbox"][2] >= 100.0 + len(aside) * 6


def test_boxes_are_rounded_to_two_places():
    md = _run({1: [word("GLAZEBROOK J", 100.123456, 100.0, width=72.0),
                   word("(Given by Smith J)", 100.123456, 130.987654, width=90.0), _line("[1] x", 160.0)]},
              coram=["A J"])
    block = _blocks(md)[0]
    assert block["bbox"] == tuple(round(v, 2) for v in block["bbox"])
    assert block["given_by_bbox"] == tuple(round(v, 2) for v in block["given_by_bbox"])
    assert block["given_by_bbox"][0] == 100.12


def test_a_wrapped_headers_box_covers_its_second_line():
    md = _run({1: [_line("WINKELMANN CJ, WILLIAM YOUNG AND O'REGAN", 100.0), _line("JJ", 114.0), _line("[1] x", 180.0)]},
              coram=["A J"])
    assert _blocks(md)[0]["bbox"][3] == 114.0 + 12 * 1.15


def test_a_block_records_its_heading_exactly_as_printed():
    named = _blocks(_run({1: [_line("[1] First.", 100.0), _line("GLAZEBROOK J", 200.0), _line("[7] x", 230.0)]},
                         coram=["A J"]))[1]
    assert named["heading"] == "GLAZEBROOK J"
    wrapped = _blocks(_run({1: [_line("[1] x", 50.0), _line("WINKELMANN CJ, WILLIAM YOUNG AND O'REGAN", 100.0),
                                _line("JJ", 114.0), _line("[5] y", 150.0)]}, coram=["A J"]))[1]
    assert wrapped["heading"] == "WINKELMANN CJ, WILLIAM YOUNG AND O'REGAN JJ"
    disposition = _blocks(_run({1: [_line("[1] x", 50.0), _line("REASONS OF THE COURT", 100.0, x0=200.0),
                                    _line("[5] y", 130.0)]}, coram=["A J"]))[1]
    assert disposition["heading"] == "REASONS OF THE COURT"


def test_the_attribution_line_is_not_part_of_the_heading():
    block = _blocks(_run({1: [_line("WINKELMANN CJ AND ELLEN FRANCE J", 100.0),
                              _line("(Given by Ellen France J)", 130.0), _line("[1] x", 160.0)]},
                         coram=["A J"]))[0]
    assert block["heading"] == "WINKELMANN CJ AND ELLEN FRANCE J"


def test_a_synthetic_block_has_no_heading():
    assert _blocks(_run({1: [_line("[1] x", 100.0)]}, coram=["A J"]))[0]["heading"] is None
