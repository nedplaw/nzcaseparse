"""Defines slices of the front-matter lines that more than one field is searched in."""
from __future__ import annotations

from ..layout import Line
from .patterns import SUPPRESSION_LEAD


def without_suppression_banner(lines: list[Line], court_index: int | None) -> list[Line]:
    """`lines` without the suppression banner above the court line, from its lead to the court line.

    The banner can quote another judgment's number or citation. With no court line, every line."""
    if court_index is None:
        return lines
    banner = next((i for i, line in enumerate(lines[:court_index]) if SUPPRESSION_LEAD.match(line.text)), None)
    return lines if banner is None else lines[:banner] + lines[court_index:]
