"""Calibration drift: a document whose calibration lies outside every value the baseline produced."""
from __future__ import annotations

import json
from importlib.resources import files
from typing import Optional

from .model import CheckResult, Reason

METRICS = ("body_size", "apparatus_ceiling", "superscript_ceiling")


def load_baseline() -> dict:
    """The packaged baseline: `n` and the min, max, mean and stdev of each metric."""
    return json.loads(files("nzcaseparse").joinpath("data/calibration_baseline.json").read_text(encoding="utf-8"))


def check_calibration_drift(calibration: dict, baseline: Optional[dict] = None) -> CheckResult:
    """Fail once per metric of `calibration` that lies outside the baseline's min to max, ends included."""
    baseline = baseline or load_baseline()
    reasons = []
    for metric in METRICS:
        low, high = baseline[metric]["min"], baseline[metric]["max"]
        value = calibration[metric]
        if not low <= value <= high:
            reasons.append(Reason("calibration_out_of_range",
                                  f"{metric} {value:.2f} is outside every value in the baseline ({low:.2f}-{high:.2f})"))
    return CheckResult("calibration_drift", not reasons, reasons)
