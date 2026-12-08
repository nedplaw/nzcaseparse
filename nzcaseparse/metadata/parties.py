"""Reads the parties and their roles from the front matter: the BETWEEN / AND, Re and IN THE MATTER blocks."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from re import Match

from ..layout import Line
from .headings import looks_all_caps
from .labels import LABEL
from .party_lines import push_name_line, synthetic_line, synthetic_span
from .party_names import (
    applicant_name, application_by_name, party_key, singular_role_noun, split_fused_name_group)
from .patterns import PAPERS_NOTE
from .roles import ORDINAL_WORD, ROLE, ROLE_NOUN_ONLY

PARTY_KEYWORD = re.compile(r"^(AND\s+BETWEEN|BETWEEN|AND)\b\s*(.*)$", re.I)
RE_KEYWORD = re.compile(r"^RE\b\s*(.*)$", re.I)
EX_PARTE_KEYWORD = re.compile(r"^EX PARTE\b\s*(.*)$", re.I)
UNDER_KEYWORD = re.compile(r"^UNDER\b", re.I)
MATTER_CLAUSE = re.compile(r"^(?:AND\s+)?IN THE (?P<kind>MATTER|ESTATE)\b(?:\s+OF\b)?\s*(?P<rest>.*)$", re.I)
_APPLICATION_BY_PREFIX = re.compile(r"^(?:an?\s+)?(?:originating\s+)?Applications?\s+by\s+", re.I)
_ROLE_QUALIFIER_TAIL = re.compile(r"^[a-z]+(?:\s+[a-z]+){0,3}$")  # "application", the tail of a wrapped "in ..." qualifier

# Fixed distances in points along the page: the keyword column does not scale with font size.
KEYWORD_INDENT_TOLERANCE = 20.0  # an "AND" this far right of the keyword column is part of a name
LEFT_OF_KEYWORD_MARGIN = 10.0    # a line further left than this is not party text

_NameEntry = tuple[str, str, list[Line]]  # a name, its role, and the lines the name was read from


@dataclass
class ParsedParties:
    parties: list[dict]  # {"name", "role"} per party
    lines: list[Line]  # the lines the parties were read from, names then role for each
    pending_group: list[Line]  # the name of a Re / IN THE MATTER block that no role line closed


def parse_parties(lines: list[Line]) -> ParsedParties:
    """Read the parties and their roles from the front-matter lines."""
    scan = _PartyScan(lines)
    for index, line in enumerate(lines):
        if index != scan.role_tail_index:
            scan.read_line(index, line)
    return scan.result()


@dataclass
class _PartyScan:
    lines: list[Line]
    parties: list[dict] = field(default_factory=list)
    used: list[Line] = field(default_factory=list)
    name_groups: list[list[Line]] = field(default_factory=list)  # one list of lines per party name
    in_block: bool = False
    between_started: bool = False  # the BETWEEN / AND chain has begun; a later keyword is a continuation
    keyword_x0: float | None = None  # the keyword column, measured from the first BETWEEN
    role_tail_index: int | None = None  # the last line of a wrapped role, already taken
    labels_seen: bool = False
    subject_group: list[Line] | None = None  # the name group that is an application's subject, not a party
    application_by: bool = False  # the block opened "IN THE MATTER of an application by NAME"
    imo_block: bool = False  # the open block was opened by an IN THE MATTER or IN THE ESTATE clause
    clause_x0: float | None = None  # that clause's keyword column

    def read_line(self, index: int, line: Line) -> None:
        text = line.text
        handlers = (self._under, self._matter_clause, self._keyword_line, self._re_block,
                    self._and_joins_clauses, self._ex_parte)
        if not any(handler(line, text) for handler in handlers):
            self._content_line(index, line, text)

    # -- lines that open, restart or join a block -----------------------------------

    def _under(self, line: Line, text: str) -> bool:
        """An "UNDER <Act>" line names a statute. A name still waiting for its role is wrapping, so it stays in the name."""
        if self.labels_seen or not UNDER_KEYWORD.match(text):
            return False
        if self.between_started and self.in_block and self.name_groups:
            return False
        self.in_block = False
        return True

    def _matter_clause(self, line: Line, text: str) -> bool:
        clause = None if self.labels_seen else MATTER_CLAUSE.match(text)
        if not clause or (self.in_block and self.between_started and self.name_groups):
            return False
        self.in_block, self.imo_block = True, True
        self.name_groups, self.subject_group = [], None
        self.clause_x0 = line.x0
        trailing = re.sub(r"^of\s+", "", clause.group("rest"), flags=re.I)
        without_prefix = _APPLICATION_BY_PREFIX.sub("", trailing)
        self.application_by = without_prefix != trailing
        trailing = without_prefix
        is_subject = clause.group("kind").upper() == "ESTATE" or (bool(trailing) and trailing[0].islower())
        if trailing:
            self.name_groups.append([synthetic_line(line, trailing)])
            if is_subject:
                self.subject_group = self.name_groups[0]
        return True

    def _keyword_line(self, line: Line, text: str) -> bool:
        keyword = PARTY_KEYWORD.match(text)
        if self.labels_seen or not keyword:
            return False
        is_between = keyword.group(1).upper().endswith("BETWEEN")
        at_keyword_column = self.keyword_x0 is not None and line.x0 <= self.keyword_x0 + KEYWORD_INDENT_TOLERANCE
        if not (is_between or at_keyword_column):
            return False
        if is_between:
            self.keyword_x0 = line.x0
        self.in_block, self.imo_block = True, False
        if not self.between_started:  # BETWEEN / AND wins over an earlier Re block
            self.parties, self.used = [], []
            self.between_started = True
        self.name_groups = []
        self._start_name(line, keyword.group(2))
        return True

    def _re_block(self, line: Line, text: str) -> bool:
        """With no block open, only a Re line means anything; every other line is skipped."""
        if self.in_block:
            return False
        match = RE_KEYWORD.match(text)
        if match:
            self.in_block, self.imo_block = True, False
            self.name_groups = []
            self._start_name(line, match.group(1))
        return True

    def _and_joins_clauses(self, line: Line, text: str) -> bool:
        """With no BETWEEN, an "AND" at the clause's own keyword column starts a new name."""
        keyword = PARTY_KEYWORD.match(text)
        if not (self.imo_block and not self.between_started and keyword and not self.labels_seen
                and keyword.group(1) == "AND" and self.clause_x0 is not None
                and line.x0 <= self.clause_x0 + KEYWORD_INDENT_TOLERANCE):
            return False
        self._start_name(line, keyword.group(2))
        return True

    def _ex_parte(self, line: Line, text: str) -> bool:
        """Everything read since the block opened was the application's subject; the applicant follows "EX PARTE"."""
        match = None if self.between_started else EX_PARTE_KEYWORD.match(text)
        if not match:
            return False
        self.name_groups = []
        self._start_name(line, match.group(1))
        return True

    def _start_name(self, line: Line, trailing: str) -> None:
        if trailing:
            self.name_groups.append([synthetic_line(line, trailing)])

    # -- a line inside a block -------------------------------------------------------

    def _content_line(self, index: int, line: Line, text: str) -> None:
        role = self._find_role(index, text)
        if role is not None:
            self._close_with_role(index, line, *role)
        elif LABEL.match(text):
            self.in_block = False
            self.labels_seen = True  # the label block follows the parties and never reopens one
        elif PAPERS_NOTE.match(text):
            return
        elif self.keyword_x0 is not None and line.x0 < self.keyword_x0 - LEFT_OF_KEYWORD_MARGIN:
            return
        else:
            push_name_line(self.name_groups, line)

    def _find_role(self, index: int, text: str) -> tuple[Match, int | None] | None:
        """The role this line completes, and the index of the next line if the role wrapped onto it."""
        match = ROLE.match(text)
        if match:
            return match, None
        if index + 1 < len(self.lines):
            following = self.lines[index + 1].text
            if ROLE_NOUN_ONLY.match(following):
                match = ROLE.match(f"{text} {following}")
                if match:
                    return match, index + 1
        return None

    def _close_with_role(self, index: int, line: Line, match: Match, wrapped_tail: int | None) -> None:
        role_lines, role_text = self._role_lines_and_text(index, line, match, wrapped_tail)
        if self.subject_group is not None and len(self.name_groups) > 1 and self.name_groups[0] is self.subject_group:
            self.name_groups = self.name_groups[1:]
        self.subject_group = None
        entries = self._entries(match, role_text)
        if self.imo_block:
            entries = [(application_by_name(name) or (applicant_name(name) if self.application_by else name), role, group)
                       for name, role, group in entries]
        self.application_by = False
        self._record(entries, role_lines)
        self.name_groups = []

    def _role_lines_and_text(self, index: int, line: Line, match: Match, wrapped_tail: int | None) -> tuple[list[Line], str]:
        role_lines = [line]
        if wrapped_tail is not None:
            role_lines.append(self.lines[wrapped_tail])
            self.role_tail_index = wrapped_tail
        role_text = match.group(0)
        following = self.lines[index + 1].text if index + 1 < len(self.lines) else ""
        # An "in ..." qualifier can wrap onto a lower-case tail, or end on "and" with a second role next.
        if match.group("qualifier") and (_ROLE_QUALIFIER_TAIL.match(following)
                                         or (role_text.endswith(" and") and ROLE.match(following))):
            role_text = f"{role_text} {following}"
            role_lines.append(self.lines[index + 1])
            self.role_tail_index = index + 1
        return role_lines, role_text

    def _entries(self, match: Match, role_text: str) -> list[_NameEntry]:
        """One entry per name group. A compound role ("Second and Third Appellants") gives each name its own ordinal."""
        ordinals = ORDINAL_WORD.findall(match.group("ordinals") or "")
        noun = singular_role_noun(match.group("noun"))
        groups = self.name_groups
        if len(ordinals) > 1 and len(groups) == 1:
            segments = split_fused_name_group(groups[0], len(ordinals))
            if segments:
                return [(segment, f"{ordinal} {noun}", groups[0]) for segment, ordinal in zip(segments, ordinals)]
        if len(ordinals) > 1 and len(groups) == len(ordinals):
            return [(_joined(group), f"{ordinal} {noun}", group) for group, ordinal in zip(groups, ordinals)]
        return [(_joined(group), role_text, group) for group in groups]

    def _record(self, entries: list[_NameEntry], role_lines: list[Line]) -> None:
        """Add each new party, and the lines it was read from (a group split into several parties counts once)."""
        keys = {party_key(party) for party in self.parties}
        seen_groups: set[int] = set()
        for name, role, group in entries:
            entry = {"name": name, "role": role}
            if party_key(entry) not in keys:  # a consolidated appeal repeats its parties
                self.parties.append(entry)
                keys.add(party_key(entry))
            if id(group) not in seen_groups:
                seen_groups.add(id(group))
                self.used.extend(group)
        if self.name_groups:
            self.used.extend(role_lines)

    # -- the end of the lines -----------------------------------------------------------

    def result(self) -> ParsedParties:
        if self.imo_block and self.name_groups:
            group_lines = [line for group in self.name_groups for line in group]
            text = " ".join(line.text for line in group_lines)
            applicant = application_by_name(text) or (applicant_name(text) if self.application_by else None)
            if applicant and looks_all_caps(applicant.split()[-1].strip(",.;:()")):
                return ParsedParties(self.parties, self.used, [synthetic_span(group_lines, applicant)])
            if self.subject_group is not None and self.name_groups[0] is self.subject_group:
                self.name_groups = self.name_groups[1:]
        pending = self._pending_names() if not self.between_started and self.name_groups else []
        return ParsedParties(self.parties, self.used, pending)

    def _pending_names(self) -> list[Line]:
        """The lines of the unclosed block's name, up to the first line with no capitals (the relief sought)."""
        pending: list[Line] = []
        for group in self.name_groups:
            for line in group:
                if line.text and not any(c.isupper() for c in line.text):
                    return pending
                pending.append(line)
        return pending


def _joined(group: list[Line]) -> str:
    return " ".join(line.text for line in group)
