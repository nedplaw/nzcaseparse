"""Renumber a block of paragraph numbers the PDF prints twice."""
from __future__ import annotations

from ..footnote_markers import Marker
from .records import Paragraph


def renumber_repeated_block(paragraphs: list[Paragraph], markers: list[Marker]) -> list[dict]:
    """When a run of printed numbers repeats the run just before it exactly (8, 9, 10, 9, 10), the repeated
    paragraphs and every later one that keeps counting up take the numbers they should have (11, 12, ...), and
    `printed_number` keeps what the PDF shows. A jump forward, or a restart that does not repeat the run before it, is
    left for the sequence check. Returns one record (printed, renumbered, after) per block renumbered."""
    if not all(paragraph.number.isdigit() for paragraph in paragraphs):
        return []
    numbers = [int(paragraph.number) for paragraph in paragraphs]
    records: list[dict] = []
    start = 1
    while start < len(numbers):
        length = _repeated_block_length(numbers, start)
        if length == 0:
            start += 1
            continue
        offset = numbers[start - 1] + 1 - numbers[start]
        end = _renumber_run(paragraphs, numbers, start, length, offset)
        for marker in markers:
            for paragraph in paragraphs[start:end]:
                if marker.id in paragraph.marker_ids:
                    marker.paragraph = paragraph.number
        records.append({"printed": numbers[start:start + length],
                        "renumbered": [number + offset for number in numbers[start:start + length]],
                        "after": end - start})
        start = end
    return records


def _repeated_block_length(numbers: list[int], start: int) -> int:
    """How many numbers from `start` repeat the block that ends right before `start`; 0 when none do."""
    if numbers[start] > numbers[start - 1]:
        return 0
    earlier = max((k for k in range(start) if numbers[k] == numbers[start]), default=None)
    if earlier is None:
        return 0
    length = 0
    while (start + length < len(numbers) and earlier + length < start
           and numbers[start + length] == numbers[earlier + length]):
        length += 1
    return length if earlier + length == start else 0


def _renumber_run(paragraphs: list[Paragraph], numbers: list[int], start: int, length: int, offset: int) -> int:
    """Renumber the repeated block and the paragraphs after it that keep counting up; the index just past them."""
    index = start
    while index < len(numbers) and (index == start or numbers[index] == numbers[index - 1] + 1
                                    or index < start + length):
        paragraphs[index].printed_number = paragraphs[index].number
        paragraphs[index].number = str(numbers[index] + offset)
        index += 1
    return index
