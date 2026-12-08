"""Builds the party_blocks field: one entry per BETWEEN block of a consolidated appeal, each with its own file numbers."""
from __future__ import annotations

from dataclasses import dataclass

from ..elements import bbox_union
from ..layout import Line
from .file_numbers import own_file_numbers
from .model import Metadata
from .parties import PARTY_KEYWORD, ParsedParties, parse_parties
from .roles import ROLE


@dataclass
class PartyBlock:
    file_numbers: list[str]  # each number once, in printed order
    file_lines: list[Line]  # the line each number was first printed on
    parties: list[dict]
    lines: list[Line]  # the lines the parties were read from


def set_party_blocks(md: Metadata, lines: list[Line], whole: ParsedParties) -> None:
    """Set `party_blocks` to one entry per block, or mark it unverified when there are none.

    `whole` is `parse_parties` on all of `lines`. An entry has `file_number`, `parties`, and a page and box over
    its party lines (with `boxes` when they run over a page break). `file_number_bbox` (and `file_number_boxes`)
    box its own file numbers apart from the party lines."""
    blocks = split_party_blocks(lines, whole)
    entries = [_entry(block) for block in blocks]
    md.set("party_blocks", entries, [line for block in blocks for line in block.lines])


def split_party_blocks(lines: list[Line], whole: ParsedParties) -> list[PartyBlock]:
    """One block per BETWEEN line. A block with no parties is left out.

    Each block's file numbers are the ones printed between the end of the block before it and its own BETWEEN
    line. With one BETWEEN line or none, the whole document is one block, and `whole` is its parse."""
    starts = [index for index, line in enumerate(lines) if _opens_between_chain(line)]
    if len(starts) <= 1:
        if not whole.parties:
            return []
        return [_block(lines[:starts[0]] if starts else [], whole)]
    blocks: list[PartyBlock] = []
    content_end = 0
    for position, start in enumerate(starts):
        end = starts[position + 1] if position + 1 < len(starts) else len(lines)
        number_lines = lines[content_end:start]
        content_end = _content_end(lines, start, end)
        parsed = parse_parties(lines[start:end])
        if parsed.parties:
            blocks.append(_block(number_lines, parsed))
    return blocks


def _opens_between_chain(line: Line) -> bool:
    keyword = PARTY_KEYWORD.match(line.text)
    return bool(keyword) and keyword.group(1).upper().endswith("BETWEEN")


def _content_end(lines: list[Line], start: int, end: int) -> int:
    """The index just after the last role line in `lines[start:end]`, or `end` when there is none.

    A file number printed between two blocks belongs to the second, so the block before it ends at its last role,
    not at the next BETWEEN. Ending it at its own BETWEEN would take its party names in as well, and a name can
    carry a number of its own ("M (SC 13/2023)")."""
    last_role = None
    for index in range(start, end):
        if ROLE.match(lines[index].text):
            last_role = index
    return end if last_role is None else last_role + 1


def _block(number_lines: list[Line], parsed: ParsedParties) -> PartyBlock:
    file_numbers: list[str] = []
    file_lines: list[Line] = []
    for line in number_lines:
        for number in own_file_numbers(line.text):
            if number not in file_numbers:
                file_numbers.append(number)
                file_lines.append(line)
    return PartyBlock(file_numbers, file_lines, parsed.parties, parsed.lines)


def _entry(block: PartyBlock) -> dict:
    boxes = _boxes_by_page(block.lines)
    entry = {"file_number": block.file_numbers, "parties": block.parties, "page": boxes[0]["page"], "bbox": boxes[0]["bbox"]}
    if len(boxes) > 1:
        entry["boxes"] = boxes
    if block.file_lines:
        number_boxes = _boxes_by_page(block.file_lines)
        entry["file_number_bbox"] = number_boxes[0]["bbox"]
        if len(number_boxes) > 1:
            entry["file_number_boxes"] = number_boxes
    return entry


def _boxes_by_page(lines: list[Line]) -> list[dict]:
    """One union box per page, rounded to two places, so a block over a page break never gets a box spanning both pages."""
    by_page: dict[int, list] = {}
    for line in lines:
        by_page.setdefault(line.page, []).append(line.bbox)
    return [{"page": page, "bbox": tuple(round(v, 2) for v in bbox_union(by_page[page]))} for page in sorted(by_page)]
