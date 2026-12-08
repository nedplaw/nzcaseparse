"""Defines common patterns for the front matter that more than one metadata module needs."""
from __future__ import annotations

import re

# "IN THE SUPREME COURT OF NEW ZEALAND". `COURT(?=OF\b)` also takes the 2015 template's "COURTOF".
# The second alternative is the lower courts' line, which has no "NEW ZEALAND".
COURT_LINE = re.compile(
    r"IN THE\b.*\bCOURT(?:\b|(?=OF\b)).*NEW ZEALAND|(?-i:^\s*IN THE (?:DISTRICT|FAMILY|YOUTH|ENVIRONMENT) COURT\b)", re.I)

# A neutral citation: "[2013] NZSC 48". The Privy Council's is accepted because a judgment cites it.
NEUTRAL_CITATION = re.compile(r"\[\d{4}\]\s+(?:NZ(?:SC|CA|HC|DC|FC|YC|EmpC|EnvC)|UKPC)\s+\d+")

# The lead of a publication-restriction notice printed above the court line on page 1.
SUPPRESSION_LEAD = re.compile(r"^(?:NOTE\s*:|ORDER\s+PROHIBITING\s+PUBLICATION\b)", re.I)

# A neutral citation whose year is misprinted short ("[200] NZCA 375"), which would read as a paragraph marker.
MISPRINTED_CITE = re.compile(r"^\[\d{1,3}\]\s+NZ(?:SC|CA|HC)\b")

# A decision on the papers, as a whole line or label value: "On the papers", "(Determined on the papers)".
PAPERS_NOTE = re.compile(
    r"^(?:In\s+Chambers\s+)?\(?\s*(?:Determined\s+)?on\s+(?:the\s+)?papers(?:\s+at\s+[A-Z][A-Za-z ]+?)?\s*\)?\s*[.:]?$",
    re.I)

# The High Court's "<CITY> REGISTRY" line under the court name. `\s` tolerates the double space in "CHRISTCHURCH  REGISTRY".
REGISTRY_LINE = re.compile(r"^[A-Z][A-Z\s]*\sREGISTRY$")

# A date alone on a line: "3 June 2015".
BARE_DATE = re.compile(r"^\d{1,2}\s+[A-Z][a-z]+\s+\d{4}$")

# The suffixes that end a judge's name: "Glazebrook J", "Winkelmann CJ", "Ellen France and Williams JJ", "Kós P".
JUDGE_SUFFIXES = frozenset({"CJ", "JJ", "J", "P"})

# A run of dots (or ellipsis characters) after a name, leading to a page or paragraph number.
DOT_LEADER_TAIL = re.compile(r"[.…]{2,}\s*$")

# A table of contents' "Para No" column header, and the same header cut short or split over rows ("Para", "No",
# "Paragraph" over "Number"). The second is only safe where the row is known to be in the pinpoint column: a body
# line reading just "No." is prose.
TOC_COLUMN_HEADER = re.compile(r"^Para\s*No\.?$", re.I)
TOC_COLUMN_HEADER_ROW = re.compile(r"^(?:Para(?:\s+Nos\.?)?|No\.?|Paragraph(?:\s+(?:Number|No\.?))?|Number)$", re.I)

# A row's paragraph number: "[8]", or "[8](a)" for a lettered sub-paragraph, which is recorded as "8".
TOC_ENTRY_NUMBER = re.compile(r"^\[(\d+)\](?:\([a-z]{1,4}\))?$")
# The same number at the end of a whole line, for a row printed as one span: heading, leader dots or ellipsis, then "[n]".
TOC_ENTRY_NUMBER_FUSED = re.compile(r"[.…\s]*\[(\d+)\]$")

# The second line of a running footer whose case name wrapped: "[19 December 2025]".
TOC_FOOTER_DATE_FRAGMENT = re.compile(r"^\[\d{1,2}\s+\w+\s+\d{4}\]\.?$", re.I)
