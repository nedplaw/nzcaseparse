"""The Markdown prints what the PDF prints and invents nothing a reader would take for the court's own words
(Project rule, 2026-12-06: a reader should not need the PDF to know who sat or who wrote)."""

from nzcaseparse.markdown import render_markdown
from nzcaseparse.markdown.title import title_case
from tests.markdown_helpers import _doc, _para

NL = chr(10)


def _block(heading, judges, given_by=None, given_by_page=None, start="1", synthetic=False):
    return {"heading": heading, "judges": judges, "given_by": given_by or judges, "given_by_page": given_by_page,
            "start_paragraph": start, "synthetic": synthetic}


# ── reasons headings: exactly as printed, with "(Given by …)" only where printed ─────────────────────────

def test_a_panel_heading_prints_as_the_pdf_prints_it_with_the_given_by_line_beneath():
    # [2024] NZSC 178 p 2 and p 96
    doc = _doc(paragraphs=[_para("1", "One."), _para("271", "Two.")], metadata={"reasons": [
        _block("WINKELMANN CJ, O’REGAN, WILLIAMS AND KÓS JJ", ["WINKELMANN CJ", "O’REGAN", "WILLIAMS", "KÓS JJ"],
               ["Winkelmann CJ"], given_by_page=2),
        _block("GLAZEBROOK J", ["GLAZEBROOK J"], start="271")]})
    md = render_markdown(doc)
    assert f"## WINKELMANN CJ, O’REGAN, WILLIAMS AND KÓS JJ{NL}{NL}*(Given by Winkelmann CJ)*{NL}" in md
    assert f"## GLAZEBROOK J{NL}{NL}[271]" in md
    assert "Reasons of" not in md


def test_a_bare_reasons_heading_prints_even_when_it_is_the_only_block():
    # [2020] NZSC 26 p 1: a centred "REASONS" over "Background"
    doc = _doc(paragraphs=[_para("1", "One.")], metadata={"reasons": [_block("REASONS", ["Glazebrook", "Ellen France JJ"])]})
    assert f"## REASONS{NL}{NL}[1]" in render_markdown(doc)


def test_the_given_by_line_after_a_reasons_heading_names_every_writer():
    # [2022] NZSC 115 p 10: "REASONS" over "(Given by Winkelmann CJ and O’Regan J)"
    doc = _doc(paragraphs=[_para("26", "x")], metadata={"reasons": [
        _block("REASONS", [], ["Winkelmann CJ", "O’Regan J"], given_by_page=10, start="26")]})
    assert f"## REASONS{NL}{NL}*(Given by Winkelmann CJ and O’Regan J)*{NL}" in render_markdown(doc)


def test_a_block_the_parser_built_without_a_printed_heading_gets_none():
    doc = _doc(paragraphs=[_para("1", "One."), _para("9", "Two.")], metadata={"reasons": [
        _block(None, ["Elias CJ", "Arnold J"], ["the Court"], synthetic=True),
        _block("SMITH J", ["SMITH J"], start="9")]})
    md = render_markdown(doc)
    assert "Elias CJ" not in md and "Reasons of" not in md
    assert f"## SMITH J{NL}" in md
    assert md.count(NL + "## ") == 1


def test_a_block_from_json_written_before_headings_were_recorded_prints_no_heading():
    doc = _doc(paragraphs=[_para("1", "One.")], metadata={"reasons": [
        {"judges": ["Smith J"], "given_by": ["Smith J"], "start_paragraph": "1", "synthetic": False}]})
    assert "Smith J" not in render_markdown(doc)


def test_the_summary_heading_prints_before_the_first_paragraph_with_its_given_by():
    # [2022] NZSC 115 p 2: "SUMMARY OF RESULT"
    doc = _doc(paragraphs=[_para("1", "One.")], metadata={
        "summary_of_reasons_heading": {"heading": "SUMMARY OF RESULT", "given_by": None}})
    md = render_markdown(doc)
    assert f"## SUMMARY OF RESULT{NL}{NL}[1]" in md
    doc = _doc(paragraphs=[_para("1", "One.")], metadata={
        "summary_of_reasons_heading": {"heading": "SUMMARY OF REASONS", "given_by": "Winkelmann CJ"}})
    assert f"## SUMMARY OF REASONS{NL}{NL}*(Given by Winkelmann CJ)*{NL}" in render_markdown(doc)


# ── the front page ─────────────────────────────────────────────────────────────────────────────────────

def test_the_front_page_prints_no_order_label_and_no_given_by_line():
    doc = _doc(metadata={"disposition_heading": "JUDGMENT OF THE COURT", "given_by": "the Court",
                         "order_banner": "Leave is granted."})
    md = render_markdown(doc)
    assert "## Order" not in md and "Given by" not in md
    assert md.index("**JUDGMENT OF THE COURT**") < md.index("Leave is granted.")


def test_the_contents_heading_is_the_one_the_pdf_prints():
    doc = _doc(metadata={"table_of_contents": [{"heading": "Intro", "paragraph": "1"}]})
    lines = render_markdown(doc).splitlines()
    assert "## Table of Contents" in lines and "## Contents" not in lines


def test_a_table_of_contents_running_head_that_got_into_an_entry_is_dropped():
    # [2022] NZSC 115: "Table of Contents Similar accounts and timing of contaminating events"
    doc = _doc(metadata={"table_of_contents": [
        {"heading": "Table of Contents Similar accounts and timing", "paragraph": "310"}]})
    md = render_markdown(doc)
    assert "- Similar accounts and timing [310]" in md


def test_the_bench_is_joined_with_commas_and_a_last_and():
    doc = _doc(metadata={"coram": ["Winkelmann CJ", "Glazebrook", "O’Regan", "Williams", "Arnold JJ"]})
    assert "| **Coram:** | Winkelmann CJ, Glazebrook, O’Regan, Williams and Arnold JJ |" in render_markdown(doc)
    doc = _doc(metadata={"coram": ["Gault J", "Blanchard J"]})
    assert "| **Coram:** | Gault J and Blanchard J |" in render_markdown(doc)
    doc = _doc(metadata={"coram": ["Elias CJ"]})
    assert "| **Coram:** | Elias CJ |" in render_markdown(doc)


def test_counsel_lines_stay_joined_with_semicolons():
    doc = _doc(metadata={"counsel": ["A for B", "C for D"]})
    assert "| **Counsel:** | A for B; C for D |" in render_markdown(doc)


def test_a_role_the_pdf_did_not_print_is_not_shown():
    # [2005] NZSC De May: no role under either name
    parties = [{"name": "A", "role": "Appellant", "role_backfilled": True},
               {"name": "B", "role": "Respondent", "role_backfilled": True, "role_inferred": True}]
    md = render_markdown(_doc(metadata={"parties": parties}))
    assert "Appellant" not in md and "Respondent" not in md and "Role" not in md
    assert "| **BETWEEN** | A |" in md


def test_printed_roles_keep_their_column():
    parties = [{"name": "A", "role": "Appellant"}, {"name": "B", "role": "Respondent"}]
    assert "| **BETWEEN** | A | Appellant |" in render_markdown(_doc(metadata={"parties": parties}))


def test_a_bare_v_layout_prints_name_v_name_not_between_and():
    parties = [{"name": "RAMON DE MAY", "role": "", "connector": "v"}, {"name": "THE QUEEN", "role": "", "connector": "v"}]
    md = render_markdown(_doc(metadata={"parties": parties}))
    assert f"| RAMON DE MAY |{NL}| v |{NL}| THE QUEEN |" in md
    assert "BETWEEN" not in md


# ── title and rules ────────────────────────────────────────────────────────────────────────────────────

def test_short_ordinary_words_in_an_all_capitals_title_are_re_cased():
    assert title_case("YINGQIU ZHANG v WESTPAC NEW ZEALAND LIMITED [2020] NZSC 26") == (
        "Yingqiu Zhang v Westpac New Zealand Limited [2020] NZSC 26")
    assert title_case("TAURANGA LAW v JOHN APPLETON AND ORS [2013] NZSC 126") == (
        "Tauranga Law v John Appleton and Ors [2013] NZSC 126")
    assert title_case("BNZ INVESTMENTS LTD v AB [2020] NZSC 1") == "BNZ Investments Ltd v AB [2020] NZSC 1"


def test_two_rules_in_a_row_become_one():
    doc = _doc(paragraphs=[_para("1", "x")], metadata={
        "footer": "A v B [2020] NZSC 1 [1 May 2020]", "solicitors": [{"firm": "Crown Law"}]},
        verification={"status": "flagged", "reasons": [{"check": "parser_warnings", "code": "parser_warning",
                                                       "message": "m"}]})
    assert "---" + NL + NL + "---" not in render_markdown(doc)


# ── the reasons index ("REASONS / Para No / one row per set of reasons") ───────────────────────────────

def _index(*rows, heading=("REASONS", "Para No")):
    entries = [{"judges": [], "start_paragraph": "1", "text": text} for text in rows]
    if heading:
        entries[0]["heading"] = list(heading)
    return entries


def test_the_reasons_index_prints_as_a_heading_and_a_two_column_table():
    # [2024] NZSC 178 p 2
    doc = _doc(metadata={"reasons_index": _index("Winkelmann CJ, O’Regan, Williams and Kós JJ [1]",
                                                 "Glazebrook J [271]")})
    md = render_markdown(doc)
    table = (f"## REASONS{NL}{NL}| | Para No |{NL}|---|---|{NL}"
             f"| Winkelmann CJ, O’Regan, Williams and Kós JJ | [1] |{NL}| Glazebrook J | [271] |{NL}")
    assert table in md


def test_the_reasons_index_sits_after_the_order_and_before_the_table_of_contents():
    doc = _doc(metadata={"order_banner": "The appeal is allowed.", "reasons_index": _index("Smith J [1]"),
                         "table_of_contents": [{"heading": "Intro", "paragraph": "1"}]})
    md = render_markdown(doc)
    assert md.index("The appeal is allowed.") < md.index("## REASONS") < md.index("## Table of Contents")


def test_an_index_row_with_no_paragraph_bracket_keeps_its_whole_text():
    doc = _doc(metadata={"reasons_index": _index("Summary of Reasons", heading=None)})
    assert "| Summary of Reasons | |" in render_markdown(doc)


def test_an_index_with_no_printed_heading_prints_no_heading_line():
    doc = _doc(metadata={"reasons_index": _index("Smith J [1]", heading=None)})
    md = render_markdown(doc)
    assert "## REASONS" not in md and "| Smith J | [1] |" in md


def test_an_index_read_before_row_text_was_recorded_prints_nothing():
    doc = _doc(metadata={"reasons_index": [{"judges": ["Smith J"], "start_paragraph": "1"}]})
    assert "| Smith J |" not in render_markdown(doc) and "## REASONS" not in render_markdown(doc)


# ── the Table of Contents sits under the reasons heading it belongs to ──────────────────────────────────

def _toc(*pairs):
    return [{"heading": heading, "paragraph": paragraph} for heading, paragraph in pairs]


def _toc_block(heading, start, entries, judges=None, given_by_page=None, synthetic=False):
    block = _block(heading, judges or [], start=start, synthetic=synthetic, given_by_page=given_by_page)
    block["table_of_contents"] = entries
    return block


def test_the_table_of_contents_prints_under_the_reasons_heading_before_the_first_paragraph():
    # [2020] NZSC 26 p 1 and [2024] NZSC 178 p 2: heading, "(Given by …)", then the Table of Contents
    entries = _toc(("Background", "1"), ("Result", "9"))
    doc = _doc(paragraphs=[_para("1", "One."), _para("9", "Nine.")], metadata={
        "order_banner": "Appeal allowed.", "table_of_contents": entries,
        "reasons": [_toc_block("WINKELMANN CJ", "1", entries, ["Winkelmann CJ"], given_by_page=2)]})
    md = render_markdown(doc)
    assert (md.index("Appeal allowed.") < md.index("## WINKELMANN CJ") < md.index("(Given by")
            < md.index("## Table of Contents") < md.index("- Background [1]") < md.index("[1]" + chr(9)))
    assert md.count("## Table of Contents") == 1


def test_each_blocks_entries_print_under_its_own_heading():
    # [2022] NZSC 115: the summary has no contents; the second set of reasons (para 26 on) has them
    entries = _toc(("A BACKGROUND", "26"), ("B THE APPEAL", "73"))
    doc = _doc(paragraphs=[_para("1", "One."), _para("26", "Two.")], metadata={
        "table_of_contents": entries,
        "reasons": [_toc_block(None, "1", [], synthetic=True), _toc_block("REASONS", "26", entries)]})
    md = render_markdown(doc)
    assert md.index("[1]" + chr(9)) < md.index("## REASONS") < md.index("## Table of Contents") < md.index("[26]")
    assert md.count("## Table of Contents") == 1


def test_a_block_with_no_printed_heading_still_gets_its_contents_before_its_first_paragraph():
    entries = _toc(("Intro", "1"))
    doc = _doc(paragraphs=[_para("1", "One.")], metadata={
        "table_of_contents": entries, "reasons": [_toc_block(None, "1", entries, ["A J"], synthetic=True)]})
    md = render_markdown(doc)
    assert md.index("## Table of Contents") < md.index("[1]" + chr(9))


def test_contents_stay_on_the_front_page_when_the_blocks_do_not_account_for_every_entry():
    entries = _toc(("Intro", "1"), ("Appendix", "A"))  # a non-numeric paragraph falls in no block's slice
    doc = _doc(paragraphs=[_para("1", "One.")], metadata={
        "table_of_contents": entries, "reasons": [_toc_block("REASONS", "1", _toc(("Intro", "1")))]})
    md = render_markdown(doc)
    assert md.index("## Table of Contents") < md.index("## REASONS")
    assert "- Appendix [A]" in md


def test_contents_stay_on_the_front_page_when_a_block_starts_at_no_paragraph_of_the_judgment():
    entries = _toc(("Intro", "1"))
    doc = _doc(paragraphs=[_para("1", "One.")], metadata={
        "table_of_contents": entries, "reasons": [_toc_block("REASONS", "4", entries)]})
    md = render_markdown(doc)
    assert md.count("## Table of Contents") == 1 and md.index("## Table of Contents") < md.index("[1]" + chr(9))
