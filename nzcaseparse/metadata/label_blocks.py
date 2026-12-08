"""Scans the front matter for its labels and the value lines under each, keeping them as raw blocks."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from ..footer_lines import REGISTRY_FOOTER
from ..layout import Line, continues
from ..patterns import PARA_MARKER
from .headings import is_boundary
from .label_lines import prepare_label_lines
from .labels import (
    BARE_COUNSEL_LABEL, BARE_DATE_LABEL, BARE_LABEL, GENERIC_LABEL, GENERIC_LABEL_LOWER, HEARING_LABEL_TAIL, LABEL,
    LABEL_FRAGMENT, PRE_LABEL_DATE)

_DATE_LABEL_KEYS = frozenset({"hearing", "judgment"})  # their values are dates, which end where their printed lines end
_PAPERS_JUDGMENT = re.compile(r"^judgment.*papers")
_LEADING_PARENTHESIS = re.compile(r"^\(([^)]{1,40})\)")
_APPEARANCE_WORDS = ("appearance", "appearances", "representation")
_KEY_BY_LABEL = {
    "hearings": "hearing", "leave hearing": "hearing", "leave hearings": "hearing", "teleconference": "hearing",
    "appearances": "counsel", "appearance": "counsel", "representation": "counsel", "parties": "counsel",
    "coram": "court", "bench": "court",
    "date of judgment": "judgment", "interim judgment": "judgment", "judgement": "judgment",
}


@dataclass
class LabelBlock:
    """The value lines under one primary label ("hearing", "court", "counsel", "judgment"), and the
    label as printed ("Hearings", "Bench"). `label` is empty for a value printed with no label of its own."""
    values: list[str]
    lines: list[Line]
    label: str = ""


@dataclass
class SecondaryLabel:
    """A label that is not one of the primary four, such as "Judgment (No 1)", with the value lines under it."""
    label: str
    values: list[str]
    lines: list[Line]


@dataclass
class LabelScan:
    blocks: dict[str, LabelBlock] = field(default_factory=dict)
    secondary: list[SecondaryLabel] = field(default_factory=list)
    papers_in_judgment_label: bool = False  # the judgment label itself said "on the papers"


def scan_labels(lines: list[Line]) -> LabelScan:
    """Read the labels and their value lines from the front-matter lines, up to the heading or first paragraph."""
    scan = _Scan(prepare_label_lines(lines))
    for index, line in enumerate(scan.lines):
        if scan.read_line(index, line):
            break
    return scan.result()


class _Scan:
    """The loop's state. `current` is the primary block taking value lines. A secondary label does not close it,
    so `current` stays set while `open_secondary` takes the value lines instead."""

    def __init__(self, lines: list[Line]) -> None:
        self.lines = lines
        self.blocks: dict[str, LabelBlock] = {}
        self.secondary: list[SecondaryLabel] = []
        self.papers_in_judgment_label = False
        self.current: str | None = None
        self.current_word = ""  # the label word that opened `current`, lower case
        self.current_label = ""  # the same, as printed, with its spaces collapsed
        self.values: list[str] = []
        self.value_lines: list[Line] = []
        self.open_secondary: int | None = None
        self.prefix: list[str] = []  # the first line of a secondary label that wraps, until the second line arrives
        self.prefix_lines: list[Line] = []

    def result(self) -> LabelScan:
        self._flush()
        self._close_secondary()
        return LabelScan(self.blocks, self.secondary, self.papers_in_judgment_label)

    def read_line(self, index: int, line: Line) -> bool:
        """Take one line. True when the block has ended and the scan should stop."""
        text = line.text
        if self.current is not None and self._is_registry_footer(index, text):
            return False
        match = self._label_match(text)
        if match is None and self.current == "hearing" and HEARING_LABEL_TAIL.match(text):
            return False
        if match:
            self._open_label(match, line)
        elif self.current is None:
            self._dated_label_above_the_block(text, line)
        elif is_boundary(text) or PARA_MARKER.match(text):
            return True
        elif not self._secondary_label(text, line):
            self._value_line(index, text, line)
        return False

    def _is_registry_footer(self, index: int, text: str) -> bool:
        """The pre-2013 running footer is never a value. A long case name wraps it, the number and date on the next line."""
        following = self.lines[index + 1].text if index + 1 < len(self.lines) else ""
        return bool(REGISTRY_FOOTER.search(text) or (" v " in text and REGISTRY_FOOTER.search(following)))

    def _has_value(self) -> bool:
        return bool(self.values or self.value_lines)

    def _label_match(self, text: str) -> re.Match | None:
        match = LABEL.match(text)
        if match is None and self.current is not None:
            match = BARE_LABEL.match(text) or BARE_DATE_LABEL.match(text) or (
                BARE_COUNSEL_LABEL.match(text) if self.current in ("court", "hearing") else None)
            if match and self.current == "counsel" and self._has_value() and match.group(1).lower() in _APPEARANCE_WORDS:
                match = None  # "Appearance" alone inside a counsel block is a wrapped word
        if match is None and self.current is None:
            match = BARE_DATE_LABEL.match(text)
        return match

    def _label_key(self, printed: str) -> str:
        key = re.sub(r"\s+", " ", printed.lower())
        if _PAPERS_JUDGMENT.match(key):
            self.papers_in_judgment_label = True
            return "judgment"
        return _KEY_BY_LABEL.get(key, key)

    def _open_label(self, match: re.Match, line: Line) -> None:
        key = self._label_key(match.group(1))
        value = (match.group(2) or "").strip()
        if self.current == "counsel" == key and self._has_value() and match.group(1).lower() != self.current_word:
            if value:  # "Counsel:" then "Appearance:" are two labels for one list of appearances
                self.values.append(value)
                self.value_lines.append(line)
            return
        if self.current == key and self._has_value():
            self._keep_repeated_block(match.group(1))
        self._flush()
        self._close_secondary()
        self.current, self.current_word = key, match.group(1).lower()
        self.current_label = re.sub(r"\s+", " ", match.group(1))
        self.values, self.value_lines = [], []
        if value:
            self.values.append(value)
            self.value_lines.append(line)

    def _keep_repeated_block(self, printed: str) -> None:
        """The same label printed twice: keep the block about to close as a secondary entry, so the second one
        cannot overwrite it. A parenthesis opening its value names it, "(open hearing)", else it is "(repeated)"."""
        qualifier = _leading_parenthesis(self.values)
        label = f"{printed} ({qualifier})" if qualifier else f"{printed} (repeated)"
        self.secondary.append(SecondaryLabel(label, list(self.values), list(self.value_lines)))
        self.values, self.value_lines = [], []

    def _flush(self) -> None:
        if self.current and self._has_value():
            self.blocks[self.current] = LabelBlock(list(self.values), list(self.value_lines), self.current_label)

    def _close_secondary(self) -> None:
        """Stop taking value lines for the open secondary label. A first line of a wrapped label that nothing
        completed is added to the last secondary entry's value, so no text is dropped."""
        if self.prefix and self.secondary:
            self.secondary[-1].values.extend(self.prefix)
            self.secondary[-1].lines.extend(self.prefix_lines)
        self.prefix, self.prefix_lines = [], []
        self.open_secondary = None

    def _dated_label_above_the_block(self, text: str, line: Line) -> None:
        """A dated label printed under the parties, before the first primary label ("Sentencing: 21 June 2018")."""
        match = PRE_LABEL_DATE.match(text)
        if match:
            self.secondary.append(SecondaryLabel(match.group(1), [match.group(2)], [line]))

    def _secondary_label(self, text: str, line: Line) -> bool:
        match = GENERIC_LABEL.match(text) or (GENERIC_LABEL_LOWER.match(text) if self.prefix else None)
        if not match:
            return False
        label = " ".join(self.prefix + [match.group(1).strip()]).strip()
        lines = self.prefix_lines + [line]
        self.prefix, self.prefix_lines = [], []
        value = match.group(2).strip()
        self.secondary.append(SecondaryLabel(label, [value] if value else [], lines))
        self.open_secondary = len(self.secondary) - 1
        return True

    def _value_line(self, index: int, text: str, line: Line) -> None:
        following = self.lines[index + 1].text if index + 1 < len(self.lines) else ""
        wraps = _starts_a_wrapped_label(text, following)
        if not wraps and self._ends_before(line):
            return
        if self.open_secondary is not None and not wraps and not self.prefix:
            entry = self.secondary[self.open_secondary]
            entry.values.append(text)
            entry.lines.append(line)
        elif self.open_secondary is not None or wraps:
            self.prefix.append(text)
            self.prefix_lines.append(line)
        else:
            self.values.append(text)
            self.value_lines.append(line)

    def _ends_before(self, line: Line) -> bool:
        """True when a date or secondary value has already ended and `line` is not part of it.

        A wrapped value sits at single pitch. Text a blank line or a page away is something else: the running
        footer, an un-headed ground, the next page's party list. Counsel and court blocks can run over a page."""
        if self.open_secondary is not None:
            last = (self.prefix_lines or self.secondary[self.open_secondary].lines)[-1]
        elif self.current in _DATE_LABEL_KEYS and self.value_lines:
            last = self.value_lines[-1]
        else:
            return False
        return not continues(last, line)


def _starts_a_wrapped_label(text: str, following: str) -> bool:
    """True when `text` is the first line of a label that wraps: one to three words with no colon, and the next
    line completes it as a label. The next line being a label alone is not enough, since a value is routinely
    followed by the next label. A primary label next is excluded, because it wins on its own."""
    return bool(LABEL_FRAGMENT.match(text)
                and (GENERIC_LABEL.match(following) or GENERIC_LABEL_LOWER.match(following))
                and not LABEL.match(following))


def _leading_parenthesis(values: list[str]) -> str | None:
    """The text of the first "(...)" that opens one of `values`, or None."""
    for value in values:
        match = _LEADING_PARENTHESIS.match(value)
        if match:
            return match.group(1).strip()
    return None
