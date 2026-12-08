"""The front matter in `nzcaseparse.markdown`: title, banners, tables, order banner and contents."""

from nzcaseparse.markdown import render_markdown
from tests.markdown_helpers import _doc, _runs, _order_doc


# ── front matter: title & citation ──────────────────────────────────────

def test_title_built_from_parties():
    doc = _doc(metadata={"parties": [
        {"name": "SIEMER", "role": "Applicant"},
        {"name": "ATTORNEY-GENERAL", "role": "Respondent"},
    ]})
    md = render_markdown(doc)
    assert md.startswith("# Siemer v Attorney-General")


def test_citation_line_includes_neutral_citation_and_file_number():
    doc = _doc(metadata={
        "neutral_citation": "[2023] NZCA 62",
        "file_number": ["CA154/2021"],
    })
    md = render_markdown(doc)
    assert "[2023] NZCA 62" in md
    assert "CA154/2021" in md


def test_suppression_banner_included():
    doc = _doc(metadata={"suppression_banner": "Publication of names is prohibited."})
    md = render_markdown(doc)
    assert "Publication of names is prohibited." in md


def test_order_banner_rendered_with_italics():
    banner_text = "The appeal in Smith v Jones is dismissed."
    start = banner_text.index("Smith v Jones")
    end = start + len("Smith v Jones")
    doc = _doc(metadata={
        "order_banner": banner_text,
        "provenance": {
            "order_banner": {"italic_runs": [
                {"start": start, "end": end, "text": "Smith v Jones", "boxes": []}
            ]},
        },
    })
    md = render_markdown(doc)
    assert "*Smith v Jones*" in md


def test_table_of_contents_rendered():
    doc = _doc(metadata={"table_of_contents": [
        {"heading": "Introduction", "paragraph": "1"},
        {"heading": "Result", "paragraph": "10"},
    ]})
    md = render_markdown(doc)
    assert "Introduction" in md
    assert "Result" in md


def test_other_labels_rendered():
    doc = _doc(metadata={"other_labels": [
        {"label": "Judgment (No 1)", "value": "issued 1 Jan 2024"},
    ]})
    md = render_markdown(doc)
    assert "Judgment (No 1)" in md
    assert "issued 1 Jan 2024" in md


def test_judgment_type_not_rendered():
    """`judgment_type` is nzcaseparse's own internal classification ("court" vs
    "individual"), never printed on the PDF itself -- excluded on the same
    principle as running_header/footer."""
    doc = _doc(metadata={"judgment_type": "individual"})
    md = render_markdown(doc)
    assert "individual" not in md


# ── front matter: parties table ─────────────────────────────────────────

def test_two_party_case_renders_between_and_table():
    doc = _doc(metadata={"parties": [
        {"name": "VINCENT ROSS SIEMER", "role": "Applicant"},
        {"name": "ATTORNEY-GENERAL", "role": "Respondent"},
    ]})
    md = render_markdown(doc)
    assert "| **BETWEEN** | VINCENT ROSS SIEMER | Applicant |" in md
    assert "| **AND** | ATTORNEY-GENERAL | Respondent |" in md


def test_single_party_re_shape_gets_no_table():
    """A "Re"/"IN THE MATTER OF" application has no adversarial AND side --
    nothing to tabulate, and the title already carries the name."""
    doc = _doc(metadata={"parties": [{"name": "SANDY ZHUJUN DAI", "role": "Applicant"}]})
    md = render_markdown(doc)
    assert "|---|---|---|" not in md


def test_consolidated_appeal_gets_one_table_per_block_with_own_file_number():
    doc = _doc(metadata={
        "file_number": ["SC 13/2023", "SC 14/2023"],
        "party_blocks": [
            {"file_number": ["SC 13/2023"], "parties": [
                {"name": "M (SC 13/2023)", "role": "Appellant"},
                {"name": "THE KING", "role": "Respondent"},
            ]},
            {"file_number": ["SC 14/2023"], "parties": [
                {"name": "LUCA FAIRGRAY", "role": "Appellant"},
                {"name": "THE KING", "role": "Respondent"},
            ]},
        ],
    })
    md = render_markdown(doc)
    assert md.count("| **BETWEEN** |") == 2
    first_row = md.index("| **BETWEEN** | M (SC 13/2023) |")
    second_row = md.index("| **BETWEEN** | LUCA FAIRGRAY |")
    assert first_row < second_row
    assert first_row < md.rindex("SC 14/2023") < second_row


def test_single_block_party_table_does_not_repeat_file_number():
    """A single-block document's file number is already shown on the
    citation line right above -- the block-level file-number line is only
    needed to disambiguate a consolidated appeal's separate blocks."""
    doc = _doc(metadata={
        "file_number": ["SC UR 46/2023"],
        "party_blocks": [{"file_number": ["SC UR 46/2023"], "parties": [
            {"name": "VINCENT ROSS SIEMER", "role": "Applicant"},
            {"name": "ATTORNEY-GENERAL", "role": "Respondent"},
        ]}],
    })
    md = render_markdown(doc)
    assert md.count("SC UR 46/2023") == 1


# ── front matter / end matter ordering ──────────────────────────────────

def test_front_matter_order_matches_pdf_court_citation_parties_labels_heading_order():
    doc = _doc(metadata={
        "court": "IN THE SUPREME COURT OF NEW ZEALAND",
        "neutral_citation": "[2024] NZSC 1",
        "parties": [
            {"name": "SIEMER", "role": "Applicant"},
            {"name": "ATTORNEY-GENERAL", "role": "Respondent"},
        ],
        "hearing_date": "1 January 2024",
        "counsel": ["Applicant in person"],
        "judgment_date": "30 January 2024",
        "disposition_heading": "JUDGMENT OF KÓS J",
        "given_by": "KÓS J",
        "order_banner": "The application is dismissed.",
    })
    md = render_markdown(doc)
    assert (
        md.index("IN THE SUPREME COURT")
        < md.index("[2024] NZSC 1")
        < md.index("**BETWEEN**")
        < md.index("**Hearing:**")
        < md.index("**Counsel:**")
        < md.index("**Judgment:**")
        < md.index("JUDGMENT OF KÓS J")
        < md.index("The application is dismissed.")
    )


def test_intituling_has_no_html_alignment_and_renders_as_tables():
    """The court/citation block used to render as `<p align="...">` -- real
    Markdown has no alignment of its own and it's not needed here; each
    block is now its own single-column table instead."""
    doc = _doc(metadata={
        "court": "IN THE SUPREME COURT OF NEW ZEALAND",
        "court_reo": "I TE KŌTI MANA NUI",
        "file_number": ["SC CIV 26/2004"],
        "neutral_citation": "[2005] NZSC 14",
    })
    md = render_markdown(doc)
    assert "<p align" not in md
    assert "| |\n|---|\n| IN THE SUPREME COURT OF NEW ZEALAND |\n| I TE KŌTI MANA NUI |" in md
    assert "| |\n|---|\n| SC CIV 26/2004 |\n| [2005] NZSC 14 |" in md


def test_consolidated_appeal_later_block_file_number_renders_as_a_table():
    doc = _doc(metadata={
        "file_number": ["SC 13/2023", "SC 14/2023"],
        "party_blocks": [
            {"file_number": ["SC 13/2023"], "parties": [
                {"name": "M", "role": "Appellant"}, {"name": "THE KING", "role": "Respondent"},
            ]},
            {"file_number": ["SC 14/2023"], "parties": [
                {"name": "LUCA FAIRGRAY", "role": "Appellant"}, {"name": "THE KING", "role": "Respondent"},
            ]},
        ],
    })
    md = render_markdown(doc)
    assert "| |\n|---|\n| SC 14/2023 |" in md


def test_labels_render_as_a_table_not_one_soft_wrapped_paragraph():
    """Coram/Counsel/Hearing/Judgment etc. used to sit as consecutive plain
    lines, which CommonMark renders as ONE paragraph (a soft break is just a
    space); a `<br>`-joined block fixed that but still read as one cramped
    line. A two-column table gives each label its own row, matching how
    they print on the real page, one per line."""
    doc = _doc(metadata={
        "hearing_date": "5 April 2005",
        "coram": ["Gault J", "Keith J"],
        "counsel": ["M J Macfarlane for Appellant"],
        "judgment_date": "5 April 2005",
    })
    md = render_markdown(doc)
    assert "| | |" in md
    assert "|---|---|" in md
    assert "| **Hearing:** | 5 April 2005 |" in md
    assert "| **Coram:** | Gault J and Keith J |" in md
    assert "| **Counsel:** | M J Macfarlane for Appellant |" in md
    assert "| **Judgment:** | 5 April 2005 |" in md


def test_other_labels_appear_as_table_rows_too():
    doc = _doc(metadata={"other_labels": [
        {"label": "Judgment (No 1)", "value": "issued 1 Jan 2024"},
    ]})
    md = render_markdown(doc)
    assert "| **Judgment (No 1):** | issued 1 Jan 2024 |" in md


def test_order_banner_splits_bare_lettered_items_onto_separate_paragraphs():
    banner = (
        "As announced at the hearing, A The Court rules that it has jurisdiction. "
        "B Leave is granted to appeal on the issue. "
        "C The appellant is entitled to costs."
    )
    md = render_markdown(_order_doc(banner))
    assert "**As announced at the hearing, A The Court rules that it has jurisdiction.**" in md
    assert "**B Leave is granted to appeal on the issue.**" in md
    assert "**C The appellant is entitled to costs.**" in md


def test_order_banner_splits_period_style_lettered_items():
    banner = "A. The application for leave to appeal is dismissed. B. The stay order is set aside."
    md = render_markdown(_order_doc(banner))
    assert "**A. The application for leave to appeal is dismissed.**" in md
    assert "**B. The stay order is set aside.**" in md


def test_order_banner_without_lettered_items_stays_one_block():
    md = render_markdown(_order_doc("The application is dismissed."))
    assert "**The application is dismissed.**" in md


def test_order_banner_split_does_not_fire_on_an_ordinary_capitalised_word():
    """A capital letter that's part of an ordinary word (not a lone,
    single-letter token) must never trigger a split -- an ordinary sentence
    starting with a capitalised word after a full stop, where that word
    isn't a single letter, must stay one block."""
    banner = "The claim is dismissed. Costs are reserved."
    md = render_markdown(_order_doc(banner))
    assert f"**{banner}**" in md


def test_order_banner_bold_run_rendered():
    banner = "The appeal is DISMISSED."
    doc = _doc(metadata={
        "order_banner": banner,
        "provenance": {"order_banner": {"bold_runs": _runs(banner, "DISMISSED")}},
    })
    assert "The appeal is **DISMISSED**." in render_markdown(doc)


def test_table_of_contents_entry_runs_rendered():
    heading = "The Erceg test"
    doc = _doc(metadata={"table_of_contents": [{
        "heading": heading, "paragraph": "12",
        "italic_runs": _runs(heading, "Erceg"), "bold_runs": _runs(heading, heading),
    }]})
    assert "- **The *Erceg* test** [12]" in render_markdown(doc)


# ── HC / CA front-page fields that used to be dropped, and the unplaced-text net ──

def test_registry_reo_sits_with_the_court_block():
    doc = _doc(metadata={"court": "IN THE HIGH COURT OF NEW ZEALAND", "registry": "HAMILTON REGISTRY",
                         "court_reo": "I TE KŌTI MATUA O AOTEAROA", "registry_reo": "KIRIKIRIROA ROHE"})
    md = render_markdown(doc)
    assert "| KIRIKIRIROA ROHE |" in md
    assert md.index("HAMILTON REGISTRY") < md.index("KIRIKIRIROA ROHE")


def test_intituling_heading_clauses_follow_the_parties():
    doc = _doc(metadata={"intituling_heading": [
        {"label": "UNDER", "text": "The Companies Act 1993"},
        {"label": "IN THE MATTER OF", "text": "the liquidation of Aksinya Enterprises Limited"}]})
    md = render_markdown(doc)
    assert "**UNDER** The Companies Act 1993" in md
    assert "**IN THE MATTER OF** the liquidation of Aksinya Enterprises Limited" in md


def test_a_note_that_it_was_decided_on_the_papers_is_printed_where_the_page_had_it():
    under_hearing = _doc(metadata={"judgment_date": "15 August 2017", "on_the_papers": True,
                                   "provenance": {"on_the_papers": {"raw": "Hearing: On the papers"}}})
    assert "| **Hearing:** | On the papers |" in render_markdown(under_hearing)
    with_date = _doc(metadata={"judgment_date": "31 July 2020", "judgment_time": "9.00 am", "on_the_papers": True,
                               "provenance": {"on_the_papers": {"raw": "Judgment: (On the papers) 31 July 2020"}}})
    assert "| **Judgment:** | (On the papers) 31 July 2020 at 9.00 am |" in render_markdown(with_date)


def test_judgment_time_follows_the_judgment_date():
    doc = _doc(metadata={"judgment_date": "4 February 2025", "judgment_time": "11.30 am"})
    md = render_markdown(doc)
    assert "4 February 2025" in md and "11.30 am" in md


def test_file_number_falls_back_when_first_party_block_has_none():
    doc = _doc(metadata={"file_number": ["CA217/2023"],
                         "party_blocks": [{"parties": [{"name": "A", "role": "x"}, {"name": "B", "role": "y"}]}]})
    assert "CA217/2023" in render_markdown(doc)


# ── exact lines: the unplaced-text net would otherwise hide a dropped field ──

_PAIR = [{"name": "A", "role": "Appellant"}, {"name": "B", "role": "Respondent"}]


def _label_names(md):
    return [line.split(":**")[0].removeprefix("| **") for line in md.splitlines() if line.startswith("| **")]


def test_party_without_a_name_is_left_out_of_the_title():
    doc = _doc(metadata={"parties": [{"role": "X"}, {"name": "A", "role": "Y"}]})
    assert "# A\n" in render_markdown(doc)


def test_title_falls_back_to_the_party_blocks():
    doc = _doc(metadata={"party_blocks": [{"parties": _PAIR}]})
    assert "# A v B\n" in render_markdown(doc)


def test_title_with_no_parties_is_judgment():
    assert render_markdown(_doc()).startswith("# Judgment\n")


def test_suppression_notices_are_each_printed_once():
    doc = _doc(metadata={"suppression_banner": "First notice.",
                         "suppression_banners": [{"text": "First notice."}, {"text": "Second notice."}, "Third notice."]})
    md = render_markdown(doc)
    for text in ("First notice.", "Second notice.", "Third notice."):
        assert md.count(f"**SUPPRESSION ORDER:** {text}") == 1


def test_intituling_clause_with_no_text_is_left_out_and_one_with_no_label_is_plain():
    doc = _doc(metadata={"intituling_heading": [
        {"label": "UNDER", "text": "the Act"}, {"label": "IN THE MATTER OF", "text": ""}, {"text": "bare clause"}]})
    md = render_markdown(doc)
    assert "\n**UNDER** the Act\n" in md
    assert "**IN THE MATTER OF**" not in md
    assert "\nbare clause\n" in md


def test_headings_and_notices_of_the_front_matter_are_exact():
    doc = _doc(metadata={
        "disposition_heading": "JUDGMENT OF THE COURT", "given_by": "Elias CJ",
        "order_banner": "Leave is granted.", "table_of_contents": [{"heading": "Intro", "paragraph": "1"}],
    })
    lines = render_markdown(doc).splitlines()
    for line in ("**JUDGMENT OF THE COURT**", "## Table of Contents", "- Intro [1]"):
        assert line in lines


def test_first_party_block_without_its_own_file_number_uses_the_documents():
    doc = _doc(metadata={"file_number": ["SC 1/2020"], "party_blocks": [{"parties": _PAIR}]})
    assert "| SC 1/2020 |" in render_markdown(doc)


def test_first_party_block_file_number_replaces_the_documents_in_the_court_block():
    doc = _doc(metadata={"file_number": ["SC 1/2020", "SC 2/2020"], "party_blocks": [
        {"file_number": ["SC 1/2020"], "parties": _PAIR},
        {"file_number": ["SC 2/2020"], "parties": _PAIR}]})
    first_table = render_markdown(doc).split("| | Party | Role |")[0]
    assert "| SC 1/2020 |" in first_table
    assert "SC 2/2020" not in first_table


def test_party_names_and_roles_are_escaped():
    doc = _doc(metadata={"parties": [{"name": "A*B", "role": "X*"}, {"name": "C", "role": "Y"}]})
    assert "| **BETWEEN** | A\\*B | X\\* |" in render_markdown(doc)


def test_labels_without_positions_run_hearing_coram_counsel_judgment_then_other_labels():
    doc = _doc(metadata={
        "hearing_date": "1 May 2024", "coram": ["Elias CJ"], "counsel": ["A for B"],
        "judgment_date": "2 June 2024", "other_labels": [{"label": "Reissued", "value": "3 June 2024"}]})
    assert _label_names(render_markdown(doc)) == ["Hearing", "Coram", "Counsel", "Judgment", "Reissued"]


def test_labels_are_ordered_by_page_then_position_on_the_page():
    def at(page, top):
        return {"page": page, "bbox": [0, top, 1, top + 10]}
    doc = _doc(metadata={
        "hearing_date": "1 May 2024", "coram": ["Elias CJ"], "counsel": ["A for B"], "judgment_date": "2 June 2024",
        "provenance": {"hearing_date": at(1, 100), "coram": at(1, 200), "judgment_date": at(1, 300), "counsel": at(2, 5)},
        "other_labels": [{"label": "Further submissions", "value": "x", **at(1, 150)}]})
    assert _label_names(render_markdown(doc)) == ["Hearing", "Further submissions", "Coram", "Judgment", "Counsel"]


def test_judgment_row_carries_the_time():
    doc = _doc(metadata={"judgment_date": "10 June 2024", "judgment_time": "3.00 pm"})
    assert "| **Judgment:** | 10 June 2024 at 3.00 pm |" in render_markdown(doc)


def test_other_label_with_no_value_gets_no_row():
    doc = _doc(metadata={"other_labels": [{"label": "Reissued", "value": ""}]})
    assert "| **Reissued:**" not in render_markdown(doc)


def test_each_lettered_order_keeps_its_own_italic_run():
    banner = "A. Leave is granted. B. Costs follow Smith v Jones."
    doc = _doc(metadata={"order_banner": banner,
                         "provenance": {"order_banner": {"italic_runs": _runs(banner, "Smith v Jones")}}})
    assert "B. Costs follow *Smith v Jones*." in render_markdown(doc).splitlines()


def test_a_bare_capital_before_another_capital_is_not_an_order_letter():
    doc = _doc(metadata={"order_banner": "Leave is refused. A NZ company pays costs."})
    assert "Leave is refused. A NZ company pays costs." in render_markdown(doc).splitlines()


def test_order_letter_breaks_come_back_in_text_order():
    from nzcaseparse.markdown.order_banner import order_banner_breaks
    text = "Order. A. One. B. Two. C. Three. D. Four. E. Five."
    breaks = order_banner_breaks(text)
    assert breaks == sorted(breaks) and len(breaks) == 5
    assert order_banner_breaks("A. Leave is granted.") == []
