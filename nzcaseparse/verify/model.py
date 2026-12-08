"""What every check returns: pass or fail plus the reasons, each pinned to a page and box where one exists."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Reason:
    code: str
    message: str
    page: Optional[int] = None
    bbox: Optional[list[float]] = None

    def to_dict(self, check: str) -> dict:
        """The reason as it appears in `verification`, named for the check that raised it."""
        out = {"check": check, "code": self.code, "message": self.message}
        if self.page is not None:
            out["page"] = self.page
        if self.bbox is not None:
            out["bbox"] = [round(v, 2) for v in self.bbox]
        return out


@dataclass
class CheckResult:
    name: str
    passed: bool
    reasons: list[Reason] = field(default_factory=list)
    notes: list[Reason] = field(default_factory=list)  # worth knowing, never a failure
