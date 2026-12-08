"""The header of a block of separate reasons when it names judges: "GLAZEBROOK J", "PETERS J (dissenting)",
"TIPPING AND McGRATH JJ (DELIVERED BY TIPPING J)", or a judge list wrapped over two lines."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from ..layout import Line
from .judge_list_line import split_judge_list_line
from .judges import split_judges
from .patterns import JUDGE_SUFFIXES

INDENT_TOLERANCE = 2.0  # pt: a header sits at the body's left margin, within this

_LIST_CONTINUES = re.compile(r"(?:,|\bAND|\band)\s*$")
_HEADER_ANNOTATION = re.compile(r"\s*\(([a-z][a-z ,]*)\)\s*$")
INLINE_WRITER = re.compile(r"\s*\(\s*(?:DELIVERED|GIVEN)\s+BY\s+([^()]+?)\s*(\))?\s*$", re.I)


@dataclass
class HeaderRead:
    """What a header line says: who signed up, who wrote it when it says so itself, and a second line it took in."""
    judges: list[str]
    annotation: str | None = None
    inline_given_by: list[str] = field(default_factory=list)
    wrap_line: Line | None = None


def read_named_header(page_lines: list[Line], index: int) -> HeaderRead | None:
    """Read `page_lines[index]` as a header naming judges. The shapes are tried in order: a lower-case annotation
    after the list, an inline "(DELIVERED BY X)" writer, a bare list, and (when none of those gave a list) a list
    wrapped over this line and the next. None when the line is none of them."""
    line = page_lines[index]
    annotation = None
    inline_given_by: list[str] = []
    wrap_line = None
    annotation_match = _HEADER_ANNOTATION.search(line.text)
    writer_match = INLINE_WRITER.search(line.text)
    if annotation_match:
        judges = split_judge_list_line(line.text[:annotation_match.start()])
        annotation = annotation_match.group(1).strip() if judges else None
    elif writer_match:
        judges, inline_given_by, wrap_line = _read_inline_writer(page_lines, index, writer_match)
    else:
        judges = split_judge_list_line(line.text)
    if not judges:
        wrapped = _read_wrapped_list(page_lines, index)
        if wrapped is None:
            return None
        judges, wrap_line = wrapped
    return HeaderRead(judges, annotation, inline_given_by, wrap_line)


def _read_inline_writer(page_lines: list[Line], index: int,
                        writer_match: re.Match) -> tuple[list[str] | None, list[str], Line | None]:
    """The list before an inline writer, the writer's names, and the next line when the writer's bracket closes
    there ("... (DELIVERED BY WILLIAM" over "YOUNG J)"). An open bracket nothing closes gives no list."""
    line = page_lines[index]
    judges = split_judge_list_line(line.text[:writer_match.start()])
    if not judges:
        return None, [], None
    writer = writer_match.group(1)
    wrap_line = None
    if not writer_match.group(2):
        following = page_lines[index + 1] if index + 1 < len(page_lines) else None
        if following is None or not following.text.endswith(")"):
            return None, [], None
        writer = f"{writer} {following.text[:-1]}"
        wrap_line = following
    return judges, split_judges(writer), wrap_line


def _read_wrapped_list(page_lines: list[Line], index: int) -> tuple[list[str], Line] | None:
    """A judge list wrapped over two lines, joined when the next line is a bare suffix ("JJ") or this line ends
    on a comma or "AND". The joined text must itself be a whole judge list, so unrelated lines never merge."""
    line = page_lines[index]
    following = page_lines[index + 1] if index + 1 < len(page_lines) else None
    if following is None or not (following.text in JUDGE_SUFFIXES or _LIST_CONTINUES.search(line.text)):
        return None
    joined = split_judge_list_line(f"{line.text} {following.text}")
    return (joined, following) if joined else None
