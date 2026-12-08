"""The records the paragraph stage builds: a paragraph, the printed lines it was read from, and the stage's result."""
from __future__ import annotations

from dataclasses import dataclass, field

from ..elements import BBox, Element


@dataclass
class MemberLine:
    """One printed line of a paragraph. `char_start` is where its text begins in the paragraph's raw text (the
    member texts joined with newlines). `elements` are the line's own spans, empty for a line with no PDF line behind
    it. `quote_heading` marks the sub-heading of a quoted provision, which joins the adjacent quote even at body size."""
    page: int
    text: str
    bbox: BBox
    char_start: int
    size: float | None = None
    quote_heading: bool = False
    elements: list[Element] = field(default_factory=list)


@dataclass
class Paragraph:
    """A numbered paragraph. `boxes` is one `{"page", "bbox"}` union box per page. `printed_number` is what the PDF
    prints when the paragraph was renumbered. `synthetic` is true for the number 1 given to the un-numbered prose of
    a document with no numbered paragraph."""
    number: str
    pages: list[int]
    boxes: list[dict]
    text: str
    marker_ids: list[str] = field(default_factory=list)
    quotes: list[dict] = field(default_factory=list)
    italic_runs: list[dict] = field(default_factory=list)
    bold_runs: list[dict] = field(default_factory=list)
    printed_number: str | None = None
    synthetic: bool = False
    members: list[MemberLine] = field(default_factory=list, repr=False)

    def raw_text(self) -> str:
        """The member texts joined with newlines, before dehyphenating and collapsing whitespace."""
        return "\n".join(member.text for member in self.members)


@dataclass
class TagResult:
    paragraphs: list[Paragraph]
    headings: list[dict] = field(default_factory=list)
    solicitors: list[dict] = field(default_factory=list)
