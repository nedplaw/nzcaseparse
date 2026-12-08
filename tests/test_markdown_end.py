"""What follows the last paragraph in `nzcaseparse.markdown`: sign-off, solicitors, delivery notice, appendices, notes."""

from nzcaseparse.markdown import render_markdown
from tests.markdown_helpers import _doc, _para, _marker, _footnote


# ── appendix / exclusions ────────────────────────────────────────────────

def test_warnings_appear_in_notes_and_unverified_fields_do_not():
    doc = _doc(
        verification={"reasons": [{"check": "parser_warnings", "code": "parser_warning",
                                   "message": "p9: footnote 3 has no in-text marker referencing it"}]},
        metadata={"unverified": ["coram", "hearing_date"]},
    )
    md = render_markdown(doc)
    assert "footnote 3 has no in-text marker" in md
    assert "could not verify" not in md
    assert "hearing_date" not in md


def test_footer_ends_the_front_matter_before_the_first_paragraph():
    """The page-1 footer is part of the first page, so it prints at the end of the front matter,
    after the order and contents and before the reasons, as plain text with no label."""
    doc = _doc(
        paragraphs=[_para("1", "Text.")],
        metadata={"footer": "Nation v Nation SC CIV 26/2004 [5 April 2005]",
                  "order_banner": "Leave is refused.",
                  "table_of_contents": [{"heading": "Intro", "paragraph": "1"}]},
    )
    md = render_markdown(doc)
    footer = "\nNation v Nation SC CIV 26/2004 [5 April 2005]\n"
    assert footer + "\n---\n" in md
    assert md.index("- Intro [1]") < md.index(footer) < md.index("[1]\tText.")
    assert "Footer:" not in md


def test_footer_is_escaped():
    md = render_markdown(_doc(metadata={"footer": "A*B v C [2020] NZSC 1 [1 May 2020]"}))
    assert "\nA\\*B v C [2020] NZSC 1 [1 May 2020]\n" in md


def test_footer_is_printed_once_and_not_again_at_the_end():
    doc = _doc(paragraphs=[_para("1", "Text.")], metadata={"footer": "X v Y [2020] NZSC 1 [1 May 2020]"})
    assert render_markdown(doc).count("X v Y [2020] NZSC 1 [1 May 2020]") == 1


def test_no_footer_renders_no_footer_section():
    assert "---" not in render_markdown(_doc(paragraphs=[_para("1", "Text.")]))


def test_appendices_rendered_after_end_matter():
    doc = {"metadata": {"solicitors": [{"firm or name": "Crown Law Office, Wellington", "for": "Respondent"}]},
           "paragraphs": [], "footnotes": [], "warnings": [],
           "appendices": [{"title": "APPENDIX", "numbered": False, "paragraphs": [],
                           "text": "Civil Aviation Act 1990", "pages": [22], "boxes": []}]}
    md = render_markdown(doc)
    assert "## APPENDIX" in md and "Civil Aviation Act 1990" in md
    assert md.index("Crown Law Office") < md.index("## APPENDIX")


def test_numbered_appendix_is_not_rendered_again_at_the_end():
    """A numbered appendix (2025-NZSC-18's "Appendix 1: ...", paras [120]ff)
    keeps its title heading and paragraphs in the body, so its entry has
    empty `text`; rendering its title again after the solicitors would print
    it twice."""
    doc = {"metadata": {}, "paragraphs": [], "footnotes": [], "warnings": [],
           "appendices": [{"title": "Appendix 1: Comparison", "numbered": True, "paragraphs": ["120"],
                           "text": "", "pages": [37], "boxes": []}]}
    assert "Appendix 1" not in render_markdown(doc)


def test_judge_sign_off_prints_right_after_the_last_paragraph():
    md = render_markdown(_doc(metadata={"judge_sign_off": "Hinton J", "solicitors": [{"firm or name": "X Law"}]},
                              paragraphs=[_para("18", "Costs are reserved.")]))
    assert md.index("[18]\tCosts are reserved.") < md.index("Hinton J") < md.index("**Solicitors:**")


def test_unnumbered_appendix_with_no_text_still_prints_its_title():
    doc = _doc(appendices=[{"title": "Appendix", "numbered": False, "text": "", "paragraphs": []}])
    assert "## Appendix" in render_markdown(doc)


def test_solicitors_render_after_footnotes_not_in_front_matter():
    doc = _doc(
        paragraphs=[_para("1", "Text.")],
        metadata={
            "parties": [{"name": "SIEMER", "role": "Applicant"}],
            "solicitors": [{"firm or name": "Crown Law", "for": "Respondent"}],
        },
    )
    md = render_markdown(doc)
    assert md.index("[1]\tText.") < md.index("**Solicitors:** Crown Law for Respondent")


def test_delivery_notice_is_printed_after_the_solicitors_and_counsel_at_the_end():
    doc = _doc(paragraphs=[_para("1", "Only paragraph.")],
               metadata={"delivery_notice": "This judgment was delivered by me.",
                         "solicitors": [{"firm or name": "Crown Law"}],
                         "closing_counsel": ["A Barrister"]})
    md = render_markdown(doc)
    assert (md.index("Only paragraph.") < md.index("**Solicitors:**") < md.index("**Counsel:**")
            < md.index("This judgment was delivered by me."))


def test_closing_counsel_listed_with_the_solicitors():
    doc = _doc(metadata={"solicitors": [{"firm or name": "Norris Ward McKinnon, Hamilton", "for": None}],
                         "closing_counsel": ["Matthew S King, Barrister, Tauranga"]})
    md = render_markdown(doc)
    assert "**Counsel:** Matthew S King, Barrister, Tauranga" in md


def test_closing_counsel_without_solicitors_still_appears():
    doc = _doc(metadata={"closing_counsel": ["K H Cook, Barrister, Christchurch"]})
    assert "K H Cook, Barrister, Christchurch" in render_markdown(doc)


def test_unknown_metadata_field_is_listed_as_not_placed_rather_than_dropped():
    doc = _doc(metadata={"some_new_field": "Wholly unexpected words"})
    md = render_markdown(doc)
    assert "## Text the parser did not place" in md
    assert "some_new_field" in md and "Wholly unexpected words" in md


def test_text_the_ledger_could_not_place_is_listed_with_its_page():
    doc = _doc(verification={"reasons": [
        {"check": "text_ledger", "code": "text_lost", "message": "'Stray words' is in no output field", "page": 3}]})
    md = render_markdown(doc)
    assert "## Text the parser did not place" in md
    assert "Page 3" in md and "Stray words" in md


def test_no_unplaced_section_when_everything_is_placed():
    doc = _doc(paragraphs=[_para("1", "Text.")], metadata={"court": "SUPREME COURT"})
    assert "did not place" not in render_markdown(doc)


# ── exact lines ─────────────────────────────────────────────────────────

def test_judge_sign_off_alone_is_printed_escaped():
    doc = _doc(paragraphs=[_para("1", "Text.")], metadata={"judge_sign_off": "Smith J*"})
    assert "Smith J\\*" in render_markdown(doc).splitlines()


def test_delivery_notice_alone_is_printed_in_italics_escaped_after_a_rule():
    doc = _doc(paragraphs=[_para("1", "Text.")], metadata={"delivery_notice": "Delivered *today*."})
    md = render_markdown(doc)
    assert "*Delivered \\*today\\*.*" in md.splitlines()
    assert "---\n\n*Delivered" in md


def test_solicitors_are_read_from_whichever_name_field_is_set():
    doc = _doc(metadata={"solicitors": [
        {"firm or name": "Firm A*", "for": "Appellant*"}, {"firm": "Firm B"}, {"name": "Firm C", "for": ""}, {"for": "nobody"}]})
    lines = render_markdown(doc).splitlines()
    assert "**Solicitors:** Firm A\\* for Appellant\\*" in lines
    assert "**Solicitors:** Firm B" in lines
    assert "**Solicitors:** Firm C" in lines
    assert not any("for nobody" in line for line in lines if line.startswith("**Solicitors:**"))


def test_closing_counsel_alone_is_printed_after_a_rule():
    doc = _doc(metadata={"closing_counsel": ["A Barrister*"]})
    md = render_markdown(doc)
    assert "---\n\n**Counsel:** A Barrister\\*\n" in md


def test_no_rule_is_printed_when_there_is_no_end_matter():
    assert "---" not in render_markdown(_doc(paragraphs=[_para("1", "Text.")]))


def test_appendices_print_by_numbered_flag_and_text():
    doc = _doc(appendices=[
        {"title": "Appendix A", "text": "Body *x*", "numbered": False},
        {"title": "Appendix B", "text": "", "numbered": False},
        {"title": "Appendix C", "text": "", "numbered": True},
        {"title": "Appendix D", "text": "Numbered with text"},
        {"title": "Appendix E", "text": ""},
        {"text": "Untitled", "numbered": False}])
    lines = render_markdown(doc).splitlines()
    assert lines.count("## Appendix A") == 1 and "Body \\*x\\*" in lines
    assert "## Appendix B" in lines
    assert "## Appendix C" not in lines and "## Appendix E" not in lines
    assert "## Appendix D" in lines and "Numbered with text" in lines
    assert "## " in lines


def _notes_doc(reasons=(), unverified=()):
    return _doc(verification={"reasons": list(reasons)}, metadata={"unverified": list(unverified)})


_WARNING = {"check": "parser_warnings", "code": "parser_warning", "message": "w*1"}
_OTHER = {"check": "required_fields", "code": "missing", "message": "not a warning"}


def test_warnings_are_escaped_and_other_checks_are_not_warnings():
    md = render_markdown(_notes_doc([_WARNING, _OTHER]))
    assert "*Warning: w\\*1*" in md.splitlines()
    assert "not a warning" not in md


def test_notes_with_only_warnings_are_the_warning_lines():
    md = render_markdown(_notes_doc([_WARNING]))
    assert "## Notes" in md and "could not verify" not in md


def test_unverified_fields_alone_print_no_notes_at_all():
    md = render_markdown(_notes_doc(unverified=["coram", "hearing_date"]))
    assert "## Notes" not in md
    assert "could not verify" not in md
    assert "coram" not in md


# ── the closing net ─────────────────────────────────────────────────────

def test_a_field_with_unshown_words_is_listed_with_its_page_and_escaped():
    doc = _doc(metadata={"mystery": "Unseen*words", "provenance": {"mystery": {"page": 4}}})
    assert "- Page 4, field `mystery`: Unseen\\*words" in render_markdown(doc).splitlines()


def test_a_field_with_no_page_is_listed_without_one():
    doc = _doc(metadata={"mystery": "Unseenwords"})
    assert "- field `mystery`: Unseenwords" in render_markdown(doc).splitlines()


def test_a_field_whose_words_are_all_shown_in_another_case_is_not_listed():
    doc = _doc(paragraphs=[_para("1", "elias said so")], metadata={"mystery": "ELIAS"})
    assert "did not place" not in render_markdown(doc)


def test_a_tuple_value_is_read_like_a_list():
    doc = _doc(metadata={"mystery": ("Aword", "Bword")})
    assert "- field `mystery`: Aword; Bword" in render_markdown(doc).splitlines()


def test_provenance_unverified_and_judgment_type_are_never_listed():
    doc = _doc(metadata={
        "provenance": {"coram": {"page": 1, "bbox": [0, 0, 1, 1], "raw": "Rawwords"}},
        "judgment_type": "individual", "unverified": ["zzzword"]})
    md = render_markdown(doc)
    assert "did not place" not in md and "Rawwords" not in md


def test_strings_under_number_and_run_keys_are_not_words_to_place():
    doc = _doc(metadata={"mystery": {"number": "12", "start_paragraph": "55", "paragraph": "77",
                                     "before_paragraph": "99", "italic_runs": [{"text": "Zzz"}],
                                     "bold_runs": [{"text": "Yyy"}], "text": "Seenword"}})
    md = render_markdown(doc)
    net = md.split("## Text the parser did not place")[1]
    assert "Seenword" in net
    for text in ("12", "55", "77", "99", "Zzz", "Yyy"):
        assert text not in net


def test_lost_text_is_listed_with_its_page_and_unwrapped():
    doc = _doc(verification={"reasons": [
        {"check": "text_ledger", "code": "text_lost", "message": "'Lost *words' is in no output field", "page": 3},
        {"check": "text_ledger", "code": "text_lost", "message": "'Two\nlines' is in no output field"},
        {"check": "text_ledger", "code": "text_lost", "message": "unformatted message"},
        {"check": "x", "code": "other", "message": "'zzz' is in no output field"}]})
    md = render_markdown(doc)
    assert "- Page 3: Lost \\*words" in md.splitlines()
    assert "- Two\nlines" in md
    assert "- unformatted message" in md.splitlines()
    assert "zzz" not in md


def test_the_sections_come_in_their_fixed_order_and_the_text_ends_on_one_newline():
    doc = _doc(
        paragraphs=[_para("1", "Text.")], footnotes=[_footnote(1, "Unplaced note.")],
        appendices=[{"title": "Appendix A", "text": "Appendix body.", "numbered": False}],
        metadata={"judge_sign_off": "Smith J", "footer": "Footer text", "solicitors": [{"firm": "Firm A"}],
                  "mystery": "Unseenwords"},
        verification={"reasons": [{"check": "parser_warnings", "code": "parser_warning", "message": "w"}]})
    md = render_markdown(doc)
    order = ["\nFooter text\n", "Smith J\n", "## Footnotes not placed", "**Solicitors:** Firm A",
             "## Appendix A", "## Text the parser did not place", "## Notes"]
    positions = [md.index(part) for part in order]
    assert positions == sorted(positions)
    assert md.endswith("\n") and not md.endswith("\n\n")


def test_an_empty_result_is_a_judgment_heading_alone():
    assert render_markdown({}) == "# Judgment\n"
    assert render_markdown({"metadata": None}) == "# Judgment\n"
