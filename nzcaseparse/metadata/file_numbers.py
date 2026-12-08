"""Defines how a judgment's own file numbers are found among its front-matter lines."""
from __future__ import annotations

import re
from collections.abc import Iterator

from ..layout import Line
from .labels import LABEL
from .patterns import NEUTRAL_CITATION
from .regions import without_suppression_banner

# A registry number, as the court prints it. Spacing is loose because the templates differ.
_FILE_NUMBER = re.compile(r"""
      \b(?:SC|CA|CIV|CRI)               # court prefix
      (?:[\s-]+(?:UR|MA|CIV|CRI))?      # infix: "SC MA 6/2021", "SC CRI 17/2004"
      [\s-]*\d+                         # number, possibly spaced from the prefix
      \s*/{1,2}\s*\d+\b                 # "/year", with a space before it or a doubled slash
    | \b(?:CIV|CRI|SF)[\s-]\d{4}-\d{2,3}-\d+\b    # High Court: "CIV-2018-404-2883", "SF 2017-463-2"
    | \bD\s*/\s*No\s+\d+\b                       # High Court miscellaneous number: "D/No 5210"
    | \bFAM[\s-]\d{4}-\d{2,3}-\d+\b              # Family Court: "FAM-2018-019-000332"
    | \bENV[\s-]\d{4}-[A-Z]{3}-\d+\b             # Environment Court: "ENV-2022-AKL-000012"
    | \bAP-\d{8,}\b                              # Maori Appellate Court: "AP-20230000019833"
    | \bCJ\s*\d+\s*/\s*\d{4}\b                   # Chief Judge's file: "CJ 12/2024"
    | \bCJ\s*\d{4}\s*/\s*\d+\b                   # the same, year first: "CJ 2020/46"
    | \bA\d{10,}\b                               # Maori Land Court: "A20200010733"
    | \b(?:EMPC|ARC)\s*\d+\s*/\s*\d{4}\b          # Employment Court: "EMPC 401/2023"
    """, re.VERBOSE)

# Two numbers under one year ("SC 30 & 32/2005"), and a range ("SC 112-113/2025", plain, en or em dash).
_SHARED_YEAR = re.compile(r"\b(SC|CA|CIV|CRI)\s+(\d+)\s*&\s*(\d+)/(\d+)\b")
_RANGE = re.compile(r"\b(SC|CA|CIV|CRI)\s+(\d+)\s*[-–—]\s*(\d+)/(\d+)\b")

# A number alone on its line, with no court prefix: "90/2008". Only trusted beside the neutral citation.
_BARE_NUMBER = re.compile(r"^\s*(\d{1,4})\s*/{1,2}\s*((?:19|20)\d{2})\s*$")

# "FROM" ends the text before a number that belongs to the case being referred, not to this judgment.
REFERENCE_LEAD = re.compile(r"\bFROM\s*$", re.I)

# Numbers that refer to other proceedings: a lower-court file in brackets under the parties
# ("(CA431/2022 AND CA452/2022)", which can wrap over lines), or one in a suppressed party's name ("K (CA 644/2008)").
_NUMBER_IN_BRACKETS = r"(?:SC|CA|CIV|CRI)\s*\d+\s*/{1,2}\s*\d+"
_NAME_SUFFIX_NUMBER = re.compile(rf"(?<=[A-Za-z])\s*\(\s*{_NUMBER_IN_BRACKETS}\s*\)")
_CLOSED_GROUP = re.compile(r"\((?=[^()]*\bCA\s*\d+\s*/\s*\d{4})[^()]*\)")
_OPEN_GROUP = re.compile(r"\((?=[^()]*\bCA\s*\d+\s*/\s*\d{4})[^()]*$")
_MAX_GROUP_LINES = 8  # a bracket still open after this many lines is not a group of numbers

_COURT_PREFIX_WORD = re.compile(r"\b(?:SC|CA|CIV|CRI|UR|MA)\b", re.I)

_COUNSEL_LABELS = {"counsel", "appearances", "appearance", "representation"}


def own_file_numbers(text: str) -> Iterator[str]:
    """The file numbers in `text`, each in one form. A shared-year shorthand gives two numbers and a range
    stays one string. A number that follows "FROM" is left out."""
    for match in _SHARED_YEAR.finditer(text):
        if REFERENCE_LEAD.search(text[:match.start()]):
            continue
        prefix, first, second, year = match.groups()
        yield f"{prefix} {first}/{year}"
        yield f"{prefix} {second}/{year}"
    for match in _RANGE.finditer(text):
        if REFERENCE_LEAD.search(text[:match.start()]):
            continue
        prefix, start, end, year = match.groups()
        yield f"{prefix} {start}-{end}/{year}"
    for match in _FILE_NUMBER.finditer(text):
        if REFERENCE_LEAD.search(text[:match.start()]):
            continue
        yield re.sub(r"\s+", " ", re.sub(r"\s*/+\s*", "/", match.group(0))).strip()


def strip_reference_numbers(text: str, in_group: bool) -> tuple[str, bool]:
    """`text` without the numbers that refer to other proceedings, and whether a bracket is still open at its end.

    `in_group` says a bracket holding lower-court numbers was open at the end of the line before."""
    if in_group:
        if ")" not in text:
            return "", True
        text, in_group = text[text.index(")") + 1:], False
    text = _NAME_SUFFIX_NUMBER.sub("", text)
    text = _CLOSED_GROUP.sub(" ", text)
    opened = _OPEN_GROUP.search(text)
    if opened:
        return text[:opened.start()], True
    return text, False


def file_number_region(lines: list[Line], court_index: int | None) -> list[Line]:
    """The lines where the judgment's own number can be printed.

    Left out: a suppression banner above the court line and everything from the Counsel label down,
    both of which name numbers of other proceedings. With no court line, every line."""
    if court_index is None:
        return lines
    region = without_suppression_banner(lines, court_index)
    counsel = next((i for i, line in enumerate(region) if _is_counsel_label(line.text)), None)
    return region if counsel is None else region[:counsel]


def _is_counsel_label(text: str) -> bool:
    match = LABEL.match(text)
    return bool(match) and match.group(1).lower() in _COUNSEL_LABELS


def find_file_numbers(region: list[Line]) -> list[tuple[str, Line]]:
    """The judgment's own file numbers in `region`, each with the line it was first printed on."""
    found: list[tuple[str, Line]] = []
    in_group, group_start = False, 0
    previous_text: str | None = None
    for index, line in enumerate(region):
        was_open = in_group
        scan_text, in_group = strip_reference_numbers(line.text, in_group)
        if in_group and not was_open:
            group_start = index
        elif in_group and index - group_start > _MAX_GROUP_LINES:
            in_group = False
        wraps_from_reference = previous_text is not None and bool(REFERENCE_LEAD.search(previous_text))
        candidates = list(_bare_number_beside_citation(region, index))
        candidates += [number for number in own_file_numbers(scan_text)
                       if not (wraps_from_reference and line.text.startswith(number))]
        for number in candidates:
            if all(number != known for known, _ in found):  # a consolidated appeal repeats its numbers
                found.append((number, line))
        previous_text = line.text
    return found


def _bare_number_beside_citation(region: list[Line], index: int) -> Iterator[str]:
    """The number on line `index` when it has no court prefix and a neutral citation is on the line above or below."""
    match = _BARE_NUMBER.match(region[index].text)
    if match and any(0 <= j < len(region) and NEUTRAL_CITATION.search(region[j].text) for j in (index - 1, index + 1)):
        yield f"{match.group(1)}/{match.group(2)}"


def is_name_plus_file_number(text: str) -> bool:
    """True when `text` has letters before its first file number: a suppressed party printed as an initial and
    an earlier registry number ("K (CA 644/2008)"). That is the party's name and not court-heading furniture."""
    starts = [match.start() for pattern in (_FILE_NUMBER, _SHARED_YEAR, _RANGE) for match in pattern.finditer(text)]
    if not starts:
        return False
    lead = _COURT_PREFIX_WORD.sub("", text[:min(starts)])  # "SC CRI 17/2004" puts a court prefix before the match
    return any(char.isalpha() for char in lead)
