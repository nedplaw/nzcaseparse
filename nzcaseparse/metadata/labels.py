"""Defines the primary front-matter labels: "Hearing:", "Court:", "Counsel:", "Judgment:"."""
from __future__ import annotations

import re

LABEL = re.compile(
    r"^((?:Leave\s+)?Hearings?|Teleconference|Court|Coram|Bench|Counsel|Appearances?|Representation|Parties|Date\s+of\s+Judgment|"
    r"Interim\s+Judgment|Judgment\s*\(?\s*on\s+the\s+papers[^:]{0,20}|Judge?ment|Solicitors)\s*:\s*(.*)$",
    re.I,
)
"""A label line. Group 1 is the label as printed, group 2 any value on the same line."""

GENERIC_LABEL = re.compile(r"^([A-Z][A-Za-z][A-Za-z .()/No\d-]{0,40}?)\s*:\s*(.*)$")
"""A secondary label: a short title-case phrase and a colon ("Judgment (No 1):", "Further Submissions:", "Re-issue date:").
Group 1 is the label, group 2 any value on the same line. Only safe to test inside the primary label block,
because a suppression banner above it can also look like this."""

BARE_DATE_LABEL = re.compile(r"^(Judgment(?:\s*\((?i:on the papers)\))?|Hearings?)(?:\s+of\s+recall)?\s+(\d.*)$")
"""A date label printed with no colon: "Judgment 2 July 2013", "Hearing of recall 8 December 2014". The value must
start with a digit, so "Judgment for the Crown ..." is not one. Group 1 is the label, group 2 the date."""

BARE_LABEL = re.compile(r"^(Counsel|Judgment|Hearings?|Appearances?|Representation)()$")
"""A primary label printed with no colon, alone on its line. Group 2 is empty so it reads like `LABEL`."""

BARE_COUNSEL_LABEL = re.compile(r"^(Counsel)\s+(.+)$")
""""Counsel" with no colon, sharing its line with the first entry: "Counsel A J Bailey for the Applicant"."""

HEARING_LABEL_TAIL = re.compile(r"^(?:application:|\(?via\s+tele-?|conference\)?:)$", re.I)
"""The rest of a hearing label that wrapped after its date ("Hearing 14 May 2015" over "(via tele" over "conference):")."""

PRE_LABEL_DATE = re.compile(
    r"^(On\s+the\s+papers|Sentencing|Date)\s*:\s*(\d{1,2}\s+(?:January|February|March|April|May|June|July"
    r"|August|September|October|November|December)\s+\d{4})$", re.I)
"""A dated label printed under the parties, above the first primary label. Only these three, only with a full date."""

LABEL_FRAGMENT = re.compile(r"^[A-Z][A-Za-z]+(?:\s+[A-Za-z]+){0,2}$")
"""One to three words with no colon, the first capitalised: the start of a label that wraps over two lines."""

GENERIC_LABEL_LOWER = re.compile(r"^([A-Za-z][A-Za-z .()/No\d-]{0,40}?)\s*:\s*(.*)$")
"""`GENERIC_LABEL` without the capital first letter: the second line of a wrapped label can be sentence case."""
