"""Defines how a judgment's own neutral citation is picked out of its front-matter lines."""
from __future__ import annotations

import re

from ..layout import Line
from .labels import LABEL
from .patterns import NEUTRAL_CITATION
from .regions import without_suppression_banner

# The token a neutral citation carries for each court, found by a phrase in the court line.
_TOKEN_BY_COURT_NAME = {
    "SUPREME COURT": "NZSC",
    "COURT OF APPEAL": "NZCA",
    "HIGH COURT": "NZHC",
    "DISTRICT COURT": "NZDC",
    "FAMILY COURT": "NZFC",
    "YOUTH COURT": "NZYC",
    "EMPLOYMENT COURT": "NZEMPC",
    "ENVIRONMENT COURT": "NZENVC",
}
_CITATION_TOKEN = re.compile(r"\[\d{4}\]\s+(NZ(?:SC|CA|HC|DC|FC|YC|EmpC|EnvC))\s+\d+", re.I)

# A citation whose brackets are misprinted ("2005 NZSC 63", "[2005[ NZSC 76"), alone on its line.
# `year` is "NZSC" for "[NZSC] NZSC 83", where the year was replaced by the court token.
MISPRINTED_CITATION_LINE = re.compile(
    r"^[\[(]?\s*(?P<year>\d{4}|NZ(?:SC|CA|HC))\s*[\])\[]?\s+(?P<court>NZ(?:SC|CA|HC))\s+(?P<number>\d+)\s*$")


def court_token_from_name(court_text: str | None) -> str | None:
    """The token ("NZSC") for a court line such as "IN THE SUPREME COURT OF NEW ZEALAND", or None."""
    if not court_text:
        return None
    upper = court_text.upper()
    return next((token for phrase, token in _TOKEN_BY_COURT_NAME.items() if phrase in upper), None)


def citation_court_token(citation: str) -> str | None:
    """The upper-case court token in a neutral citation ("[2013] NZSC 48" gives "NZSC"), or None."""
    match = _CITATION_TOKEN.search(citation)
    return match.group(1).upper() if match else None


def neutral_citation_region(lines: list[Line], court_index: int | None) -> list[Line]:
    """The lines where the judgment's own citation can be printed: above the first label, with the
    suppression banner cut out. A citation below a label belongs to another judgment ("See recall
    judgment of 3 May 2007, [2007] NZCA 171")."""
    region = without_suppression_banner(lines, court_index)
    label = next((i for i, line in enumerate(region) if LABEL.match(line.text)), None)
    return region if label is None else region[:label]


def find_neutral_citation(region: list[Line], court_text: str | None) -> tuple[str, Line] | None:
    """The judgment's neutral citation in `region` with its line, or None.

    The first citation whose court token matches the court line wins, otherwise the first one. With none
    well-formed, a line that is only a citation with misprinted brackets is read, its brackets repaired."""
    token = court_token_from_name(court_text)
    candidates = [(match.group(0), line) for line in region if (match := NEUTRAL_CITATION.search(line.text))]
    if candidates:
        return next((c for c in candidates if token and citation_court_token(c[0]) == token), candidates[0])
    return _misprinted_citation(region, token)


def _misprinted_citation(region: list[Line], token: str | None) -> tuple[str, Line] | None:
    for line in region:
        match = MISPRINTED_CITATION_LINE.match(line.text)
        if match and match.group("year").isdigit() and (token is None or match.group("court") == token):
            return f"[{match.group('year')}] {match.group('court')} {match.group('number')}", line
    return None
