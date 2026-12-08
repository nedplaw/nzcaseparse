"""Finding the running footer among a page's lines."""
from __future__ import annotations

import re
import statistics
from typing import Optional

from .layout import Line
from .patterns import footnote_number

_DATE = r"\d{1,2}\s+\w+\s+\d{4}"
_DATE_CLAUSE = rf"(?:\[\s*(?:{_DATE})?\s*\]|{_DATE})"  # bracketed (maybe empty) or bare

# The citation-and-date clause that ends a footer, one pattern per printed shape.
# A footnote that cites a case never ends this way, which is why the clause tells them apart.
_NEUTRAL_THEN_BRACKETED_DATE = (
    rf"\[\d{{4}}\]\s+NZ(?:SC|CA|HC|DC|FC|YC|EmpC|EnvC)\s+\d+\s+\[{_DATE}\](?!\s*[.,;:)])")
_SC_FILE_NUMBER = rf"SC(?:\s+SC)?\s*(?:(?:CIV|CRI)\s*)?\d+(?:\s*[&,]\s*\d+)*/\d{{2,4}}\s+{_DATE_CLAUSE}"
_SC_NO_FILE_NUMBER = rf"SC\s+{_DATE_CLAUSE}"
_HC_FILE_NUMBER_BRACKETED = (
    rf"HC\s+[A-Z]{{2,5}}\s+(?:CIV|CRI)[\s-]?\d{{4}}-\s?\d{{2,3}}-\s?\d+\s+\[\s*{_DATE}\s*\]\s*$")
# Older High Court footers, date not bracketed. The word before the registry must be capitalised
# (`(?-i:...)` switches off the ignore-case flag), so a footnote citing an unreported judgment is not a footer.
_HC_CIVIL_UNBRACKETED = (
    rf"(?-i:(?<=[A-Z0-9\"”']\s)(?:HC\s+[A-Z]{{2,5}}|(?<!HC\s)[A-Z]{{2,5}})\s+(?:CIV|CRI)\s*[-.]?\s*"
    rf"\d{{4}}[\s-]+\d{{2,3}}[\s-]+\d+\s+{_DATE}\s*$)")
_HC_CRIMINAL_UNBRACKETED = rf"(?-i:(?<=[A-Z]\s)HC\s+[A-Z]{{2,5}}\s+[A-Z]\d+(?:/\d+)?\s+{_DATE}\s*$)"
_HC_NEUTRAL_UNBRACKETED = rf"(?-i:(?<=[A-Z]\s)\[\d{{4}}\]\s+NZHC\s+\d+\s+{_DATE}\s*$)"
_CA_FILE_NUMBER = rf"(?:(?:CA|COA)\s+|(?<=\s))CA\s?\d+/\d{{2,4}}\s+(?:\[\s*{_DATE}\s*\]|{_DATE})\s*$"

_FOOTER_CITATION = "(?:" + "|".join([
    _NEUTRAL_THEN_BRACKETED_DATE, _SC_FILE_NUMBER, _SC_NO_FILE_NUMBER, _HC_FILE_NUMBER_BRACKETED,
    _HC_CIVIL_UNBRACKETED, _HC_CRIMINAL_UNBRACKETED, _HC_NEUTRAL_UNBRACKETED, _CA_FILE_NUMBER,
]) + ")"

FOOTER_SIGNATURE = re.compile(r".+\sv\s.+" + _FOOTER_CITATION, re.I)
"""A footer on one line: a case name with " v ", then the citation clause."""

FOOTER_SIGNATURE_ANY = re.compile(r"(?:.+\sv\s)?.*" + _FOOTER_CITATION, re.I)
"""A footer that may wrap over several lines or have no " v ": the citation clause is what counts."""

REGISTRY_FOOTER = re.compile(r"\b(?:SC|CA)(?:\s+(?:CIV|CRI))?\s*\d+\s*/\s*\d{4}\s+\[\d{1,2}\s+[A-Za-z]+\s+\d{4}\]\s*$")
"""The running footer of the pre-2013 templates, which prints the registry number where later ones print the neutral
citation ("SYMONS v WILTSHIRE INVESTMENTS LIMITED SC 92/2011 [16 October 2012]"). Searched, not matched: it ends the line."""

_GAP_RATIO = 1.2  # a gap above the run wider than this times the run's own line gap ends the run
_MAX_LINES = 3
_MAX_LINES_CAPITALS = 6  # past _MAX_LINES a line joins only if it is all capitals
_MIN_CAPITAL_LETTERS = 5


def match_footer_run(lines: list[Line]) -> Optional[tuple[list[Line], str]]:
    """The running footer, as the run of lines at the end of `lines` (top to
    bottom, bottom of a page) whose text matches `FOOTER_SIGNATURE_ANY`.
    Returns (lines, joined text), or None."""
    if not lines:
        return None
    run = [lines[-1]]
    index = len(lines) - 2
    while index >= 0 and len(run) < _MAX_LINES_CAPITALS:
        candidate = lines[index]
        if not _joins_run(run, candidate, _line_gap(candidate, run[0])):
            break
        run.insert(0, candidate)
        index -= 1
    return _if_footer(run)


def match_leading_footer_run(lines: list[Line]) -> Optional[tuple[list[Line], str]]:
    """The mirror of `match_footer_run`: the running footer as the run of lines at the start of `lines`, for a footer
    that wrapped and repeats at the top of a continuation page. Returns (lines, joined text), or None."""
    if not lines:
        return None
    run = [lines[0]]
    index = 1
    while index < len(lines) and len(run) < _MAX_LINES_CAPITALS:
        candidate = lines[index]
        if not _joins_run(run, candidate, _line_gap(run[-1], candidate)):
            break
        run.append(candidate)
        index += 1
    return _if_footer(run)


def _if_footer(run: list[Line]) -> Optional[tuple[list[Line], str]]:
    text = re.sub(r"\s+", " ", " ".join(ln.text.strip() for ln in run)).strip()
    return (run, text) if FOOTER_SIGNATURE_ANY.search(text) else None


def strip_footer_lines(lines: list[Line]) -> list[Line]:
    """`lines` without the running footer: the matched run, and any other line
    that matches the one-line signature on its own."""
    match = match_footer_run(lines)
    excluded = {id(ln) for ln in match[0]} if match else set()
    return [ln for ln in lines if id(ln) not in excluded and not FOOTER_SIGNATURE.search(ln.text)]


def _joins_run(run: list[Line], candidate: Line, gap: float) -> bool:
    if _opens_a_footnote(candidate):
        return False
    if len(run) >= _MAX_LINES and not _all_capitals(candidate.text):
        return False
    typical = _typical_gap(run)
    return typical > 0 and gap <= typical * _GAP_RATIO


def _typical_gap(run: list[Line]) -> float:
    """The run's own line-to-line gap: the median, or its magnitude when tight
    wrapped lines overlap. A single line uses its own height."""
    if len(run) >= 2:
        median = statistics.median(_line_gap(upper, lower) for upper, lower in zip(run, run[1:]))
        return abs(median)
    return run[0].bbox[3] - run[0].bbox[1]


def _line_gap(a: Line, b: Line) -> float:
    """Vertical gap between two lines, whichever is passed first."""
    upper, lower = (a, b) if a.bbox[1] <= b.bbox[1] else (b, a)
    return lower.bbox[1] - upper.bbox[3]


def _opens_a_footnote(line: Line) -> bool:
    """A footnote number followed by more text on the same line."""
    return len(line.elements) >= 2 and footnote_number(line.elements[0].text) is not None


def _all_capitals(text: str) -> bool:
    letters = [c for c in text if c.isalpha()]
    return len(letters) >= _MIN_CAPITAL_LETTERS and all(c.isupper() for c in letters)
