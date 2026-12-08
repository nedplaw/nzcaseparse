"""Judgments that must be checked by hand before they are used in statistics."""
from __future__ import annotations

import json
import re
from importlib.resources import files
from typing import Optional

FILE_NAME_CITATION = re.compile(r"(\d{4})-([A-Z]+)-(\d+)")


def manual_review(source: str) -> Optional[str]:
    """Why the judgment must be reviewed by hand, if `data/manual_review.json` lists it. The key is the neutral
    citation the file name carries ("2015-NZSC-42.pdf" is "[2015] NZSC 42"); a name without one gives None."""
    match = FILE_NAME_CITATION.match(source)
    if not match:
        return None
    listed = json.loads(files("nzcaseparse").joinpath("data/manual_review.json").read_text(encoding="utf-8"))
    return listed.get(f"[{match.group(1)}] {match.group(2)} {match.group(3)}")
