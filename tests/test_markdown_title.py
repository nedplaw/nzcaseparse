"""The case title in `nzcaseparse.markdown`: read from the page-1 footer, else from the parties."""

import pytest

from nzcaseparse.markdown import render_markdown
from nzcaseparse.markdown.title import case_title, strip_footer_date, title_case
from tests.markdown_helpers import _doc

_PAIR = [{"name": "A", "role": "Appellant"}, {"name": "B", "role": "Respondent"}]


# ── the date comes off the footer ────────────────────────────────────────

@pytest.mark.parametrize("footer, title", [
    ("Mahoney v R [2025] NZSC 187 [5 December 2025]", "Mahoney v R [2025] NZSC 187"),
    ("YOUNG V R SC 21/2006 6 June 2006", "YOUNG V R SC 21/2006"),
    ("Nation v Nation SC CIV 26/2004 [5 April 2005]", "Nation v Nation SC CIV 26/2004"),
    ("Re X [2019] NZHC 1", "Re X [2019] NZHC 1"),
])
def test_the_trailing_date_is_cut_and_nothing_else(footer, title):
    assert strip_footer_date(footer) == title


def test_a_bracket_that_is_not_a_date_stays():
    assert strip_footer_date("A v B [2020] NZSC 3 [para 4]") == "A v B [2020] NZSC 3 [para 4]"


# ── all-capitals names are put in title case ─────────────────────────────

@pytest.mark.parametrize("capitals, expected", [
    ("JOHN KENNETH SLAVICH V WELLINGTON DISTRICT COURT [2024] NZSC 30",
     "John Kenneth Slavich v Wellington District Court [2024] NZSC 30"),
    ("DAVIS V MCNEILLY [2025] NZHC 2090", "Davis v McNeilly [2025] NZHC 2090"),
    ("O'REGAN V ATTORNEY-GENERAL [2020] NZCA 1", "O'Regan v Attorney-General [2020] NZCA 1"),
    ("COMMISSIONER OF INLAND REVENUE V THE TRUSTEES [2020] NZSC 1",
     "Commissioner of Inland Revenue v The Trustees [2020] NZSC 1"),
    ("YOUNG V R SC 21/2006", "Young v R SC 21/2006"),
    ("AN (SC 12/2018) V BUPA CARE SERVICES LIMITED [2018] NZSC 20",
     "AN (SC 12/2018) v Bupa Care Services Limited [2018] NZSC 20"),
    ("TŪHOE V THE KING [2021] NZCA 9", "Tūhoe v The King [2021] NZCA 9"),
])
def test_all_capitals_names_are_put_in_title_case(capitals, expected):
    assert title_case(capitals) == expected


def test_a_title_with_lower_case_in_it_is_left_as_printed():
    printed = "GULF HARBOUR INVESTMENTS LIMITED V GULF CORPORATION LIMITED And Anor SC SC 35/2005"
    assert title_case(printed) == printed


def test_a_mixed_case_title_is_left_as_printed():
    assert title_case("Mahoney v R [2025] NZSC 187") == "Mahoney v R [2025] NZSC 187"


def test_the_citation_tail_is_never_re_cased():
    assert title_case("SMITH V JONES [2020] NZCA 5") == "Smith v Jones [2020] NZCA 5"


# ── where the title comes from ───────────────────────────────────────────

def test_the_title_is_the_footer_without_its_date():
    doc = _doc(metadata={"footer": "Davis v McNeilly [2025] NZHC 2090 [4 August 2025]",
                         "parties": _PAIR})
    assert render_markdown(doc).startswith("# Davis v McNeilly [2025] NZHC 2090\n")


def test_the_title_is_in_title_case_when_the_footer_is_in_capitals():
    doc = _doc(metadata={"footer": "JOHN AITKEN V THE KING [2022] NZCA 593 [1 December 2022]"})
    assert render_markdown(doc).startswith("# John Aitken v The King [2022] NZCA 593\n")


def test_with_no_footer_the_title_is_the_first_party_against_the_second():
    assert case_title({"parties": _PAIR}) == "A v B"


def test_a_chain_of_parties_is_the_first_against_the_second_not_all_joined():
    parties = [{"name": n} for n in ("DAVIS", "MCNEILLY", "HAYMAN", "STUFF LIMITED")]
    assert case_title({"parties": parties}) == "Davis v McNeilly"


def test_a_party_with_no_name_is_not_a_party_of_the_title():
    assert case_title({"parties": [{"role": "X"}, {"name": "A"}, {"name": "B"}]}) == "A v B"


def test_one_party_alone_is_the_title():
    assert case_title({"parties": [{"name": "RE SMITH"}]}) == "Re Smith"


def test_with_no_footer_or_parties_the_title_is_judgment():
    assert case_title({}) == "Judgment"


def test_the_party_blocks_are_used_when_there_are_no_parties():
    assert case_title({"party_blocks": [{"parties": _PAIR}]}) == "A v B"


def test_the_title_is_escaped():
    doc = _doc(metadata={"footer": "A*B v C [2020] NZSC 1 [1 May 2020]"})
    assert render_markdown(doc).startswith("# A\\*B v C [2020] NZSC 1\n")
