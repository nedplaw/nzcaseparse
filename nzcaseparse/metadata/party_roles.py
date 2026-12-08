"""Finds the parties that printed no role and fills the role in from the words of the Counsel block."""
from __future__ import annotations

import re
from dataclasses import dataclass

from ..layout import Line
from .bare_v_parties import parse_bare_v_parties
from .model import Metadata
from .parties import MATTER_CLAUSE, ParsedParties

# The role words a counsel line can name ("for Appellant", "for Crown", "Applicant in person").
_COUNSEL_ROLE_WORD = re.compile(
    r"\b(Appellants?|Applicants?|Respondents?|Referrers?|Crown|Plaintiffs?|"
    r"Defendants?|Interveners?|Interested Part(?:y|ies)|Judgment (?:Creditor|Debtor)s?)\b",
    re.I)
_CROWN_NAMES = ("THE KING", "THE QUEEN", "R")


@dataclass
class RolesToFill:
    """Which parties printed no role: those before `boundary` are the first side, the rest the second."""
    boundary: int
    side_one: bool
    side_two: bool


def find_parties_needing_roles(lines: list[Line], parsed: ParsedParties) -> tuple[list[dict], list[Line], RolesToFill | None]:
    """The parties, the lines they came from, and which sides still need a role.

    The keyword parser's parties are used when it found any. Otherwise a pending group (a Re or IN THE MATTER
    name that no role line closed) is one party with no role, and with no pending group either, the parties
    are the two sides of a bare "v" caption."""
    if parsed.parties:
        return parsed.parties, parsed.lines, None
    if parsed.pending_group:
        name = " ".join(line.text for line in parsed.pending_group)
        return [{"name": name, "role": ""}], list(parsed.pending_group), RolesToFill(1, True, False)
    bare_v = parse_bare_v_parties(lines)
    roles = RolesToFill(bare_v.side_one_count, bare_v.side_one_role_missing, bare_v.side_two_role_missing)
    return bare_v.parties, bare_v.lines, roles if roles.side_one or roles.side_two else None


def fill_roles_from_counsel(md: Metadata, lines: list[Line], roles: RolesToFill | None) -> None:
    """Fill in the missing roles of `md`'s parties, in place, from its counsel field.

    A High Court file with a criminal number (CRI-...) defaults the second side to Defendant when the Crown is
    first. A caption with an IN THE MATTER clause defaults the first side to Applicant, otherwise to Appellant."""
    parties = md.fields.get("parties")
    if roles is None or parties is None:
        return
    counsel = md.fields.get("counsel")
    court = md.fields.get("court")
    numbers = md.fields["file_number"].value if "file_number" in md.fields else []
    criminal = (court is not None and "HIGH COURT" in str(court.value).upper()
                and any(number.upper().startswith("CRI") for number in numbers))
    in_the_matter = any(MATTER_CLAUSE.match(line.text) for line in lines)
    backfill_party_roles(parties.value, roles, counsel.value if counsel else [], criminal=criminal,
                         side_one_default="Applicant" if in_the_matter else "Appellant")


def backfill_party_roles(parties: list[dict], roles: RolesToFill, counsel_lines: list[str],
                         criminal: bool = False, side_one_default: str = "Appellant") -> None:
    """Set `role` in place on each side that needs one, from the role words in the counsel lines.

    The distinct role words are taken in order of first appearance. Side one takes the first and side two the
    next, skipping the role the other side already has. A side the counsel lines cannot fill gets a default and
    `role_inferred: True`, so a guessed role is never mistaken for a printed one."""
    known = _known_role_key(parties, roles)
    candidates = [word for word in _distinct_counsel_roles(counsel_lines) if known is None or word[1] != known]
    if roles.side_one:
        _assign(parties[:roles.boundary], candidates[0][0] if candidates else side_one_default, inferred=not candidates)
    if roles.side_two:
        pool = candidates[1:] if roles.side_one and candidates else candidates
        default = _second_side_default(parties, roles.boundary, criminal)
        _assign(parties[roles.boundary:], pool[0][0] if pool else default, inferred=not pool)


def _distinct_counsel_roles(counsel_lines: list[str]) -> list[tuple[str, str]]:
    """Each role word the counsel lines name, as printed and as a comparison key, in order of first appearance."""
    distinct: list[tuple[str, str]] = []
    seen: set[str] = set()
    for line in counsel_lines:
        for match in _COUNSEL_ROLE_WORD.finditer(line):
            key = _role_key(match.group(0))
            if key not in seen:
                seen.add(key)
                distinct.append((match.group(0), key))
    return distinct


def _role_key(text: str) -> str:
    """A role word lowercased and made singular, so "Appellants" and "Appellant" compare equal."""
    lowered = text.strip().lower()
    if lowered.startswith("interested part"):
        return "interested party"
    return lowered.rstrip("s")


def _known_role_key(parties: list[dict], roles: RolesToFill) -> str | None:
    """The key of the role the side that printed one already has, taken from its first party."""
    if not roles.side_one and parties[:roles.boundary]:
        role = parties[0]["role"]
    elif not roles.side_two and parties[roles.boundary:]:
        role = parties[roles.boundary]["role"]
    else:
        return None
    return _role_key(role)


def _second_side_default(parties: list[dict], boundary: int, criminal: bool) -> str:
    crown_first = bool(parties[:boundary]) and (
        _role_key(parties[0]["role"]) == "crown" or parties[0]["name"].upper() in _CROWN_NAMES)
    return "Defendant" if criminal and crown_first else "Respondent"


def _assign(side: list[dict], role: str, inferred: bool) -> None:
    for party in side:
        party["role"] = role
        party["role_backfilled"] = True  # the party block printed no role: it came from the counsel lines or a default
        if inferred:
            party["role_inferred"] = True
