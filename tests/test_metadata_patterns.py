import pytest

from nzcaseparse.metadata.labels import (
    BARE_COUNSEL_LABEL, BARE_DATE_LABEL, BARE_LABEL, GENERIC_LABEL, GENERIC_LABEL_LOWER, HEARING_LABEL_TAIL, LABEL,
    LABEL_FRAGMENT, PRE_LABEL_DATE)
from nzcaseparse.metadata.patterns import (
    COURT_LINE, MISPRINTED_CITE, NEUTRAL_CITATION, PAPERS_NOTE, REGISTRY_LINE, SUPPRESSION_LEAD)
from nzcaseparse.metadata.roles import ORDINAL_WORD, ROLE, ROLE_NOUN_ONLY


# -- court line -------------------------------------------------------------

@pytest.mark.parametrize("text", [
    "IN THE SUPREME COURT OF NEW ZEALAND", "IN THE COURT OF APPEAL OF NEW ZEALAND",
    "IN THE HIGH COURT OF NEW ZEALAND AUCKLAND REGISTRY", "in the high court of new zealand",
    "IN THE SUPREME COURTOF NEW ZEALAND"])
def test_the_court_line(text):
    assert COURT_LINE.search(text)


# The lower courts print no "NEW ZEALAND", so they need the whole line in capitals, from its start.
@pytest.mark.parametrize("text", [
    "IN THE DISTRICT COURT AT ROTORUA", "IN THE FAMILY COURT AT WELLINGTON", "IN THE YOUTH COURT AT PORIRUA",
    "IN THE ENVIRONMENT COURT AT AUCKLAND", "  IN THE DISTRICT COURT"])
def test_a_lower_court_line(text):
    assert COURT_LINE.search(text)


@pytest.mark.parametrize("text", [
    "The appeal was heard in the Court of Appeal.", "SUPREME COURT OF NEW ZEALAND",
    "The charge was filed in the District Court at Rotorua.", "in the district court at rotorua",
    "THE CHARGE WAS FILED IN THE DISTRICT COURT AT ROTORUA"])
def test_other_lines_are_not_the_court_line(text):
    assert not COURT_LINE.search(text)


# -- registry line ----------------------------------------------------------

@pytest.mark.parametrize("text", ["AUCKLAND REGISTRY", "CHRISTCHURCH  REGISTRY", "NEW PLYMOUTH REGISTRY", "CHRISTCHURCH REGISTRY", "NEW PLYMOUTH REGISTRY"])
def test_the_registry_line(text):
    assert REGISTRY_LINE.match(text)


@pytest.mark.parametrize("text", ["Auckland Registry", "REGISTRY", "AUCKLAND REGISTRY CIV-2020-404-1", "the AUCKLAND REGISTRY"])
def test_other_lines_are_not_the_registry_line(text):
    assert not REGISTRY_LINE.match(text)


# -- neutral citation ------------------------------------------------------

@pytest.mark.parametrize("text", [
    "[2013] NZSC 48", "[2023] NZCA 325", "[2024] NZHC 1365", "[2019] NZDC 23477", "[2020] NZFC 5803",
    "[2021] NZYC 612", "[2022] NZEmpC 9", "[2026] NZEnvC 102", "[2019] UKPC 5", "See [2013] NZSC 48 at [3]"])
def test_a_neutral_citation(text):
    assert NEUTRAL_CITATION.search(text)


@pytest.mark.parametrize("text", ["[2013] NZLR 48", "[2013] NZSC", "2013 NZSC 48", "[13] NZSC 48", "[2013] NZTA 48"])
def test_other_text_is_not_a_neutral_citation(text):
    assert not NEUTRAL_CITATION.search(text)


# -- suppression banner lead --------------------------------------------------

@pytest.mark.parametrize("text", [
    "NOTE: PUBLICATION OF NAMES PROHIBITED", "Note : publication is restricted", "note:", "ORDER PROHIBITING PUBLICATION OF NAMES",
    "Order prohibiting publication of the judgment"])
def test_a_suppression_banner_lead(text):
    assert SUPPRESSION_LEAD.match(text)


@pytest.mark.parametrize("text", ["NOTES: x", "A NOTE: x", "ORDER PROHIBITINGS", "ORDER PROHIBITING PUBLICATIONS", "Counsel: A Smith"])
def test_other_lines_are_not_a_suppression_banner_lead(text):
    assert not SUPPRESSION_LEAD.match(text)


# -- misprinted citation ----------------------------------------------------

def test_a_citation_with_a_short_year_is_a_misprinted_citation_not_a_paragraph_marker():
    assert MISPRINTED_CITE.match("[200] NZCA 375")


@pytest.mark.parametrize("text", ["[2020] NZCA 375", "[12] The Court", "[12] NZLR 5", "[1] NZDC 5"])
def test_other_bracketed_numbers_are_not(text):
    assert not MISPRINTED_CITE.match(text)


# -- decision on the papers -------------------------------------------------

@pytest.mark.parametrize("text", [
    "On the papers", "(On the papers)", "On the papers at Auckland", "(Determined on the papers)", "On the papers:",
    "On papers", "(On papers)", "In Chambers (on the papers)", "on the papers."])
def test_the_on_the_papers_note(text):
    assert PAPERS_NOTE.match(text)


@pytest.mark.parametrize("text", ["Decided on the papers by Smith J", "On the papers filed", "12 March 2024"])
def test_other_lines_are_not_the_papers_note(text):
    assert not PAPERS_NOTE.match(text)


# -- party role -------------------------------------------------------------

@pytest.mark.parametrize("text", [
    "Appellant", "Respondents", "Applicant", "Plaintiff", "Defendants", "Intervener", "Interested Party",
    "Interested Parties", "Referrer", "Judgment Creditor", "Judgment Debtor", "Third Party", "Creditor",
    "Entitled Party", "Bankrupt", "Interpleader", "Claimant",
    "First Respondent", "Second and Third Respondents", "Second, Third, Fourth and Fifth Respondents",
    "Fourteenth to Thirty-Ninth Respondents", "Twenty First Defendant", "Twentieth Defendant",
    "Appellant and Cross-Respondent", "Respondents and Cross-Appellant",
    "Appellants/Respondents", "Plaintiff/Counterclaim Defendant", "Second Defendant / Second Respondent",
    "Defendant and Counterclaim Plaintiff", "Plaintiff and first counterclaim defendant",
    "Defendant/Counterclaimant",
    "Intended Defendant", "Second Counterclaim Defendant", "First Named Second Plaintiff",
    "First Plaintiff & Ors", "Respondent Creditor",
    "First Defendant (Discontinued)", "Second Defendant [Struck out]", "Defendant (discontinued / Counterclaim Defendant",
    "First Respondents in CP17/01", "Interersted Party", "Fist Defendant"])
def test_a_role_line(text):
    assert ROLE.match(text), text


@pytest.mark.parametrize("text", [
    "Appellant and Respondent", "Plaintiff and First Defendant", "Respondent in person", "the bankrupt", "bankrupt", "debtor", "Counsel for the Appellant",
    "The Appellant", "Applicant's submissions", "", "Fifth", "Respondent Intervener Applicant Trustee"])
def test_a_line_that_is_not_a_role(text):
    assert not ROLE.match(text), text


def test_the_role_groups():
    m = ROLE.match("Second and Third Respondents in CA12/05")
    assert (m.group("ordinals"), m.group("noun"), m.group("qualifier")) == ("Second and Third", "Respondents", " in CA12/05")


def test_a_role_with_no_ordinal_has_no_ordinal_group():
    assert ROLE.match("Appellant").group("ordinals") is None


# -- front-matter label -----------------------------------------------------

@pytest.mark.parametrize("text, label, value", [
    ("Hearing: 12 March 2024", "Hearing", "12 March 2024"),
    ("Hearings: 12 March 2024", "Hearings", "12 March 2024"),
    ("Leave Hearing: 12 March 2024", "Leave Hearing", "12 March 2024"),
    ("Teleconference: 22 July 2024 at 9.00 am", "Teleconference", "22 July 2024 at 9.00 am"),
    ("Court: Glazebrook, O'Regan and Williams JJ", "Court", "Glazebrook, O'Regan and Williams JJ"),
    ("Coram:", "Coram", ""), ("Bench: Tipping J", "Bench", "Tipping J"),
    ("Counsel: A Smith for the Appellant", "Counsel", "A Smith for the Appellant"),
    ("Appearances: A Smith", "Appearances", "A Smith"), ("Appearance: A Smith", "Appearance", "A Smith"),
    ("Representation: A Smith", "Representation", "A Smith"), ("Parties: A Smith", "Parties", "A Smith"),
    ("Judgment: 5 May 2024", "Judgment", "5 May 2024"), ("Judgement: 5 May 2024", "Judgement", "5 May 2024"),
    ("Date of Judgment: 7 January 2025", "Date of Judgment", "7 January 2025"),
    ("Interim Judgment: 5 May 2024", "Interim Judgment", "5 May 2024"),
    ("Judgment (On the papers): 5 May 2024", "Judgment (On the papers)", "5 May 2024"),
    ("Solicitors: Crown Law", "Solicitors", "Crown Law"),
    ("JUDGMENT : 5 May 2024", "JUDGMENT", "5 May 2024")])
def test_a_label_line(text, label, value):
    m = LABEL.match(text)
    assert m and (m.group(1), m.group(2)) == (label, value)


@pytest.mark.parametrize("text", ["Judgment of the Court", "Hearing of the appeal was on 5 May", "Counselling: x",
                                  "The Court: x", "Judgments: x", "Solicitor: x"])
def test_a_line_that_is_not_a_label(text):
    assert not LABEL.match(text)


# -- pieces of a role line ----------------------------------------------------

@pytest.mark.parametrize("text", ["Respondents", "Appellant", "Interested Parties", "Bankrupt", "Judgment Creditor"])
def test_a_bare_role_noun_matches_the_noun_only_pattern(text):
    assert ROLE_NOUN_ONLY.match(text)


@pytest.mark.parametrize("text", ["First Respondent", "bankrupt", "Respondents in CP17/01", "Respondent and Appellant", ""])
def test_more_than_a_bare_role_noun_does_not_match_the_noun_only_pattern(text):
    assert not ROLE_NOUN_ONLY.match(text)


def test_ordinal_words_are_found_one_by_one_in_a_list():
    assert ORDINAL_WORD.findall("Second, Third and Fourth") == ["Second", "Third", "Fourth"]
    assert ORDINAL_WORD.findall("Twenty-Second and Third") == ["Twenty-Second", "Third"]
    assert ORDINAL_WORD.findall("") == []


# -- generic label --------------------------------------------------------------

@pytest.mark.parametrize("text, label, value", [
    ("Further Submissions: 1 May 2024", "Further Submissions", "1 May 2024"),
    ("Judgment (No 1): 3 May 2023", "Judgment (No 1)", "3 May 2023"),
    ("Re-issue date: 4 June 2015", "Re-issue date", "4 June 2015"),
    ("Sentencing: 4 November 2022", "Sentencing", "4 November 2022"),
    ("Reissued :", "Reissued", ""),
])
def test_a_generic_label(text, label, value):
    match = GENERIC_LABEL.match(text)
    assert match and (match.group(1), match.group(2)) == (label, value)


@pytest.mark.parametrize("text", ["further submissions: x", "A: x", "No colon here", "Hearing the appeal at length in the Court of Appeal today: x",
                                  "1 May 2024: x"])
def test_a_line_that_is_not_a_generic_label(text):
    assert not GENERIC_LABEL.match(text)


# -- a date label with no colon ---------------------------------------------------

@pytest.mark.parametrize("text, label, value", [
    ("Hearing 14 May 2015", "Hearing", "14 May 2015"),
    ("Hearings 14 May 2015", "Hearings", "14 May 2015"),
    ("Judgment 2 July 2013", "Judgment", "2 July 2013"),
    ("Hearing of recall 8 December 2014", "Hearing", "8 December 2014"),
    ("Judgment (on the papers) 8 August 2007 at 11 am", "Judgment (on the papers)", "8 August 2007 at 11 am"),
])
def test_a_date_label_with_no_colon(text, label, value):
    match = BARE_DATE_LABEL.match(text)
    assert match and (match.group(1), match.group(2)) == (label, value)


@pytest.mark.parametrize("text", ["Judgment for the Crown 3 May", "Hearing", "Judgment:", "Counsel 14 May 2015"])
def test_a_line_that_is_not_a_date_label_with_no_colon(text):
    assert not BARE_DATE_LABEL.match(text)


# -- a label with no colon ---------------------------------------------------------

@pytest.mark.parametrize("text", ["Counsel", "Judgment", "Hearing", "Hearings", "Appearance", "Appearances", "Representation"])
def test_a_bare_label_is_the_whole_line(text):
    assert BARE_LABEL.match(text)


@pytest.mark.parametrize("text", ["Counsel:", "Counsel for the Crown", "counsel", "Judgments", "Solicitors"])
def test_a_line_that_is_not_a_bare_label(text):
    assert not BARE_LABEL.match(text)


def test_counsel_sharing_its_line_with_the_first_entry():
    match = BARE_COUNSEL_LABEL.match("Counsel A J Bailey for the Applicant")
    assert match and (match.group(1), match.group(2)) == ("Counsel", "A J Bailey for the Applicant")


@pytest.mark.parametrize("text", ["Counsel", "Counsel: A J Bailey", "Counsellor A J Bailey"])
def test_a_line_that_is_not_counsel_sharing_its_line(text):
    assert not BARE_COUNSEL_LABEL.match(text)


@pytest.mark.parametrize("text", ["application:", "Application:", "(via tele", "via tele-", "conference):", "conference:"])
def test_the_rest_of_a_hearing_label_that_wrapped(text):
    assert HEARING_LABEL_TAIL.match(text)


@pytest.mark.parametrize("text", ["application: 3 May", "via telephone", "conference call:", ""])
def test_a_line_that_is_not_the_rest_of_a_hearing_label(text):
    assert not HEARING_LABEL_TAIL.match(text)


# -- a dated label above the first primary label ------------------------------------

@pytest.mark.parametrize("text, label, date", [
    ("On the papers: 19 June 2024", "On the papers", "19 June 2024"),
    ("Sentencing: 21 June 2018", "Sentencing", "21 June 2018"),
    ("Date: 20 November 2012", "Date", "20 November 2012"),
    ("DATE : 5 January 2013", "DATE", "5 January 2013"),
])
def test_a_dated_label_above_the_first_primary_label(text, label, date):
    match = PRE_LABEL_DATE.match(text)
    assert match and (match.group(1), match.group(2)) == (label, date)


@pytest.mark.parametrize("text", ["Sentencing: 21 June", "Hearing: 1 May 2020", "Date: 20 November 2012 at 3pm", "Date: soon"])
def test_a_line_that_is_not_a_dated_label_above_the_first_primary_label(text):
    assert not PRE_LABEL_DATE.match(text)


# -- the pieces of a secondary label that wraps -----------------------------------------

@pytest.mark.parametrize("text", ["Further", "Further Submissions", "Further written submissions"])
def test_the_start_of_a_label_that_wraps(text):
    assert LABEL_FRAGMENT.match(text)


@pytest.mark.parametrize("text", ["further", "Further written submissions on costs", "20-21 March 2023", "Judgment:", "A"])
def test_a_line_that_is_not_the_start_of_a_label_that_wraps(text):
    assert not LABEL_FRAGMENT.match(text)


def test_the_completion_of_a_wrapped_label_may_start_lower_case():
    match = GENERIC_LABEL_LOWER.match("submissions: 1 May 2024")
    assert match and (match.group(1), match.group(2)) == ("submissions", "1 May 2024")
    assert not GENERIC_LABEL.match("submissions: 1 May 2024")


def test_a_line_starting_with_a_digit_is_not_the_completion_of_a_wrapped_label():
    assert not GENERIC_LABEL_LOWER.match("1 May: 2024")
