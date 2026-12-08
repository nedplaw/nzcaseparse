import re

import pytest

from nzcaseparse.judge_title import TITLE, TITLE_START, FirstMatch
from nzcaseparse.metadata.headings import is_boundary, looks_all_caps


# -- looks_all_caps ---------------------------------------------------------

@pytest.mark.parametrize("text", ["JUDGMENT OF THE COURT", "JUDGMENT OF McGRATH J ON BAIL APPLICATION",
                                  "JUDGMENT OF MacKENZIE J", "JUDGMENT No. 2 OF DAVIDSON J", "JUDGMENT No 2 OF DAVIDSON J"])
def test_all_caps_headings(text):
    assert looks_all_caps(text)


@pytest.mark.parametrize("text", ["", "reasons of the Court.", "Judgment of the Court", "JUDGMENT OF McGrath J",
                                  "JUDGMENT No. two OF DAVIDSON J"])
def test_not_all_caps(text):
    assert not looks_all_caps(text)


# -- is_boundary ------------------------------------------------------------

@pytest.mark.parametrize("text", [
    "JUDGMENT OF THE COURT", "Judgment of the Court", "REASONS FOR JUDGMENT", "REASONS", "TABLE OF CONTENTS",
    "JUDGMENT OF KÓS J", "JUDGMENT (NO 2) OF THE COURT", "JUDGMENT (NO.2) OF POWELL J", "JUDGMENT No. 2 OF DAVIDSON J",
    "ORAL JUDGMENT OF THE COURT", "OPEN JUDGMENT OF THE COURT", "INTERIM JUDGMENT OF ELLEN FRANCE J",
    "AMENDED JUDGMENT OF THE COURT", "[REDACTED] SENTENCING NOTES OF WHATA J", "(COSTS) JUDGMENT OF THE COURT",
    "RESERVED JUDGMENT OF COLLINS J", "SUPPLEMENTARY SENTENCING NOTES OF GWYN J", "SENTENCING REMARKS OF LANG J",
    "SENTENCE OF EDWARDS J", "ORAL RULING (3) OF GENDALL J", "JUDGMENT OF McGRATH J ON BAIL APPLICATION",
    "JUDGEMENT OF THE COURT", "JUDGMENTS OF THE COURT", "JUDGMENT ON COSTS", "JUDGMENT AS TO COSTS",
    "JUDGMENT OF THE COURT.", "REASONS FOR JUDGMENT OF GLAZEBROOK J",
    "NOTES ON SENTENCE OF COLLINS J", "REASONS FOR VERDICTS OF GAULT J",
    "EX TEMPORE JUDGMENT OF ASSOCIATE JUDGE JOHNSTON", "JUDGMENT OF", "INTERIM ORAL JUDGMENT OF THE COURT", "CONSENT ORDER", "CONSENT DETERMINATION", "[RESERVED] [REDACTED] JUDGMENT OF HINTON J",
    "DECISION OF THE ENVIRONMENT COURT", "DETERMINATION OF THE ENVIRONMENT COURT", "INTERIM DECISION OF THE ENVIRONMENT COURT"])
def test_a_heading_that_ends_the_front_matter(text):
    assert is_boundary(text), text


@pytest.mark.parametrize("text", [
    "JUDGMENTS.", "reasons of the Court.", "BETWEEN JOHN SMITH", "IN THE SUPREME COURT OF NEW ZEALAND",
    "AN APPEAL AGAINST THE JUDGMENT OF JUDGE SMITH", "NOTICE OF APPEAL AGAINST DECISION OF JUDGE SMITH",
    "DECISION OF THE COURT", "DECISION OF THE HIGH COURT", "Counsel: A Smith", "Hearing: 12 March 2024", "CONSENT ORDERS", "CONSENT ORDER OF THE PARTIES TO THE APPEAL", ""])
def test_a_line_that_does_not_end_the_front_matter(text):
    assert not is_boundary(text), text


# -- judge title shape ------------------------------------------------------

@pytest.mark.parametrize("text, judge", [
    ("NOTES ON SENTENCE OF COLLINS J", "COLLINS J"),
    ("JUDGMENT AS TO COSTS OF ASSOCIATE JUDGE D.I. GENDALL", "ASSOCIATE JUDGE D.I. GENDALL"),
    ("REASONS FOR VERDICTS OF GAULT J", "GAULT J"),
    ("EX TEMPORE JUDGMENT OF ASSOCIATE JUDGE JOHNSTON", "ASSOCIATE JUDGE JOHNSTON"),
    ("RULING BY ELLEN FRANCE J", "ELLEN FRANCE J"), ("DIRECTIONS OF THE CHIEF JUSTICE", None)])
def test_a_title_ends_in_a_judge(text, judge):
    m = TITLE.match(text)
    assert (m.group(1) if m else None) == judge


@pytest.mark.parametrize("text", ["AN APPEAL AGAINST THE JUDGMENT OF JUDGE SMITH",
                                  "NOTICE OF APPEAL AGAINST DECISION OF JUDGE SMITH", "Judgment of Collins J",
                                  "JUDGMENT OF THE COURT"])
def test_a_line_that_is_not_a_title(text):
    assert not TITLE.match(text)


def test_a_title_cut_at_the_end_of_its_line_is_a_title_start():
    assert TITLE_START.match("JUDGMENT OF")
    assert not TITLE_START.match("JUDGMENT OF COLLINS J")


def test_first_match_returns_the_first_pattern_that_matches():
    first, second = re.compile(r"^a(b)"), re.compile(r"^a(.)")
    assert FirstMatch(first, second).match("ab").group(1) == "b"
    assert FirstMatch(re.compile("x"), second).match("ac").group(1) == "c"
    assert FirstMatch(first, second).match("zz") is None
