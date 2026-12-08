"""The pipeline's own cross-check warnings, as a check."""
from __future__ import annotations

import re

from .model import CheckResult, Reason

COUNSEL_PARTY_UNMATCHED = re.compile(r"party .+ not found anywhere in counsel$")


def check_parser_warnings(warnings: list[str]) -> CheckResult:
    """Every warning fails the check except a party not found in counsel, which is a note: the Crown and
    unrepresented parties are routinely absent from the counsel lines."""
    failures = [Reason("parser_warning", w) for w in warnings if not COUNSEL_PARTY_UNMATCHED.match(w)]
    notes = [Reason("counsel_party_unmatched", w) for w in warnings if COUNSEL_PARTY_UNMATCHED.match(w)]
    return CheckResult("parser_warnings", not failures, failures, notes)
