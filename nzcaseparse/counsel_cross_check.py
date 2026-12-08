"""Cross-check of each party against the Counsel block."""
from __future__ import annotations

import re

ORDINAL_PREFIX = re.compile(
    r"""
    (?:First|Second|Third|Fourth|Fifth|Sixth|Seventh|Eighth|Ninth|Tenth|
       Eleventh|Twelfth|Thirteenth|Fourteenth|Fifteenth|Sixteenth|Seventeenth|
       Eighteenth|Nineteenth|Twentieth)
    \s+(.+)            # the role without its ordinal
    """,
    re.I | re.X,
)

# (full form, abbreviation) as the Counsel block shortens a party's name
CORPORATE_ABBREVIATIONS = [("limited", "ltd"), ("incorporated", "inc")]


def _counsel_text(counsel: list[str]) -> str:
    return re.sub(r"\s+", " ", " ".join(counsel)).strip().lower()


def _mentioned(text: str, counsel_text: str) -> bool:
    lowered = text.lower()
    spellings = [lowered] + [lowered.replace(full, abbreviation) for full, abbreviation in CORPORATE_ABBREVIATIONS]
    return any(spelling in counsel_text for spelling in spellings)


def _role_mentioned(role: str, counsel_text: str) -> bool:
    """The role itself, or for an ordinal role ("First Respondent") its base ("Respondent", also read in "Respondents")."""
    if _mentioned(role, counsel_text):
        return True
    match = ORDINAL_PREFIX.match(role)
    return bool(match) and _mentioned(match.group(1), counsel_text)


def counsel_cross_check_warnings(counsel: list[str], parties: list[dict]) -> list[str]:
    """A warning for each party whose name and role are both absent from the counsel lines."""
    if not counsel:
        return []
    counsel_text = _counsel_text(counsel)
    return [
        f"party {party['name']!r} ({party['role']}) not found anywhere in counsel"
        for party in parties
        if not _mentioned(party["name"], counsel_text) and not _role_mentioned(party["role"], counsel_text)
    ]
