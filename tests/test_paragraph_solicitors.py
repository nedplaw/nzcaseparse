from nzcaseparse.paragraphs.records import MemberLine, Paragraph
from nzcaseparse.paragraphs.solicitors import split_paragraph_solicitors
from tests.factories import word

PITCH = 12.0


def _paragraph(*lines):
    """Each line is (text, top) or (text, top, page); lines sit one pitch (12pt) apart unless given otherwise."""
    paragraph = Paragraph(number="1", pages=[], boxes=[], text="")
    for line in lines:
        text, top = line[0], line[1]
        page = line[2] if len(line) > 2 else 1
        paragraph.members.append(MemberLine(page=page, text=text, bbox=(100.0, top, 400.0, top + PITCH), char_start=0,
                                            size=12.0, elements=[word(text, 100.0, top, width=300.0)]))
    return paragraph


def _texts(paragraph):
    return [member.text for member in paragraph.members]


def test_a_paragraph_with_no_label_is_untouched():
    paragraph = _paragraph(("The appeal is dismissed.", 100.0), ("Costs follow.", 112.0))
    assert split_paragraph_solicitors(paragraph) == []
    assert _texts(paragraph) == ["The appeal is dismissed.", "Costs follow."]


def test_a_label_line_and_the_firm_lines_under_it_are_removed_and_read():
    paragraph = _paragraph(("The appeal is dismissed.", 100.0), ("Solicitors:", 140.0),
                           ("Smith & Co, Auckland for Appellant", 152.0), ("Crown Law, Wellington for Respondent", 164.0))
    records = split_paragraph_solicitors(paragraph)
    assert _texts(paragraph) == ["The appeal is dismissed."]
    assert [(r["firm or name"], r["for"]) for r in records] == [("Smith & Co, Auckland", "Appellant"),
                                                                ("Crown Law, Wellington", "Respondent")]
    assert records[0]["_page"] == 1 and records[0]["_boxes"] == [(100.0, 152.0, 400.0, 164.0)]


def test_a_label_with_its_firm_on_the_same_line_gives_a_record():
    paragraph = _paragraph(("Order made.", 100.0), ("Solicitors: Crown Law, Wellington for Respondent", 140.0))
    records = split_paragraph_solicitors(paragraph)
    assert [(r["firm or name"], r["for"]) for r in records] == [("Crown Law, Wellington", "Respondent")]
    assert _texts(paragraph) == ["Order made."]


def test_the_party_before_the_colon_shape_gives_firm_and_party():
    paragraph = _paragraph(("Order made.", 100.0), ("Solicitors for Mrs Clayton: Anderson Creagh Lai (Auckland).", 140.0),
                           ("Solicitors for Mr Clayton: Tompkins Wake (Hamilton).", 152.0))
    records = split_paragraph_solicitors(paragraph)
    assert [(r["firm or name"], r["for"]) for r in records] == [
        ("Anderson Creagh Lai (Auckland)", "Mrs Clayton"), ("Tompkins Wake (Hamilton)", "Mr Clayton")]
    assert records[0]["_boxes"] == [(100.0, 140.0, 400.0, 152.0)]


def test_a_party_before_the_colon_with_no_party_name_gives_no_party():
    paragraph = _paragraph(("Solicitors for  : Firm A", 100.0))
    assert split_paragraph_solicitors(paragraph) == [{"firm or name": "Firm A", "for": None, "_page": 1,
                                                       "_boxes": [(100.0, 100.0, 400.0, 112.0)]}]


def test_a_label_in_the_middle_of_a_line_cuts_that_line_there():
    paragraph = _paragraph(("Costs are awarded. Solicitors: Firm A for Appellant", 100.0))
    records = split_paragraph_solicitors(paragraph)
    assert _texts(paragraph) == ["Costs are awarded."]
    assert paragraph.members[0].elements == []
    assert [(r["firm or name"], r["for"]) for r in records] == [("Firm A", "Appellant")]


def test_the_tail_of_a_cut_line_keeps_the_lines_box_and_page():
    paragraph = _paragraph(("Costs are awarded. Solicitors: Firm A for Appellant", 100.0, 3))
    records = split_paragraph_solicitors(paragraph)
    assert records[0]["_page"] == 3 and records[0]["_boxes"] == [(100.0, 100.0, 400.0, 112.0)]


def test_a_lower_case_label_inside_a_sentence_is_prose():
    paragraph = _paragraph(("He wrote to the solicitors for Property Ventures:", 100.0), ("a quoted letter.", 112.0))
    assert split_paragraph_solicitors(paragraph) == []
    assert len(paragraph.members) == 2


def test_a_lower_case_label_that_opens_its_line_counts():
    paragraph = _paragraph(("Order made.", 100.0), ("solicitors: Firm A for Appellant", 140.0))
    assert len(split_paragraph_solicitors(paragraph)) == 1


def test_the_singular_label_counts_only_with_a_capital_after_text():
    paragraph = _paragraph(("Order made. Solicitor: Firm A", 100.0))
    assert [r["firm or name"] for r in split_paragraph_solicitors(paragraph)] == ["Firm A"]
    prose = _paragraph(("He asked the solicitor: why not", 100.0))
    assert split_paragraph_solicitors(prose) == []


def test_the_singular_party_form_is_not_a_label():
    paragraph = _paragraph(("the solicitor for Dysart as follows: Hello", 100.0))
    assert split_paragraph_solicitors(paragraph) == []
    paragraph = _paragraph(("Order. Solicitor for Dysart: Firm", 100.0))
    assert split_paragraph_solicitors(paragraph) == []


def test_a_colon_less_label_is_a_label_only_as_a_whole_line():
    paragraph = _paragraph(("Order made.", 100.0), ("Solicitors", 140.0), ("Firm A for Appellant", 152.0))
    assert [r["firm or name"] for r in split_paragraph_solicitors(paragraph)] == ["Firm A"]
    prose = _paragraph(("The solicitors acted well.", 100.0))
    assert split_paragraph_solicitors(prose) == []
    inline = _paragraph(("Solicitors acted", 100.0))
    assert split_paragraph_solicitors(inline) == [] and _texts(inline) == ["Solicitors acted"]


def test_the_first_matching_line_is_the_label():
    paragraph = _paragraph(("Solicitors:", 100.0), ("Firm A for X", 112.0), ("Solicitors for Y: Firm B", 124.0))
    records = split_paragraph_solicitors(paragraph)
    assert paragraph.members == []
    assert [(r["firm or name"], r["for"]) for r in records] == [("Firm A", "X"), ("Firm B", "Y")]


def test_a_gap_below_a_firm_line_ends_the_block_and_what_follows_is_dropped():
    paragraph = _paragraph(("Solicitors:", 100.0), ("Firm A for X", 112.0), ("Appendix: Glossary", 190.0),
                           ("API  application programming", 202.0))
    records = split_paragraph_solicitors(paragraph)
    assert [r["firm or name"] for r in records] == ["Firm A"]
    assert paragraph.members == []


def test_a_gap_of_under_two_pitches_does_not_end_the_block():
    paragraph = _paragraph(("Solicitors:", 100.0), ("Firm A for X", 112.0), ("Firm B for Y", 142.0))
    assert [r["firm or name"] for r in split_paragraph_solicitors(paragraph)] == ["Firm A", "Firm B"]


def test_a_gap_just_over_the_ratio_ends_the_block():
    paragraph = _paragraph(("Solicitors:", 100.0), ("Firm A for X", 112.0), ("Firm B for Y", 124.0 + 21.7))
    assert [r["firm or name"] for r in split_paragraph_solicitors(paragraph)] == ["Firm A"]


def test_a_page_break_never_ends_the_block():
    paragraph = _paragraph(("Solicitors:", 100.0), ("Firm A for X", 112.0), ("Firm B for Y", 300.0, 2))
    assert [r["firm or name"] for r in split_paragraph_solicitors(paragraph)] == ["Firm A", "Firm B"]


def test_a_line_with_no_height_cannot_end_the_block():
    paragraph = _paragraph(("Solicitors:", 100.0), ("Firm A for X", 112.0), ("Firm B for Y", 400.0))
    paragraph.members[1].bbox = (100.0, 112.0, 400.0, 112.0)
    assert len(split_paragraph_solicitors(paragraph)) == 2


def test_a_trailer_stop_label_closes_the_firms_and_drops_the_rest():
    paragraph = _paragraph(("Solicitors:", 100.0), ("Firm A for X", 112.0), ("Counsel:", 124.0), ("Ms Jones", 136.0))
    records = split_paragraph_solicitors(paragraph)
    assert [r["firm or name"] for r in records] == ["Firm A"]


def test_each_stop_label_form_closes_the_firms():
    for stop in ("To: someone", "Copy for: X", "Copy to counsel: Y", "Copy"):
        paragraph = _paragraph(("Solicitors:", 100.0), ("Firm A for X", 112.0), (stop, 124.0), ("Ms Jones", 136.0))
        assert [r["firm or name"] for r in split_paragraph_solicitors(paragraph)] == ["Firm A"], stop


def test_a_second_label_starts_a_second_block():
    paragraph = _paragraph(("Solicitors:", 100.0), ("Firm A for X", 112.0), ("Solicitors:", 124.0), ("Firm B for Y", 136.0))
    assert [r["firm or name"] for r in split_paragraph_solicitors(paragraph)] == ["Firm A", "Firm B"]


def test_copy_to_recipients_are_records_of_their_own_kind():
    paragraph = _paragraph(("Solicitors:", 100.0), ("Firm A for X", 112.0), ("Copy to:", 124.0), ("Ms Jones", 136.0),
                           ("Mr Smith", 148.0))
    records = split_paragraph_solicitors(paragraph)
    assert [(r["firm or name"], r.get("kind")) for r in records] == [("Firm A", None), ("Ms Jones", "copy_to"),
                                                                    ("Mr Smith", "copy_to")]


def test_a_copy_to_with_text_on_its_own_line_gives_that_text_a_record():
    paragraph = _paragraph(("Solicitors:", 100.0), ("Firm A for X", 112.0), ("Copy to: Ms Jones", 124.0), ("Mr Smith", 136.0))
    records = split_paragraph_solicitors(paragraph)
    assert [(r["firm or name"], r.get("kind")) for r in records][1:] == [("Ms Jones", "copy_to"), ("Mr Smith", "copy_to")]


def test_a_copy_to_run_ends_at_the_next_label():
    paragraph = _paragraph(("Solicitors:", 100.0), ("Copy to:", 112.0), ("Ms Jones", 124.0), ("Solicitors:", 136.0),
                           ("Firm B for Y", 148.0))
    records = split_paragraph_solicitors(paragraph)
    assert [(r["firm or name"], r.get("kind")) for r in records] == [("Ms Jones", "copy_to"), ("Firm B", None)]


def test_a_trailing_line_that_is_not_a_firm_label_is_dropped_without_a_record():
    paragraph = _paragraph(("Solicitors:", 100.0), ("Firm A for X", 112.0), ("Solicitors for Y: Firm B", 124.0),
                           ("Reported by: R Brown", 136.0))
    records = split_paragraph_solicitors(paragraph)
    assert [r["firm or name"] for r in records] == ["Firm A", "Firm B"]


def test_text_before_a_firm_line_that_is_not_a_label_is_dropped():
    paragraph = _paragraph(("Solicitors for Y: Firm B", 100.0), ("Reported by: R Brown", 112.0))
    assert [r["firm or name"] for r in split_paragraph_solicitors(paragraph)] == ["Firm B"]


def test_the_trailing_full_stop_of_a_party_before_colon_firm_is_dropped():
    paragraph = _paragraph(("Solicitors for Y: Firm B Ltd...", 100.0))
    assert split_paragraph_solicitors(paragraph)[0]["firm or name"] == "Firm B Ltd"


def test_without_a_page_width_every_printed_line_is_a_record():
    paragraph = _paragraph(("Solicitors:", 100.0), ("Smith & Co, Auckland and", 112.0), ("Jones for Appellant", 124.0))
    assert len(split_paragraph_solicitors(paragraph)) == 2


def test_with_a_page_width_a_wrapped_firm_line_is_one_record_with_a_box_per_line():
    paragraph = _paragraph(("Solicitors:", 100.0), ("Smith & Co, Auckland and", 112.0), ("Jones for Appellant", 124.0))
    records = split_paragraph_solicitors(paragraph, 595.2)
    assert [(r["firm or name"], r["for"]) for r in records] == [("Smith & Co, Auckland and Jones", "Appellant")]
    assert len(records[0]["_boxes"]) == 2


def test_the_kept_members_are_the_lines_before_the_label():
    paragraph = _paragraph(("one", 100.0), ("two", 112.0), ("Solicitors:", 160.0), ("Firm A for X", 172.0))
    split_paragraph_solicitors(paragraph)
    assert _texts(paragraph) == ["one", "two"]


def test_a_cut_line_stays_in_the_paragraph_and_the_lines_after_it_go():
    paragraph = _paragraph(("one", 100.0), ("Costs. Solicitors: Firm A for X", 112.0), ("Firm B for Y", 124.0))
    records = split_paragraph_solicitors(paragraph)
    assert _texts(paragraph) == ["one", "Costs."]
    assert [r["firm or name"] for r in records] == ["Firm A", "Firm B"]


def test_a_lower_case_party_before_the_colon_label_opening_its_line_is_read():
    paragraph = _paragraph(("solicitors for Y: Firm B", 100.0))
    assert [(r["firm or name"], r["for"]) for r in split_paragraph_solicitors(paragraph)] == [("Firm B", "Y")]


def test_a_lower_case_singular_label_is_not_a_label_even_opening_its_line():
    for text in ("solicitor: Firm", "solicitor"):
        paragraph = _paragraph((text, 100.0))
        assert split_paragraph_solicitors(paragraph) == [] and _texts(paragraph) == [text], text


def test_a_big_gap_between_the_label_and_the_first_firm_ends_the_block_there():
    paragraph = _paragraph(("Solicitors:", 100.0), ("Appendix heading", 200.0))
    assert split_paragraph_solicitors(paragraph) == []
    assert paragraph.members == []


def test_a_line_that_is_no_label_is_skipped_and_the_next_line_still_read():
    paragraph = _paragraph(("Solicitors for Y: Firm B", 100.0), ("Reported by: R Brown", 112.0),
                           ("Solicitors for Z: Firm C", 124.0))
    assert [r["firm or name"] for r in split_paragraph_solicitors(paragraph)] == ["Firm B", "Firm C"]


def test_nothing_after_a_stop_label_is_read_even_a_party_before_the_colon_line():
    paragraph = _paragraph(("Solicitors:", 100.0), ("Firm A for X", 112.0), ("Counsel: Ms Jones", 124.0),
                           ("Solicitors for Z: Firm C", 136.0))
    assert [r["firm or name"] for r in split_paragraph_solicitors(paragraph)] == ["Firm A"]


def test_a_second_copy_to_label_ends_the_first_run_and_is_not_a_recipient():
    paragraph = _paragraph(("Solicitors:", 90.0), ("Copy to:", 100.0), ("Ms Jones", 112.0), ("Copy to: Mr Smith", 124.0))
    assert [r["firm or name"] for r in split_paragraph_solicitors(paragraph)] == ["Ms Jones", "Mr Smith"]


def test_a_wrapped_firm_line_joins_without_doubling_spaces():
    paragraph = _paragraph(("Solicitors:", 100.0), ("Smith & Co, Auckland and ", 112.0), ("Jones for Appellant", 124.0))
    records = split_paragraph_solicitors(paragraph, 595.2)
    assert records[0]["firm or name"] == "Smith & Co, Auckland and Jones"
