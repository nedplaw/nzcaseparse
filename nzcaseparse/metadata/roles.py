"""Defines the possible roles in the role line under a party's name: "First Respondent", "Appellant and Cross-Respondent"."""
from __future__ import annotations

import re

# Ordinals: "First", "Twenty-Second", "Twentieth". Printed misspellings are kept as printed.
_ORDINAL_WORD = (
    r"(?:(?:Twenty|Thirty|Fou?rty|Forth|Fifty|Sixty|Seventy|Eighty|Ninety)[-\s]"
    r"(?:First|Second|Third|Fourth|Forth|Fifth|Sixth|Seventh|Eighth|Ninth|Nineth|"
    r"One|Two|Three|Four|Five|Six|Seven|Eight|Nine)\b|"
    r"Twentieth|Thirtieth|Fou?rtieth|Fiftieth|Sixtieth|Seventieth|Eightieth|Ninetieth|"
    r"First|Fist|Frist|Second|Third|Fourth|Fifth|Sixth|Seventh|Eighth|Eight|Ninth|Tenth|"
    r"Eleventh|Twelfth|Thirteenth|Fourteenth|Fifteenth|Sixteenth|Seventeenth|"
    r"Eighteenth|Nineteenth)"
)
# One ordinal, a list ("Second, Third and Fourth") or a range ("First to Seventh").
_ORDINAL_LIST = (rf"{_ORDINAL_WORD}(?:\s+to\s+{_ORDINAL_WORD}"
                 rf"|(?:,\s*{_ORDINAL_WORD})*(?:,?\s*and\s+{_ORDINAL_WORD})?)")

_ROLE_NOUN = (
    r"(?:Appellant|Respondent|Applicant|Plaintiff|Defendant|Intervener|"
    r"Inter(?:est|erst|ests)ed Party|Inter(?:est|erst|ests)ed Parties|"
    r"Referrer|Referrers|"
    r"Judgment Creditor|Judgment Debtor|"
    r"Third Party|Third Parties|Creditor|Insolvent|Entitled Party|Liable Party|"
    r"(?-i:Bankrupt|Debtor|Petitioning Creditor|Interpleader|Claimant)|"  # case sensitive: "bankrupt" in prose is no role
    r"Appellants|Respondents|Applicants)s?"
)
_ROLE_MODIFIER = r"(?:Intended|Intending|Counterclaim|Named|Original|Substituted|Proposed)"
_ROLE_SIDE = rf"(?:{_ROLE_MODIFIER}\s+|{_ORDINAL_LIST}\s+)*"
# A second capacity: after a slash, or after "and" only when "Counterclaim" follows, so "Appellant and Respondent" stays out.
_ROLE_SECOND = (rf"(?:\s*/\s*|\s+and\s+(?=(?:{_ORDINAL_LIST}\s+)?Counterclaim)){_ROLE_SIDE}"
                rf"(?:{_ROLE_NOUN}|Counterclaimants?|Cross[- ](?:Appellant|Respondent|Applicant)s?)")
_ROLE_STATUS = r"(?:\s*[\(\[][^\)\]/]*[\)\]]?)?"  # "(Discontinued)", "[Struck out]"; may be left open
_CROSS_ROLE_SUFFIX = r"(?:\s+and\s+Cross[- ](?:Appellant|Respondent|Applicant)s?)"

ROLE = re.compile(
    rf"^(?:(?P<ordinals>{_ORDINAL_LIST})\s+)?(?:{_ROLE_MODIFIER}\s+(?:{_ORDINAL_LIST}\s+)?)*"
    rf"(?P<noun>{_ROLE_NOUN})"
    rf"(?:\s+{_ROLE_NOUN})?{_ROLE_STATUS}(?:{_ROLE_SECOND})?{_ROLE_STATUS}(?:\s*&\s*Ors?)?{_CROSS_ROLE_SUFFIX}?"
    r"(?P<qualifier>\s+in\s+(?!person\b)\S.*)?$", re.I
)
"""A whole role line. Groups: `ordinals`, `noun` (the first noun), and `qualifier` (" in CP17/01"). "in person" is counsel wording, not a qualifier."""

ORDINAL_WORD = re.compile(_ORDINAL_WORD, re.I)
"""One ordinal word, for splitting the `ordinals` group of `ROLE` into its words."""
ROLE_NOUN_ONLY = re.compile(rf"^{_ROLE_NOUN}$", re.I)
"""A line that is only a role noun: the last half of a role that wrapped."""
