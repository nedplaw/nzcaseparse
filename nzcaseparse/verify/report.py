"""The `verification` block of the output, and the stub that replaces a whole result for an unsupported file."""
from __future__ import annotations

from typing import Optional

from .._version import SCHEMA_VERSION, __version__
from .model import CheckResult, Reason

UNSUPPORTED_MESSAGES = {
    "unreadable_pdf": "the file could not be opened as a PDF",
    "no_text_layer": "the PDF has no text layer (a scanned image); OCR is not supported",
    "not_court_issued": "only court-issued NZSC, NZCA and NZHC judgments are supported",
    "court_not_recognised": "the court is not the NZSC, NZCA or NZHC",
    "date_out_of_range": "the judgment date is outside every supported range",
}


def build_verification(status: str, tier: str, checks: list[CheckResult], notes: Optional[list[dict]] = None) -> dict:
    """The block: status, tier, each check's name and result, every reason and note named for its check, and the
    package and schema versions. `notes` are extra notes already in output form, added after the checks' own."""
    return {
        "status": status,
        "tier": tier,
        "checks": [{"name": c.name, "passed": c.passed} for c in checks],
        "reasons": [r.to_dict(c.name) for c in checks for r in c.reasons],
        "notes": [n.to_dict(c.name) for c in checks for n in c.notes] + (notes or []),
        "nzcaseparse_version": __version__,
        "schema_version": SCHEMA_VERSION,
    }


def unsupported_verification(code: str, detail: str = "") -> dict:
    """A block for a file the parser will not read: one failed `support` check carrying `code`. Raises KeyError for
    a code with no message."""
    message = UNSUPPORTED_MESSAGES[code] + (f" ({detail})" if detail else "")
    return build_verification("unsupported", "unsupported", [CheckResult("support", False, [Reason(code, message)])])


def unsupported_result(source: str, code: str, detail: str = "") -> dict:
    return {"source": source, "source_site": None, "source_url": None,
            "verification": unsupported_verification(code, detail)}
