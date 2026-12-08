"""The run of printed lines the tag loop is collecting into one section heading, and the headings it has closed."""
from __future__ import annotations

from ..elements import BBox
from ..layout import Line
from .heading_record import heading_record
from .heading_shape import line_in_banner

HEADING_LEFT_EDGE_TOLERANCE = 1.0  # points; a wrapped heading's lines share one left edge


def caps_then_mixed(previous: str, current: str) -> bool:
    """True when an all-capitals line is followed by one that is not. A wrapped capitals heading stays in capitals,
    so these are two headings."""
    return _is_all_caps(previous) and not _is_all_caps(current)


def _is_all_caps(text: str) -> bool:
    letters = [char for char in text if char.isalpha()]
    return len(letters) >= 3 and all(char.isupper() for char in letters)


class HeadingBuffer:
    """Collects consecutive heading lines and closes them into `headings`. `style` is the run's bold or italic
    style, and `from_structure_only` is true when the run was opened by structure alone (the table of contents
    exists but does not list the line)."""

    def __init__(self, toc_boxes: list[tuple[int, BBox]] | None = None) -> None:
        self.headings: list[dict] = []
        self.lines: list[Line] = []
        self.style: str | None = None
        self.from_structure_only = False
        self._toc_boxes = toc_boxes or []

    def in_toc(self, line: Line) -> bool:
        """True when the line is one of the table of contents' own rows, which is never a body heading."""
        return any(line_in_banner(line, box) for box in self._toc_boxes)

    def flush(self) -> None:
        """Close the run into a heading, unless every line of it is a table-of-contents row (an empty run is
        none), and empty the buffer."""
        if not all(self.in_toc(line) for line in self.lines):
            self.headings.append(heading_record(self.lines, None))
        self.lines = []
        self.style = None
        self.from_structure_only = False

    def start(self, lines: list[Line], style: str, from_structure_only: bool = False) -> None:
        """Close any open run and start a new one with `lines`."""
        self.flush()
        self.lines = list(lines)
        self.style = style
        self.from_structure_only = from_structure_only

    def add_closed(self, line: Line) -> None:
        """Close any open run, then record `line` alone as a finished heading."""
        self.flush()
        self.lines = [line]
        self.flush()

    def continues(self, line: Line, style: str) -> bool:
        """True when the line has the run's style and left edge, and does not start a new heading by going from
        capitals to mixed case: it is another line of the same wrapped heading. The buffer must hold a line."""
        return (style == self.style
                and abs(line.x0 - self.lines[-1].x0) < HEADING_LEFT_EDGE_TOLERANCE
                and not caps_then_mixed(self.lines[-1].text, line.text))

    def append(self, line: Line, from_structure_only: bool = False) -> None:
        self.lines.append(line)
        self.from_structure_only = self.from_structure_only or from_structure_only

    def set_following_paragraph(self, number: str) -> None:
        """Record `number` as the paragraph that follows every heading that has none yet."""
        for heading in self.headings:
            if heading["before_paragraph"] is None:
                heading["before_paragraph"] = number
