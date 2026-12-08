"""Defines the heading that ends a judgment's front matter: "JUDGMENT OF THE COURT", "REASONS FOR JUDGMENT"."""
from __future__ import annotations

import re

from ..judge_title import TITLE, TITLE_START, FirstMatch

_BOUNDARY = ("JUDGMENT OF THE COURT", "REASONS FOR JUDGMENT", "REASONS", "TABLE OF CONTENTS")

_HEADING_KIND = (
    r"(?:JUDGE?MENT|JUDGMENTS(?=\s+OF\s+THE\s+COURT\b)"
    r"|(?:DECISION|DETERMINATI?ON)(?=\s+OF\s+THE\s+ENVIRONMENT\s+COURT\b)"
    r"|CONSENT\s+(?:ORDER|DETERMINATION)(?=\s*$)"
    r"|REASONS(?:\s+(?:FOR\s+)?JUDGE?MENT)?|SENTENCING\s+(?:NOTES|REMARKS)|SENTENCE(?:\s+INDICATION)?"
    r"|(?:REASONS\s+FOR\s+)?(?:(?:TRIAL|PRE-EXAMINATION|PRE-TRIAL)\s+)?RULING)"
)
# A closed list of qualifier words, up to two, each optionally in brackets. Not any capitalised word,
# so an all-caps banner or party line that mentions a judgment does not end the front matter.
_HEADING_PREFIX = (r"(?:(?:[\[(]?(?:OPEN|INTERIM|AMENDED|SEALED|DRAFT|ORAL|RESULTS?|COSTS|SUPPLEMENTARY|RESERVED|REDACTED"
                   r"|FINAL|ANONYMISED|REASONS\s+FOR|ADDENDUM\s+TO)[\])]?)\s+){0,2}")
_HEADING_NUMBER = r"(?:\s*\((?:NO\.?\s*\d+|REASONS|\d+)\)|\s+NO\.?\s*\d+)?"  # "(NO 2)", "(REASONS)", "(3)", "No. 2"

# The closed heading list, backed up by the title shape "<decision word> ... OF <judge>".
DISPOSITION_BOUNDARY = FirstMatch(re.compile(
    rf"^{_HEADING_PREFIX}"
    rf"{_HEADING_KIND}"
    rf"{_HEADING_NUMBER}"
    r"(?:\s+(?:(?:OF|BY)\s+.+|FOR\s+THE\s+COURT|AS\s+TO\s+COSTS|ON\s+COSTS))?"
    r"\.?$",
    re.I,
), TITLE)


# A heading that carries a clause: "JUDGMENT OF THE COURT", "REASONS OF X J", "JUDGMENT AS TO COSTS". Unlike
# `DISPOSITION_BOUNDARY`, a bare "JUDGMENT" is not one, and the match is case insensitive.
DISPOSITION_HEADING = FirstMatch(re.compile(
    rf"^{_HEADING_PREFIX}"
    rf"{_HEADING_KIND}"
    rf"{_HEADING_NUMBER}"
    r"\s+(?:OF\s+.+|FOR\s+THE\s+COURT\b.*|AS\s+TO\s+COSTS|ON\s+COSTS)$",
    re.I,
), TITLE)


def looks_all_caps(text: str) -> bool:
    """`text.isupper()`, except that a "Mc" or "Mac" name prefix and "No." before a number are allowed."""
    if text:
        text = re.sub(r"\bNo\.?(?=\s*\d)", "NO", text)
    return bool(text) and re.sub(
        r"\b(Mc|Mac)(?=[A-ZÁÉÍÓÚĀĒĪŌŪ])", lambda m: m.group(0).upper(), text
    ).isupper()


def is_boundary(text: str) -> bool:
    """True for a fixed boundary line, or an all-capitals disposition heading
    (the capitals test keeps lower-case prose such as "reasons of the Court." out)."""
    return text.upper() in _BOUNDARY or (
        looks_all_caps(text) and bool(DISPOSITION_BOUNDARY.match(text) or TITLE_START.match(text)))


# The heading that names who decided. Group 1 is the clause after OF, BY or FOR THE COURT. "ON COSTS" alone
# names no judge or court, so it is a separate alternative that captures nothing. Backed up by the title shape.
JUDGMENT_HEADING = FirstMatch(re.compile(
    rf"^{_HEADING_PREFIX}"
    rf"{_HEADING_KIND}"
    rf"{_HEADING_NUMBER}"
    r"(?:\s+(?:(?:OF|BY|FOR(?=\s+THE\s+COURT\b))\s+(.+?)|ON\s+COSTS))?\.?$",
    re.I,
), TITLE)

# "(Given by X)" or, in 2014 NZSC, "(Delivered by X)", on its own line under a heading. Group 1 is the judge.
GIVEN_BY = re.compile(r"^\(\s*(?:Given|Delivered)\s+by\s+(.+?)\s*\)\.?$", re.I)
GIVEN_BY_INLINE = re.compile(r"\(\s*(?:Given|Delivered)\s+by\s+(.+?)\s*\)", re.I)
# A bracketed line of its own between a heading and its "(Given by X)": "(RECUSAL APPLICATION)".
BRACKETED_ASIDE = re.compile(r"^\(.+\)\.?$")
