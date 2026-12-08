from dataclasses import replace

import pytest

from nzcaseparse.appendices import APPENDIX_TITLE, split_appendices
from nzcaseparse.calibrate import calibrate
from tests.factories import APPARATUS, MARKER, make_doc, word


def _body(page, top, n):
    return [word(f"[{n}]", 113, top, width=20, page=page),
            word("The appeal is dismissed for the reasons given.", 150, top, width=300, page=page)]


def _solicitors(page, top, firm="Crown Law Office, Wellington for Respondent"):
    return [word("Solicitors:", 113, top, width=60, page=page),
            word(firm, 113, top + 14, width=250, page=page)]


def _split(doc):
    return split_appendices(doc, calibrate(doc))


def _summary(apps):
    return [(a["title"], a["numbered"], a["paragraphs"], a["text"], a["pages"]) for a in apps]


# -- title forms ------------------------------------------------------------

@pytest.mark.parametrize("title", [
    "APPENDIX", "Appendix", "APPENDIX I:  DP 121330", "Appendix 1: Comparison of s 9 of the 1994 Act",
    "Appendix: relevant legislation", "SCHEDULE A – complete list of Respondents",
    "Schedule F3 – Grid Reliability Standards", "Annex B", "Appendix Two: Post-refinancing diagram",
    "APPENDIX ONE", "APPENDIX FOUR", "APPENDIX THREE:  Decision-making flow chart",
    "APPENDIX OF STATUTORY PROVISIONS APPLICABLE AT THE TIME THE", "ANNEXURE A",
    "Schedule — Transcript passages relied on by counsel for the appellant",
    "APPENDIX:  RELEVANT PROVISIONS OF ELECTORAL ACT 1993", "Schedule 1"])
def test_appendix_title_forms(title):
    assert APPENDIX_TITLE.match(title)


@pytest.mark.parametrize("line", [
    "Schedule 1 cl 2.  None of the exceptions to that general rule apply.",
    "Appendices to the affidavit were not before the Judge.",
    "APPENDIX TO THE CASE ON APPEAL IS IRRELEVANT BECAUSE",
    "Appendix.", "Appendix 3.", "Schedule 1A offence in the District Court or the High Court;",
    "Schedule attached.  The right to take lines of road is reserved."])
def test_prose_that_starts_like_a_title_is_not_a_title(line):
    assert not APPENDIX_TITLE.match(line)


# -- where the appendix starts ----------------------------------------------

def test_a_title_on_a_new_page_after_the_solicitors_label_starts_an_appendix():
    p1 = _body(1, 100, 1)
    p2 = _body(2, 100, 2) + _solicitors(2, 700)
    p3 = [word("Page 3 of 3", 270, 40, width=70, page=3),
          word("APPENDIX", 270, 72, width=70, page=3, bold=True),
          word("Civil Aviation Act 1990", 113, 100, width=150, page=3),
          word("27A Interpretation", 113, 120, width=120, page=3)]
    body, apps = _split(make_doc({1: p1, 2: p2, 3: p3}))
    assert [e.text for e in body.elements if e.page == 3] == ["Page 3 of 3"]
    assert len(body.pages) == 3
    assert _summary(apps) == [("APPENDIX", False, [], "Civil Aviation Act 1990 27A Interpretation", [3])]


def test_a_very_long_line_is_not_a_title_even_if_it_starts_like_one():
    long_line = "Appendix: " + "relevant provisions of the Act as they stood " * 5
    p1 = _body(1, 100, 1) + _solicitors(1, 700)
    p2 = [word(long_line, 113, 72, width=500, page=2, bold=True)]
    assert _split(make_doc({1: p1, 2: p2}))[1] == []


def test_a_title_far_from_the_margins_and_the_centre_is_not_a_title():
    p1 = _body(1, 100, 1) + _solicitors(1, 700)
    p2 = [word("APPENDIX", 200, 72, width=50, page=2, bold=True), word("Text.", 113, 100, width=40, page=2)]
    assert _split(make_doc({1: p1, 2: p2}))[1] == []


def test_a_title_at_the_right_margin_is_found():
    p1 = _body(1, 100, 1) + _solicitors(1, 700)
    p2 = [word("APPENDIX", 395, 72, width=55, page=2, bold=True),
          word("Civil Aviation Act 1990", 113, 100, width=150, page=2)]
    _, apps = _split(make_doc({1: p1, 2: p2}))
    assert [a["title"] for a in apps] == ["APPENDIX"]


def test_a_title_below_the_solicitors_block_on_the_same_page_starts_an_appendix():
    p1 = _body(1, 100, 1)
    p2 = _body(2, 72, 2) + _solicitors(2, 400) + [
        word("Appendix: relevant legislation", 113, 460, width=200, page=2, bold=True),
        word("Section 5 Interpretation", 113, 480, width=160, page=2)]
    body, apps = _split(make_doc({1: p1, 2: p2}))
    assert not any("legislation" in e.text or "Section 5" in e.text for e in body.elements)
    assert any(e.text.startswith("Crown Law") for e in body.elements)
    assert (apps[0]["title"], apps[0]["text"]) == ("Appendix: relevant legislation", "Section 5 Interpretation")


def test_contents_rows_that_name_an_appendix_do_not_start_one():
    p1 = [word("Table of Contents", 250, 72, width=120),
          word("Appendix 1: Comparison of s 9 of the 1994 Act", 113, 100, width=300)] + _body(1, 140, 1)
    p2 = _body(2, 72, 2) + _solicitors(2, 700, "Russell Law, Wellington for Appellant")
    p3 = [word("Appendix 1: Comparison of s 9 of the 1994 Act", 113, 72, width=300, page=3, bold=True),
          word("Section 9", 113, 100, width=60, page=3)]
    body, apps = _split(make_doc({1: p1, 2: p2, 3: p3}))
    assert [a["pages"] for a in apps] == [[3]]
    assert any(e.page == 1 and e.text.startswith("Table of") for e in body.elements)


def test_a_cover_page_solicitors_label_with_the_appendix_after_the_reasons():
    p1 = _solicitors(1, 700, "Meredith Law, Auckland")
    p2 = _body(2, 72, 1) + _body(2, 120, 2)
    p3 = [word("Appendix", 113, 72, width=60, page=3, bold=True), word("Photographs", 113, 100, width=80, page=3)]
    _, apps = _split(make_doc({1: p1, 2: p2, 3: p3}))
    assert (apps[0]["title"], apps[0]["pages"]) == ("Appendix", [3])


def test_a_page_opening_schedule_heading_in_the_middle_of_the_reasons_is_not_an_appendix():
    p1 = _body(1, 100, 1) + _body(1, 140, 2)
    p2 = [word("Schedule 2", 113, 72, width=70, page=2, bold=True)] + _body(2, 100, 3)
    doc = make_doc({1: p1, 2: p2})
    body, apps = _split(doc)
    assert body is doc and apps == []


def test_an_appendix_before_the_solicitors_block_stops_at_the_label():
    p1 = _body(1, 100, 1) + _body(1, 140, 2)
    p2 = [word("APPENDIX", 270, 72, width=70, page=2, bold=True),
          word("Immigration Act 1987", 113, 100, width=150, page=2)]
    p3 = [word("Article 64", 113, 72, width=70, page=3)] + _solicitors(3, 400, "Bell Law, Wellington for Second Respondent")
    body, apps = _split(make_doc({1: p1, 2: p2, 3: p3}))
    assert (apps[0]["text"], apps[0]["pages"]) == ("Immigration Act 1987 Article 64", [2, 3])
    assert [e.text for e in body.elements if e.page == 3] == ["Solicitors:", "Bell Law, Wellington for Second Respondent"]


def test_no_appendix_returns_the_same_document():
    doc = make_doc({1: _body(1, 100, 1)})
    body, apps = _split(doc)
    assert body is doc and apps == []


# -- entries ----------------------------------------------------------------

def test_each_title_starts_a_new_appendix():
    p1 = _body(1, 100, 1) + _solicitors(1, 700, "Bell Law, Auckland for Appellant")
    p2 = [word("APPENDIX I:  DP 121330", 113, 72, width=160, page=2, bold=True),
          word("Plan text one", 113, 100, width=100, page=2)]
    p3 = [word("APPENDIX II:  DP 130306", 113, 72, width=160, page=3, bold=True),
          word("Plan text two", 113, 100, width=100, page=3)]
    _, apps = _split(make_doc({1: p1, 2: p2, 3: p3}))
    assert [(a["title"], a["text"], a["pages"]) for a in apps] == [
        ("APPENDIX I:  DP 121330", "Plan text one", [2]), ("APPENDIX II:  DP 130306", "Plan text two", [3])]


def test_a_title_with_a_different_label_inside_an_appendix_stays_in_its_text():
    p1 = _body(1, 100, 1) + _solicitors(1, 700)
    p2 = [word("APPENDIX", 270, 72, width=70, page=2, bold=True),
          word("Arbitration Act 1996", 113, 100, width=150, page=2),
          word("Schedule 1", 270, 130, width=70, page=2, bold=True),
          word("Arbitration procedure", 113, 150, width=150, page=2)]
    _, apps = _split(make_doc({1: p1, 2: p2}))
    assert [a["title"] for a in apps] == ["APPENDIX"]
    assert apps[0]["text"] == "Arbitration Act 1996 Schedule 1 Arbitration procedure"


def test_a_bare_plural_line_above_the_first_title_opens_the_run_but_is_no_entry():
    p1 = _body(1, 100, 1) + _solicitors(1, 700)
    p2 = [word("Appendices", 113, 72, width=70, page=2, bold=True),
          word("Appendix 1: Authorised restricted activities", 113, 100, width=250, page=2, bold=True),
          word("Dumping of spoil", 113, 130, width=100, page=2)]
    body, apps = _split(make_doc({1: p1, 2: p2}))
    assert not any(e.text == "Appendices" for e in body.elements)
    assert [(a["title"], a["text"]) for a in apps] == [("Appendix 1: Authorised restricted activities", "Dumping of spoil")]


def test_the_running_footer_is_neither_appendix_text_nor_a_page_opener():
    footer = "ALPHA & ORS V BETA LIMITED CA CA796/2009"
    p1 = _body(1, 100, 1)
    p2 = _body(2, 100, 2) + [word(footer, 113, 760, size=9.0, width=300, page=2)]
    p3 = [word("APPENDIX", 270, 72, width=70, page=3, bold=True),
          word("The development", 113, 100, width=150, page=3),
          word(footer, 113, 760, size=9.0, width=300, page=3)]
    body, apps = _split(make_doc({1: p1, 2: p2, 3: p3}))
    assert apps[0]["text"] == "The development"
    assert not any(e.page == 3 for e in body.elements)


# -- numbered appendices ----------------------------------------------------

def test_an_appendix_that_continues_the_paragraph_sequence_stays_in_the_body():
    p1 = _body(1, 100, 104)
    p2 = _body(2, 100, 105) + _body(2, 140, 106) + _solicitors(2, 400)
    p3 = [word("Appendix: relevant legislation", 113, 72, width=200, page=3, bold=True)] + _body(3, 100, 107)
    p4 = [word("Appendix 2: other provisions", 113, 72, width=200, page=4, bold=True)] + _body(4, 100, 108)
    doc = make_doc({1: p1, 2: p2, 3: p3, 4: p4})
    body, apps = _split(doc)
    assert body is doc
    assert _summary(apps) == [("Appendix: relevant legislation", True, ["107"], "", [3]),
                              ("Appendix 2: other provisions", True, ["108"], "", [4])]
    assert [b["page"] for b in apps[0]["boxes"]] == [3]


def test_numbered_or_not_is_decided_per_appendix():
    p1 = _body(1, 100, 105)
    p2 = _body(2, 100, 106) + _solicitors(2, 400)
    p3 = [word("APPENDIX ONE", 260, 72, width=90, page=3, bold=True),
          word("GRS Grid Reliability Standards", 113, 100, width=200, page=3)]
    p4 = [word("APPENDIX TWO", 260, 72, width=90, page=4, bold=True)] + _body(4, 100, 107)
    body, apps = _split(make_doc({1: p1, 2: p2, 3: p3, 4: p4}))
    assert [(a["title"], a["numbered"], a["paragraphs"], a["text"]) for a in apps] == [
        ("APPENDIX ONE", False, [], "GRS Grid Reliability Standards"), ("APPENDIX TWO", True, ["107"], "")]
    assert not any(e.page == 3 for e in body.elements)
    assert any(e.text == "[107]" for e in body.elements)


def test_the_sequence_continues_from_the_last_number_before_the_appendix_not_the_highest():
    # A quoted "[100]" in an 81-paragraph judgment must not hide the appendix's [82].
    p1 = _body(1, 100, 80) + [word("[100]", 113, 140, width=24), word("Quoted from the Court below.", 150, 140, width=300)]
    p2 = _body(2, 100, 81) + _solicitors(2, 400)
    p3 = [word("APPENDIX", 270, 72, width=70, page=3, bold=True)] + _body(3, 100, 82)
    doc = make_doc({1: p1, 2: p2, 3: p3})
    body, apps = _split(doc)
    assert body is doc and apps[0]["numbered"] is True and apps[0]["paragraphs"] == ["82"]


def test_a_numbered_entry_lists_only_the_numbers_that_continue_the_sequence():
    p1 = _body(1, 100, 85)
    p2 = _body(2, 100, 86) + _solicitors(2, 400)
    p3 = [word("Appendix", 290, 72, width=60, page=3, bold=True)] + _body(3, 100, 87) + [
        word('[3]" are deleted.', 113, 140, width=100, page=3)] + _body(3, 180, 88)
    _, apps = _split(make_doc({1: p1, 2: p2, 3: p3}))
    assert apps[0]["numbered"] is True and apps[0]["paragraphs"] == ["87", "88"]


def test_an_appendix_that_restarts_its_numbering_at_one_is_split_off():
    p1 = _body(1, 100, 369) + _body(1, 140, 370) + _solicitors(1, 400)
    p2 = [word("APPENDIX", 270, 72, width=70, page=2, bold=True)] + _body(2, 100, 1) + _body(2, 140, 2)
    body, apps = _split(make_doc({1: p1, 2: p2}))
    assert all(e.page == 1 for e in body.elements)
    assert apps[0]["numbered"] is False
    assert apps[0]["text"].startswith("[1] The appeal is dismissed")


# -- footnotes inside an appendix -------------------------------------------

def test_a_footnote_marker_on_the_title_and_the_footnote_under_the_rule_stay_in_the_body():
    p1 = _body(1, 100, 1) + _solicitors(1, 400)
    p2 = [word("Appendix A: Photographs of the property", 113, 72, width=280, page=2, bold=True),
          word("121", 395, 70, size=MARKER, superscript=True, width=10, page=2),
          word("Photograph 1", 113, 100, width=90, page=2),
          word("121", 113, 700, size=APPARATUS, width=12, page=2),
          word("Taken by the respondent in 2019.", 130, 700, size=APPARATUS, width=200, page=2)]
    doc = make_doc({1: p1, 2: p2})
    doc.pages[1] = replace(doc.pages[1], footnote_rule_top=690.0)
    body, apps = _split(doc)
    assert apps[0]["title"] == "Appendix A: Photographs of the property"
    assert apps[0]["text"] == "Photograph 1"
    assert [e.text for e in body.elements if e.page == 2] == ["121", "121", "Taken by the respondent in 2019."]


def test_a_rule_under_an_appended_acts_heading_with_no_marker_above_it_is_not_a_footnote_rule():
    p1 = _body(1, 100, 1) + _solicitors(1, 400)
    p2 = [word("APPENDIX", 270, 72, width=70, page=2, bold=True),
          word("Arbitration Act 1996", 240, 106, width=130, page=2, bold=True),
          word("31 Form and contents of award", 113, 189, size=APPARATUS, width=200, page=2),
          word("(1) The award shall be made in writing.", 113, 213, size=APPARATUS, width=250, page=2)]
    doc = make_doc({1: p1, 2: p2})
    doc.pages[1] = replace(doc.pages[1], footnote_rule_top=118.7)
    body, apps = _split(doc)
    assert not any(e.page == 2 for e in body.elements)
    assert apps[0]["text"] == "Arbitration Act 1996 31 Form and contents of award (1) The award shall be made in writing."


def test_a_solicitors_label_on_the_cover_page_does_not_make_the_next_title_an_appendix():
    p1 = _solicitors(1, 700) + _body(1, 100, 1) + _body(1, 140, 2)
    p2 = [word("Schedule 2", 113, 72, width=70, page=2, bold=True)] + _body(2, 100, 3)
    doc = make_doc({1: p1, 2: p2})
    body, apps = _split(doc)
    assert body is doc and apps == []


def test_a_title_on_page_one_is_never_an_appendix():
    doc = make_doc({1: [word("Schedule 1", 113, 72, width=70, bold=True)]})
    assert _split(doc)[1] == []


def test_paragraphs_that_jump_instead_of_continuing_mean_the_title_is_an_appendix():
    p1 = _body(1, 100, 1) + _body(1, 140, 2)
    p2 = [word("APPENDIX", 270, 72, width=70, page=2, bold=True)] + _body(2, 100, 5)
    body, apps = _split(make_doc({1: p1, 2: p2}))
    assert apps[0]["numbered"] is False
    assert not any(e.page == 2 for e in body.elements)


def test_a_quoted_number_that_is_larger_but_does_not_continue_is_left_out_of_the_entry():
    p1 = _body(1, 100, 85)
    p2 = _body(2, 100, 86) + _solicitors(2, 400)
    p3 = [word("Appendix", 290, 72, width=60, page=3, bold=True)] + _body(3, 100, 87) + [
        word("[100]", 113, 140, width=24, page=3), word("quoted text", 150, 140, width=80, page=3)] + _body(3, 180, 88)
    _, apps = _split(make_doc({1: p1, 2: p2, 3: p3}))
    assert apps[0]["paragraphs"] == ["87", "88"]


def test_a_line_just_above_the_rule_is_appendix_text_not_footnote_apparatus():
    p1 = _body(1, 100, 1) + _solicitors(1, 400)
    p2 = [word("Appendix A: Photographs", 113, 72, width=200, page=2, bold=True),
          word("121", 330, 70, size=MARKER, superscript=True, width=10, page=2),
          word("Photograph 1", 113, 100, width=90, page=2),
          word("A caption just above the rule.", 113, 685, width=200, page=2),
          word("121", 113, 700, size=APPARATUS, width=12, page=2)]
    doc = make_doc({1: p1, 2: p2})
    doc.pages[1] = replace(doc.pages[1], footnote_rule_top=690.0)
    body, apps = _split(doc)
    assert apps[0]["text"] == "Photograph 1 A caption just above the rule."
