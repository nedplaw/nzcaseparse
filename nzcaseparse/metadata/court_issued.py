"""Defines the parser for the front matter of a court-issued judgment, built up one field group at a time."""
from __future__ import annotations

import re

from ..layout import Line
from .citation import find_neutral_citation, neutral_citation_region
from .counsel import set_counsel
from .file_numbers import file_number_region, find_file_numbers
from .judgment_date import split_judgment_date
from .label_blocks import scan_labels
from .matter import set_matter
from .label_fields import set_court_and_date_fields
from .model import Metadata
from .other_labels import set_other_labels
from .parties import parse_parties
from .party_blocks import set_party_blocks
from .party_roles import fill_roles_from_counsel, find_parties_needing_roles
from .patterns import COURT_LINE, REGISTRY_LINE
from .printed_labels import set_printed_labels

# A te reo name carries none of the punctuation of a file number or a citation.
_FILE_OR_CITATION_PUNCTUATION = re.compile(r"[0-9\[\]/]")
_PLACE_LINE = re.compile(r"^AT\s+[A-Z][A-Z' \-]*$")  # "AT ROTORUA", printed by the lower courts


def parse_court_issued(lines: list[Line]) -> Metadata:
    """Read the court, its te reo name, the file numbers, the neutral citation, the registry, the parties (BETWEEN / AND, Re, IN THE MATTER or a bare "v"), the party blocks of a consolidated appeal, the coram, the hearing and judgment dates, the counsel, the other labels and, for the Supreme Court, an IN THE MATTER clause the parties did not take, from the front-matter lines. For the Court of Appeal and the High Court the judgment date is then split into date, time and on-the-papers flag."""
    md = Metadata()
    court_index = _court_line_index(lines)
    court_line = lines[court_index] if court_index is not None else None
    md.set("court", court_line.text if court_line else None, [court_line] if court_line else None)
    te_reo_line = _te_reo_line(lines, court_index) if court_index is not None else None
    md.set("court_reo", te_reo_line.text if te_reo_line else None, [te_reo_line] if te_reo_line else None)
    numbers = find_file_numbers(file_number_region(lines, court_index))
    md.set("file_number", [number for number, _ in numbers], [line for _, line in numbers])
    citation = find_neutral_citation(neutral_citation_region(lines, court_index), court_line.text if court_line else None)
    md.set("neutral_citation", citation[0] if citation else None, [citation[1]] if citation else None)
    registry_line = next((line for line in lines if REGISTRY_LINE.match(line.text)), None)
    if registry_line is not None:  # only the High Court prints one, so its absence is not unverified
        md.set("registry", registry_line.text, [registry_line])
    parsed_parties = parse_parties(lines)
    parties, party_lines, roles_to_fill = find_parties_needing_roles(lines, parsed_parties)
    md.set("parties", parties, party_lines)
    set_party_blocks(md, lines, parsed_parties)
    scan = scan_labels(lines)
    set_court_and_date_fields(md, scan)
    set_counsel(md, scan, lines)
    set_other_labels(md, scan)
    split_judgment_date(md, scan, lines)
    set_printed_labels(md, scan)
    set_matter(md, lines, party_lines)
    fill_roles_from_counsel(md, lines, roles_to_fill)
    return md


def _court_line_index(lines: list[Line]) -> int | None:
    return next((i for i, line in enumerate(lines) if COURT_LINE.search(line.text)), None)


def _te_reo_line(lines: list[Line], court_index: int) -> Line | None:
    """The line under the court name that is its te reo translation, if there is one.

    The High Court's registry line and a lower court's place line come first and are skipped.
    The line must have no digits or citation punctuation and be bold, like the court line."""
    index = court_index + 1
    for skipped_line in (REGISTRY_LINE, _PLACE_LINE):
        if index < len(lines) and skipped_line.match(lines[index].text):
            index += 1
    if index >= len(lines):
        return None
    candidate = lines[index]
    if not _FILE_OR_CITATION_PUNCTUATION.search(candidate.text) and candidate.is_bold:
        return candidate
    return None
