"""Reads the parties of a judgment that prints "NAME", "v", "NAME" with no BETWEEN, AND or Re keyword."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from ..layout import Line
from .citation import MISPRINTED_CITATION_LINE
from .file_numbers import is_name_plus_file_number, own_file_numbers
from .labels import GENERIC_LABEL, LABEL
from .party_lines import push_name_line
from .patterns import COURT_LINE, NEUTRAL_CITATION, PAPERS_NOTE
from .roles import ROLE

BARE_V_LINE = re.compile(r"^[vV]\.?$")  # a lone "v" is never a name, which is always two or more words


@dataclass
class BareVParties:
    """The parties on either side of the "v" line, in order, with `role` empty where none was printed.

    `side_one_count` is how many of `parties` are on the first side. The two `_role_missing` flags say
    which side printed no role line, so a later stage can fill the role in from the Counsel block."""
    parties: list[dict] = field(default_factory=list)
    lines: list[Line] = field(default_factory=list)
    side_one_count: int = 0
    side_one_role_missing: bool = False
    side_two_role_missing: bool = False


def last_heading_line_index(lines: list[Line], limit: int) -> int:
    """Index in `lines[:limit]` of the last line that is court-heading furniture: the court line, a file
    number or the neutral citation. -1 if there is none. The party names start on the line after it."""
    last = -1
    for index, line in enumerate(lines[:limit]):
        text = line.text
        if (COURT_LINE.search(text) or NEUTRAL_CITATION.search(text) or MISPRINTED_CITATION_LINE.match(text)
                or (list(own_file_numbers(text)) and not is_name_plus_file_number(text))):
            last = index
    return last


def parse_bare_v_parties(lines: list[Line]) -> BareVParties:
    """Split the front matter on its first lone "v" line into the parties of each side.

    Empty when there is no "v" line, or when either side has no name."""
    v_index = next((i for i, line in enumerate(lines) if BARE_V_LINE.match(line.text)), None)
    if v_index is None:
        return BareVParties()
    first_names = lines[last_heading_line_index(lines, v_index) + 1:v_index]
    first_role_line = first_names.pop() if first_names and ROLE.match(first_names[-1].text) else None
    second_names, second_role_line = _second_side(lines[v_index + 1:])
    if not first_names or not second_names:
        return BareVParties()
    parties = _parties_of(first_names, first_role_line) + _parties_of(second_names, second_role_line)
    role_lines = [line for line in (first_role_line, second_role_line) if line is not None]
    return BareVParties(
        parties=parties,
        lines=first_names + second_names + role_lines,
        side_one_count=len(_name_groups(first_names)),
        side_one_role_missing=first_role_line is None,
        side_two_role_missing=second_role_line is None,
    )


def _second_side(lines: list[Line]) -> tuple[list[Line], Line | None]:
    """The name lines after the "v", and the role line that closed them if there was one.

    A label or a decision-on-the-papers note ends the side with no role: it is not a second defendant."""
    names: list[Line] = []
    for line in lines:
        if ROLE.match(line.text):
            return names, line
        if LABEL.match(line.text) or PAPERS_NOTE.match(line.text) or GENERIC_LABEL.match(line.text):
            break
        names.append(line)
    return names, None


def _name_groups(lines: list[Line]) -> list[list[Line]]:
    groups: list[list[Line]] = []
    for line in lines:
        push_name_line(groups, line)
    return groups


def _parties_of(name_lines: list[Line], role_line: Line | None) -> list[dict]:
    role = role_line.text if role_line else ""
    return [{"name": " ".join(line.text for line in group), "role": role, "connector": "v"}
            for group in _name_groups(name_lines)]
