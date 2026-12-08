"""Verification: decide whether a parse is in scope, run the checks, and write `verification` and `removed` onto it."""
from __future__ import annotations

from typing import Optional

from ..elements import Document
from .coverage import add_unshown_text
from .drift import check_calibration_drift
from .fields import check_internal_consistency, check_required_fields
from .geometry import has_text_layer
from .ledger import check_text_ledger
from .manual_review import manual_review
from .model import CheckResult, Reason
from .parser_warnings import check_parser_warnings
from .report import build_verification, unsupported_result, unsupported_verification
from .structure import check_footnote_pairing, check_paragraph_sequence
from .tiers import court_code, decide_status, is_measured, load_ranges, parse_judgment_date, tier_for

# Readable, but outside the courts or dates the tier table covers: still checked, so how well it is read can be measured.
UNMEASURED = frozenset({"court_not_recognised", "date_out_of_range"})

# Checks that report what they find as notes and never flag a parse. The findings stay in `verification.notes`
# under the check's name, so a parser fix can be aimed at them; only a check that raised still fails.
ADVISORY = frozenset({"required_fields", "internal_consistency", "parser_warnings"})

__all__ = ["attach_verification", "unsupported_result", "unsupported_verification"]


def _scope(result: dict, doc: Document, court: Optional[str]) -> tuple[Optional[str], Optional[str]]:
    """(tier, unsupported code): the code is None when the file is to be checked."""
    if not has_text_layer(doc):
        return None, "no_text_layer"
    tier, code = tier_for(court, parse_judgment_date(result["metadata"]), load_ranges())
    return ("unmeasured", None) if code in UNMEASURED else (tier, code)


def _failed(name: str, exc: Exception) -> CheckResult:
    return CheckResult(name, False, [Reason("check_exception", f"{name} raised {type(exc).__name__}: {exc}")])


def _guarded(name: str, check, *args) -> CheckResult:
    """Run one check. A check that raises is a finding, not a crash: the file is flagged and the parse is kept."""
    try:
        return check(*args)
    except Exception as exc:  # noqa: BLE001 - any failure of a check is reported as one
        return _failed(name, exc)


def _advisory(check: CheckResult) -> CheckResult:
    """An advisory check with its reasons moved to notes and its result set to passed. A raised check stays failed."""
    if check.name not in ADVISORY or check.passed or any(r.code == "check_exception" for r in check.reasons):
        return check
    return CheckResult(check.name, True, [], check.notes + check.reasons)


def _run_checks(result: dict, doc: Document, court: Optional[str], warnings: list[str]) -> tuple[list[CheckResult], list[dict]]:
    """Every check in report order, and the spans the ledger removed on purpose."""
    try:
        ledger, removed = check_text_ledger(result, doc)
        ledger, removed = add_unshown_text(result, doc, ledger, removed)
    except Exception as exc:  # noqa: BLE001 - as in `_guarded`, with no removals to report
        ledger, removed = _failed("text_ledger", exc), []
    checks = [
        ledger,
        _guarded("paragraph_sequence", check_paragraph_sequence, result),
        _guarded("footnote_pairing", check_footnote_pairing, result),
        _guarded("required_fields", check_required_fields, result, court),
        _guarded("internal_consistency", check_internal_consistency, result),
        _guarded("calibration_drift", check_calibration_drift, result["calibration"]),
        _guarded("parser_warnings", check_parser_warnings, warnings),
    ]
    return [_advisory(c) for c in checks], removed


def _source_notes(result: dict, doc: Document, court: Optional[str]) -> list[dict]:
    """Notes on what the parser did that a reader of a clean status would not expect. Also marks each paragraph
    `number_source: "image"` when the numbers were pictures, and removes the pipeline's `_renumbered`."""
    notes = []
    if court is None:
        notes.append({"check": "required_fields", "code": "required_fields_skipped",
                      "message": "no required-field list exists for this court; required_fields checked nothing"})
    for block in result.pop("_renumbered", []):
        notes.append({"check": "source_pdf", "code": "paragraph_numbers_misprinted",
                      "message": f"the PDF prints paragraph numbers {block['printed']} a second time; renumbered "
                                 f"{block['renumbered']} ({block['after']} paragraphs in all); "
                                 "each keeps the printed number in `printed_number`"})
    if doc.numbers_from_images:
        for paragraph in result["paragraphs"]:
            paragraph["number_source"] = "image"
        notes.append({"check": "source_pdf", "code": "paragraph_numbers_are_images",
                      "message": "paragraph numbers are pictures in this PDF; numbered 1 to N by position"})
    return notes


def attach_verification(result: dict, doc: Document, include_unsupported_output: bool = False) -> dict:
    """Write `verification` and `removed` onto `result` and return it. An out-of-scope file returns only `source`
    and `verification`, or the whole result with an `unsupported` verification when `include_unsupported_output`."""
    warnings = result.pop("warnings", [])
    court = court_code(result["metadata"])
    tier, code = _scope(result, doc, court)
    if code:
        if not include_unsupported_output:
            return unsupported_result(result["source"], code)
        result["removed"] = []
        result["verification"] = unsupported_verification(code)
        return result
    checks, result["removed"] = _run_checks(result, doc, court, warnings)
    notes = _source_notes(result, doc, court)
    measured = is_measured(court, parse_judgment_date(result["metadata"]), load_ranges())
    result["verification"] = build_verification(decide_status(tier, checks, measured), tier, checks, notes)
    review = manual_review(result["source"])
    if review:
        result["verification"]["manual_review"] = review
    return result
