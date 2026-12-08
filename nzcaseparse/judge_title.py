"""A judgment's title line recognised by its shape: a decision word, "OF" or "BY", then a judge."""
from __future__ import annotations

import re

_WORD = r"[A-Z\[\]()\-.&,/'’0-9]+"
_NOT_IN_LEAD = r"(?:THE|A|AN|AGAINST|FROM|OF|TO|IN|ON|FOR|BY|AT|WITH)"  # never before the decision word in a real title
_LEAD_WORD = rf"(?!{_NOT_IN_LEAD}\b){_WORD}"
_DECISION_WORD = r"(?:JUDGE?MENTS?|RULINGS?|DECISIONS?|SENTENC(?:E|ING)|VERDICTS?|REASONS|NOTES|REMARKS|DIRECTIONS|ORDERS)"
_NAME = r"[A-Z][A-Za-z'’\-.]*"
_JUDGE = (rf"((?:(?:ASSOCIATE\s+)?JUDGE|JUSTICE|MASTER)\s+{_NAME}(?:\s+{_NAME}){{0,4}}"
          rf"|{_NAME}(?:\s+{_NAME}){{0,3}}\s+(?:JJ|J|CJ|P))")
_BEFORE_JUDGE = rf"(?:{_LEAD_WORD}\s+){{0,5}}?{_DECISION_WORD}\b(?:\s+{_WORD}){{0,7}}?"

TITLE = re.compile(rf"^{_BEFORE_JUDGE}\s+(?:OF|BY)\s+{_JUDGE}\.?$")
"""A whole title line. Group 1 is the judge. Case sensitive: real titles are in capitals."""

OPENING = re.compile(rf"^(?={_BEFORE_JUDGE}\s+(?:OF|BY)\s+{_JUDGE}\.?$)")
"""Matches, with no text, at the start of a whole title line: the test of a line that opens a title."""

TITLE_START = re.compile(rf"^{_BEFORE_JUDGE}\s+(?:OF|BY)$")
"""A title cut at the end of its line, "JUDGMENT OF", before the judge on the next."""


class FirstMatch:
    """Acts like a compiled pattern for `.match()`: the first of its patterns that matches wins."""

    def __init__(self, *patterns: "re.Pattern[str]") -> None:
        self._patterns = patterns

    def match(self, text: str):
        for pattern in self._patterns:
            m = pattern.match(text)
            if m:
                return m
        return None
