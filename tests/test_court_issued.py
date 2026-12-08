from nzcaseparse.layout import Line
from nzcaseparse.metadata.court_issued import parse_court_issued
from tests.factories import word

COURT = "IN THE SUPREME COURT OF NEW ZEALAND"
TE_REO = "I TE KŌTI MANA NUI O AOTEAROA"


def _line(text, top, bold=False, page=1, x0=113.0):
    return Line(page=page, elements=[word(text, x0, top, bold=bold, width=len(text) * 6, page=page)])


def _court(lines):
    return parse_court_issued(lines)


# -- court ------------------------------------------------------------------

def test_the_court_is_the_court_line_with_its_box():
    line = _line(COURT, 80, bold=True)
    field = _court([_line("Some banner", 50), line]).fields["court"]
    assert field.value == COURT
    assert (field.page, field.bbox) == (1, line.bbox)


def test_the_first_court_line_wins():
    md = _court([_line(COURT, 80), _line("IN THE COURT OF APPEAL OF NEW ZEALAND", 100)])
    assert md.fields["court"].value == COURT


def test_a_lower_court_line_is_a_court():
    md = _court([_line("IN THE DISTRICT COURT", 80, bold=True), _line("AT ROTORUA", 95, bold=True)])
    assert md.fields["court"].value == "IN THE DISTRICT COURT"


def test_with_no_court_line_the_court_and_its_te_reo_name_are_unverified():
    md = _court([_line("Some banner", 50), _line(TE_REO, 80, bold=True)])
    assert "court" not in md.fields and "court_reo" not in md.fields
    assert md.unverified[:2] == ["court", "court_reo"]


# -- te reo name of the court -------------------------------------------------

def test_the_te_reo_name_is_the_bold_line_under_the_court():
    te_reo = _line(TE_REO, 100, bold=True)
    field = _court([_line(COURT, 80, bold=True), te_reo]).fields["court_reo"]
    assert field.value == TE_REO
    assert field.bbox == te_reo.bbox


def test_a_line_under_the_court_that_is_not_bold_is_not_the_te_reo_name():
    md = _court([_line(COURT, 80, bold=True), _line("BETWEEN", 100)])
    assert "court_reo" not in md.fields and "court_reo" in md.unverified


def test_a_file_number_under_the_court_is_not_the_te_reo_name():
    for text in ("SC 38/2013", "[2013] NZSC 48", "SC CIV 12/2020", "[NZSC]", "NZSC/NZCA"):
        md = _court([_line(COURT, 80, bold=True), _line(text, 100, bold=True)])
        assert "court_reo" not in md.fields, text


def test_the_te_reo_name_is_only_looked_for_directly_under_the_court():
    md = _court([_line(COURT, 80, bold=True), _line("BETWEEN", 100, bold=True), _line(TE_REO, 120, bold=True)])
    assert md.fields["court_reo"].value == "BETWEEN"


def test_the_high_court_registry_line_is_skipped():
    md = _court([_line("IN THE HIGH COURT OF NEW ZEALAND", 80, bold=True), _line("AUCKLAND REGISTRY", 95, bold=True),
                 _line("TE KŌTI MATUA O AOTEAROA", 110, bold=True)])
    assert md.fields["court_reo"].value == "TE KŌTI MATUA O AOTEAROA"


def test_a_registry_line_alone_is_not_the_te_reo_name():
    md = _court([_line("IN THE HIGH COURT OF NEW ZEALAND", 80, bold=True), _line("AUCKLAND REGISTRY", 95, bold=True),
                 _line("CIV-2020-404-1234", 110, bold=True)])
    assert "court_reo" not in md.fields


def test_the_registry_line_can_wrap_with_a_double_space():
    md = _court([_line("IN THE HIGH COURT OF NEW ZEALAND", 80, bold=True), _line("CHRISTCHURCH  REGISTRY", 95, bold=True),
                 _line("TE KŌTI MATUA O AOTEAROA", 110, bold=True)])
    assert md.fields["court_reo"].value == "TE KŌTI MATUA O AOTEAROA"


def test_a_lower_courts_place_line_is_skipped():
    md = _court([_line("IN THE DISTRICT COURT", 80, bold=True), _line("AT ROTORUA", 95, bold=True),
                 _line("TE KŌTI-Ā-ROHE", 110, bold=True)])
    assert md.fields["court_reo"].value == "TE KŌTI-Ā-ROHE"


def test_a_place_line_with_a_hyphen_or_apostrophe_is_skipped():
    md = _court([_line("IN THE FAMILY COURT", 80, bold=True), _line("AT PORT-A'NAME", 95, bold=True),
                 _line("TE KŌTI WHĀNAU", 110, bold=True)])
    assert md.fields["court_reo"].value == "TE KŌTI WHĀNAU"


def test_the_registry_line_and_then_a_place_line_are_both_skipped():
    md = _court([_line("IN THE HIGH COURT OF NEW ZEALAND", 80, bold=True), _line("AUCKLAND REGISTRY", 95, bold=True),
                 _line("AT AUCKLAND", 110, bold=True), _line("TE KŌTI MATUA O AOTEAROA", 125, bold=True)])
    assert md.fields["court_reo"].value == "TE KŌTI MATUA O AOTEAROA"


# -- file numbers -----------------------------------------------------------

def _numbers(lines):
    return _court(lines).fields["file_number"].value


def test_the_file_number_is_the_number_under_the_court_with_its_box():
    number = _line("SC 38/2013", 100, bold=True)
    field = _court([_line(COURT, 80, bold=True), number]).fields["file_number"]
    assert field.value == ["SC 38/2013"]
    assert (field.page, field.bbox) == (1, number.bbox)


def test_a_consolidated_appeal_has_one_entry_per_number_boxed_over_both_lines():
    first, second = _line("SC 1/2020", 100), _line("SC 2/2020", 115)
    field = _court([_line(COURT, 80), first, second, _line("SC 1/2020", 130)]).fields["file_number"]
    assert field.value == ["SC 1/2020", "SC 2/2020"]
    assert field.bbox[1] == first.bbox[1] and field.bbox[3] == second.bbox[3]


def test_with_no_file_number_the_field_is_unverified():
    md = _court([_line(COURT, 80), _line("BETWEEN", 100)])
    assert "file_number" not in md.fields and "file_number" in md.unverified


def test_a_number_in_the_suppression_banner_above_the_court_is_not_the_documents_own():
    assert _numbers([_line("NOTE: see SC 58/2019", 40), _line(COURT, 80), _line("SC 110/2024", 100)]) == ["SC 110/2024"]


def test_a_number_in_the_counsel_block_is_not_the_documents_own():
    lines = [_line(COURT, 80), _line("SC MA 6/2021", 100), _line("Counsel: A Smith for Appellants in SC 58/2019", 120)]
    assert _numbers(lines) == ["SC MA 6/2021"]


def test_with_no_court_line_the_numbers_are_still_read_from_every_line():
    assert _numbers([_line("SC 38/2013", 100)]) == ["SC 38/2013"]


def test_a_bare_number_beside_the_neutral_citation_is_the_file_number():
    assert _numbers([_line(COURT, 80), _line("90/2008", 100), _line("[2009] NZSC 33", 115)]) == ["90/2008"]


# -- neutral citation -------------------------------------------------------

def _citation(lines):
    return _court(lines).fields["neutral_citation"].value


def test_the_neutral_citation_is_the_citation_under_the_court_with_its_box():
    line = _line("[2013] NZSC 48", 100, bold=True)
    field = _court([_line(COURT, 80, bold=True), line]).fields["neutral_citation"]
    assert field.value == "[2013] NZSC 48"
    assert (field.page, field.bbox) == (1, line.bbox)


def test_with_no_citation_the_field_is_unverified():
    md = _court([_line(COURT, 80), _line("BETWEEN A SMITH", 100)])
    assert "neutral_citation" not in md.fields and "neutral_citation" in md.unverified


def test_a_citation_quoted_in_the_suppression_banner_is_not_the_documents_own():
    lines = [_line("NOTE: see the order at [2012] NZSC 5", 40), _line(COURT, 80), _line("[2013] NZSC 48", 100)]
    assert _citation(lines) == "[2013] NZSC 48"


def test_a_citation_below_a_label_is_not_the_documents_own():
    lines = [_line(COURT, 80), _line("[2006] NZCA 453", 100), _line("Hearing: 12 March 2006", 120),
             _line("Reissued: see [2007] NZCA 171", 140)]
    assert _citation(lines) == "[2006] NZCA 453"


def test_a_citation_that_matches_the_court_wins_over_an_earlier_one():
    lines = [_line(COURT, 80), _line("Quoted [2012] NZCA 5", 100), _line("[2013] NZSC 48", 120)]
    assert _citation(lines) == "[2013] NZSC 48"


def test_a_misprinted_citation_is_repaired():
    assert _citation([_line(COURT, 80), _line("2005 NZSC 63", 100)]) == "[2005] NZSC 63"


def test_with_no_court_line_the_citation_is_still_read():
    assert _citation([_line("[2013] NZSC 48", 100)]) == "[2013] NZSC 48"


# -- registry -----------------------------------------------------------------

def test_the_registry_is_the_registry_line_with_its_box():
    line = _line("AUCKLAND REGISTRY", 100, bold=True)
    field = _court([_line("IN THE HIGH COURT OF NEW ZEALAND", 80, bold=True), line]).fields["registry"]
    assert field.value == "AUCKLAND REGISTRY"
    assert (field.page, field.bbox) == (1, line.bbox)


def test_the_first_registry_line_wins():
    md = _court([_line("DUNEDIN REGISTRY", 100), _line("NAPIER REGISTRY", 120)])
    assert md.fields["registry"].value == "DUNEDIN REGISTRY"


def test_a_registry_line_is_found_even_with_no_court_line():
    md = _court([_line("NAPIER REGISTRY", 100)])
    assert md.fields["registry"].value == "NAPIER REGISTRY"


def test_a_judgment_with_no_registry_line_has_no_registry_and_none_unverified():
    md = _court([_line(COURT, 80, bold=True)])
    assert "registry" not in md.fields
    assert "registry" not in md.unverified


def test_a_sentence_ending_in_registry_is_not_a_registry_line():
    md = _court([_line("The appeal was filed in the Auckland registry", 100)])
    assert "registry" not in md.fields


# -- parties ------------------------------------------------------------------

def test_the_parties_are_read_with_the_box_of_the_lines_they_came_from():
    name, role = _line("ALPHA LIMITED", 120, x0=250.0), _line("Appellant", 134, x0=250.0)
    md = _court([_line(COURT, 80, bold=True), _line("BETWEEN", 100, x0=181.0), name, role])
    field = md.fields["parties"]
    assert field.value == [{"name": "ALPHA LIMITED", "role": "Appellant"}]
    assert (field.page, field.bbox) == (1, (250.0, name.top, max(name.bbox[2], role.bbox[2]), role.bbox[3]))


def test_a_judgment_with_no_party_block_has_its_parties_unverified():
    md = _court([_line(COURT, 80, bold=True)])
    assert "parties" not in md.fields
    assert "parties" in md.unverified



def test_a_name_v_name_judgment_with_no_keyword_has_its_parties_read_from_the_v_line():
    md = _court([_line(COURT, 80, bold=True), _line("[2005] NZSC 1", 94), _line("ALPHA LIMITED", 120, x0=250.0),
                 _line("v", 134, x0=250.0), _line("BETA COUNCIL", 148, x0=250.0)])
    field = md.fields["parties"]
    assert [p["name"] for p in field.value] == ["ALPHA LIMITED", "BETA COUNCIL"]
    assert (field.page, field.bbox[1], field.bbox[3]) == (1, 120.0, 148.0 + 12.0 * 1.15)


def test_a_between_block_is_used_even_when_the_front_matter_also_has_a_v_line():
    md = _court([_line(COURT, 80, bold=True), _line("BETWEEN", 100, x0=181.0), _line("ALPHA LIMITED", 120, x0=250.0),
                 _line("Appellant", 134, x0=250.0), _line("v", 148, x0=250.0), _line("BETA COUNCIL", 162, x0=250.0)])
    assert md.fields["parties"].value == [{"name": "ALPHA LIMITED", "role": "Appellant"}]


def test_a_re_block_with_no_role_is_one_party_and_is_not_taken_for_a_v_judgment():
    md = _court([_line(COURT, 80, bold=True), _line("RE SANDY ZHUJUN DAI", 100, x0=181.0), _line("v", 114, x0=250.0),
                 _line("BETA COUNCIL", 128, x0=250.0)])
    assert [p["name"] for p in md.fields["parties"].value] == ["SANDY ZHUJUN DAI"]


# -- roles from the counsel block ---------------------------------------------

def test_a_bare_v_judgments_roles_are_read_from_the_counsel_lines():
    md = _court([_line(COURT, 80, bold=True), _line("ALPHA LIMITED", 120, x0=250.0), _line("v", 134, x0=250.0),
                 _line("BETA COUNCIL", 148, x0=250.0), _line("Counsel:", 200), _line("A Smith for Appellant", 214, x0=250.0),
                 _line("B Jones for Respondent", 228, x0=250.0)])
    assert [(p["role"], "role_inferred" in p) for p in md.fields["parties"].value] == [("Appellant", False), ("Respondent", False)]


def test_with_no_role_in_counsel_the_roles_are_inferred_and_flagged():
    md = _court([_line(COURT, 80, bold=True), _line("ALPHA LIMITED", 120, x0=250.0), _line("v", 134, x0=250.0),
                 _line("BETA COUNCIL", 148, x0=250.0)])
    assert [(p["role"], p["role_inferred"]) for p in md.fields["parties"].value] == [("Appellant", True), ("Respondent", True)]


def test_a_re_blocks_role_is_read_from_the_counsel_lines():
    md = _court([_line(COURT, 80, bold=True), _line("RE SANDY ZHUJUN DAI", 100, x0=181.0), _line("Counsel:", 200),
                 _line("Applicant in person", 214, x0=250.0)])
    assert md.fields["parties"].value == [{"name": "SANDY ZHUJUN DAI", "role": "Applicant", "role_backfilled": True}]


# -- coram and dates ----------------------------------------------------------

def test_coram_and_the_two_dates_are_read_from_the_labels():
    md = _court([_line(COURT, 80), _line("Hearing: 14 May 2015", 120), _line("Court: Elias CJ, Tipping J", 134),
                 _line("Judgment: 3 June 2015", 148)])
    assert md.fields["coram"].value == ["Elias CJ", "Tipping J"]
    assert md.fields["hearing_date"].value == "14 May 2015"
    assert md.fields["judgment_date"].value == "3 June 2015"


def test_with_no_labels_coram_and_the_dates_are_unverified():
    md = _court([_line(COURT, 80)])
    assert {"coram", "hearing_date", "judgment_date"} <= set(md.unverified)


# -- counsel ---------------------------------------------------------------------

def test_counsel_is_read_from_the_label():
    md = _court([_line(COURT, 80), _line("Counsel: A B Smith for the Appellant", 120),
                 _line("C D Jones for the Respondent", 134)])
    assert md.fields["counsel"].value == ["A B Smith for the Appellant", "C D Jones for the Respondent"]


def test_a_date_under_the_counsel_lines_is_the_judgment_date_and_not_counsel():
    md = _court([_line(COURT, 80), _line("Counsel: A B Smith for the Appellant", 120), _line("3 June 2015", 134)])
    assert md.fields["counsel"].value == ["A B Smith for the Appellant"]
    assert md.fields["judgment_date"].value == "3 June 2015"


def test_with_no_counsel_label_counsel_is_unverified():
    assert "counsel" in _court([_line(COURT, 80)]).unverified


def test_a_counsel_line_is_joined_by_width_only_against_the_right_edge_of_the_front_matter():
    md = _court([_line(COURT, 80), _line("Counsel: M J Smith Holdings", 120), _line("Zealand Limited", 134)])
    assert md.fields["counsel"].value == ["M J Smith Holdings", "Zealand Limited"]


# -- other labels ----------------------------------------------------------------

def test_a_secondary_label_is_listed_in_other_labels():
    md = _court([_line(COURT, 80), _line("Judgment: 3 June 2015", 120), _line("Reissued: 5 June 2015", 134)])
    assert [(e["label"], e["value"]) for e in md.fields["other_labels"].value] == [("Reissued", "5 June 2015")]


def test_a_stand_in_label_is_not_also_listed_in_other_labels():
    md = _court([_line(COURT, 80), _line("Hearing: 1 May 2015", 120), _line("Sentence: 3 June 2015", 134)])
    assert md.fields["judgment_date"].value == "3 June 2015"
    assert "other_labels" not in md.fields


def test_with_no_secondary_labels_other_labels_is_absent_and_not_unverified():
    md = _court([_line(COURT, 80)])
    assert "other_labels" not in md.fields and "other_labels" not in md.unverified


# -- judgment date split ------------------------------------------------------

APPEAL_COURT = "IN THE COURT OF APPEAL OF NEW ZEALAND"


def test_a_court_of_appeal_judgment_time_is_split_off_the_date():
    md = _court([_line(APPEAL_COURT, 80), _line("Hearing: 14 May 2015", 120),
                 _line("Judgment: 18 February 2016 at 3.00 pm", 148)])
    assert md.fields["judgment_date"].value == "18 February 2016"
    assert md.fields["judgment_time"].value == "3.00 pm"


def test_a_supreme_court_judgment_date_is_left_as_printed():
    md = _court([_line(COURT, 80), _line("Judgment: 18 February 2016 at 3.00 pm", 148)])
    assert md.fields["judgment_date"].value == "18 February 2016 at 3.00 pm"


def test_a_decision_on_the_papers_has_the_flag_and_no_unverified_hearing_date():
    md = _court([_line(APPEAL_COURT, 80), _line("Judgment: 4 February 2016 at 11.30 am (On the papers)", 148)])
    assert md.fields["on_the_papers"].value is True
    assert "hearing_date" not in md.unverified


# -- party blocks -------------------------------------------------------------

def test_party_blocks_are_read_from_the_parties():
    md = _court([_line(COURT, 80), _line("SC 12/2020", 100, x0=113.0), _line("BETWEEN ALPHA LIMITED", 120, x0=181.0),
                 _line("Appellant", 134), _line("AND BETA LIMITED", 148, x0=181.0), _line("Respondent", 162)])
    (block,) = md.fields["party_blocks"].value
    assert block["file_number"] == ["SC 12/2020"]
    assert [p["name"] for p in block["parties"]] == ["ALPHA LIMITED", "BETA LIMITED"]


def test_with_no_parties_party_blocks_is_unverified():
    assert "party_blocks" in _court([_line(COURT, 80)]).unverified


# -- matter ---------------------------------------------------------------------

def test_a_supreme_court_in_the_matter_clause_no_party_took_is_the_matter():
    md = _court([_line(COURT, 80, bold=True), _line("IN THE MATTER OF an application for review", 100, x0=181.0)])
    assert md.fields["matter"].value == "IN THE MATTER OF an application for review"
