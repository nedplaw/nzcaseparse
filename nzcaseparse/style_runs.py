"""Finding runs of italic or bold text, and locating each run in the final text with its boxes."""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Callable

from .elements import Element, is_bold, is_italic
from .layout import group_lines
from .text import dehyphenate, join_spans


@dataclass
class _Run:
    """One run of consecutive elements in the same style (an italic case name, say)."""
    text: str  # the elements joined as the final text is joined, with whitespace collapsed
    boxes: list[dict]  # [{"page": int, "bbox": (x0, top, x1, bottom)}], one per printed line the run touches


def italic_runs_json(elements: list[Element], final_text: str) -> list[dict]:
    """The italic runs in `elements`, each located in `final_text`: `start`, `end`, `text` and `boxes`.

    `elements` must be in reading order. A run that cannot be found in `final_text` keeps its `text` and
    `boxes` and has no `start` or `end`."""
    return _locate_runs(_find_runs(elements, is_italic), final_text)


def bold_runs_json(elements: list[Element], final_text: str) -> list[dict]:
    """`italic_runs_json` for bold runs. A bold-italic element is in a run of each kind."""
    return _locate_runs(_find_runs(elements, is_bold), final_text)


def _find_runs(elements: list[Element], is_style: Callable[[Element], bool]) -> list[_Run]:
    """Merge consecutive elements that match `is_style` into runs, in the order given.

    A citation is often several spans, and a caller wants one run, with one box per printed line."""
    runs: list[_Run] = []
    current: list[Element] = []
    for element in elements:
        if is_style(element):
            current.append(element)
        else:
            _close_run(runs, current)
            current = []
    _close_run(runs, current)
    return runs


def _close_run(runs: list[_Run], elements: list[Element]) -> None:
    if not elements:
        return
    by_page: dict[int, list[Element]] = {}
    for element in elements:
        by_page.setdefault(element.page, []).append(element)
    boxes = [{"page": page, "bbox": tuple(round(v, 2) for v in line.bbox)}
             for page, page_elements in by_page.items() for line in group_lines(page_elements)]
    # Built the way the final text is built, or the run is not found in it: a line-end hyphen is dehyphenated
    # and a double space after a full stop is collapsed.
    text = re.sub(r"\s+", " ", dehyphenate(join_spans(elements)))
    runs.append(_Run(text, boxes))


def _locate_runs(runs: list[_Run], final_text: str) -> list[dict]:
    """Find each run in `final_text`, searching on from the end of the last one found.

    The moving search start lets a case cited twice in one paragraph find its own second occurrence."""
    located: list[dict] = []
    cursor = 0
    for run in runs:
        start = final_text.find(run.text, cursor)
        if start == -1:
            located.append({"text": run.text, "boxes": run.boxes})
            continue
        located.append({"start": start, "end": start + len(run.text), "text": run.text, "boxes": run.boxes})
        cursor = start + len(run.text)
    return located
