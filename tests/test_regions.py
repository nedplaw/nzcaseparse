import pytest

from nzcaseparse.layout import Line
from nzcaseparse.metadata.regions import without_suppression_banner
from tests.factories import word

COURT = "IN THE SUPREME COURT OF NEW ZEALAND"


def _lines(*texts):
    return [Line(page=1, elements=[word(text, 113.0, 80.0 + 15.0 * i, width=len(text) * 6)]) for i, text in enumerate(texts)]


def test_with_no_court_line_every_line_is_kept():
    lines = _lines("NOTE: names suppressed", "banner", "[2013] NZSC 48")
    assert without_suppression_banner(lines, None) == lines


def test_the_banner_between_its_lead_and_the_court_line_is_cut():
    lines = _lines("Preamble", "NOTE: see [2012] NZHC 5", "banner text", COURT, "SC 1/2020")
    assert without_suppression_banner(lines, 3) == [lines[0], lines[3], lines[4]]


@pytest.mark.parametrize("lead", ["NOTE: names suppressed", "ORDER PROHIBITING PUBLICATION OF NAMES"])
def test_each_banner_lead_starts_the_cut(lead):
    lines = _lines(lead, "banner", COURT, "SC 1/2020")
    assert without_suppression_banner(lines, 2) == lines[2:]


def test_a_banner_lead_below_the_court_line_does_not_cut():
    lines = _lines(COURT, "NOTE: see SC 58/2019", "SC 110/2024")
    assert without_suppression_banner(lines, 0) == lines


def test_with_no_banner_every_line_is_kept():
    lines = _lines("Preamble", COURT, "SC 1/2020")
    assert without_suppression_banner(lines, 1) == lines
