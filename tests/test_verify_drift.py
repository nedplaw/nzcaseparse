from __future__ import annotations

from nzcaseparse.verify.drift import METRICS, check_calibration_drift, load_baseline

BASE = {"body_size": {"min": 11.0, "max": 12.0}, "apparatus_ceiling": {"min": 10.0, "max": 11.0},
        "superscript_ceiling": {"min": 8.0, "max": 9.0}}
OK = {"body_size": 12.0, "apparatus_ceiling": 10.5, "superscript_ceiling": 8.0}


def _messages(calibration):
    return [r.message for r in check_calibration_drift(calibration, BASE).reasons]


def test_in_range_passes():
    c = check_calibration_drift(OK, BASE)
    assert c.name == "calibration_drift" and c.passed and c.reasons == []


def test_both_ends_of_the_range_are_in_range():
    low = {"body_size": 11.0, "apparatus_ceiling": 10.0, "superscript_ceiling": 8.0}
    high = {"body_size": 12.0, "apparatus_ceiling": 11.0, "superscript_ceiling": 9.0}
    assert check_calibration_drift(low, BASE).passed and check_calibration_drift(high, BASE).passed


def test_each_metric_fails_on_its_own_below_and_above():
    for metric, low, high in (("body_size", 10.99, 12.01), ("apparatus_ceiling", 9.99, 11.01),
                              ("superscript_ceiling", 7.99, 9.01)):
        for value in (low, high):
            c = check_calibration_drift({**OK, metric: value}, BASE)
            assert [r.code for r in c.reasons] == ["calibration_out_of_range"]
            assert c.reasons[0].message.startswith(f"{metric} {value:.2f} ")
            assert not c.passed


def test_all_three_failing_gives_three_reasons_in_metric_order():
    messages = _messages({"body_size": 5.0, "apparatus_ceiling": 5.0, "superscript_ceiling": 5.0})
    assert [m.split()[0] for m in messages] == ["body_size", "apparatus_ceiling", "superscript_ceiling"]


def test_message_gives_the_value_and_the_baseline_range():
    assert _messages({**OK, "body_size": 10.5}) == [
        "body_size 10.50 is outside every value in the baseline (11.00-12.00)"]


def test_a_scan_calibrates_to_zero_and_drifts():
    assert not check_calibration_drift({"body_size": 0.0, "apparatus_ceiling": 0.0, "superscript_ceiling": 0.0}).passed


def test_a_typical_judgment_passes_against_the_packaged_baseline():
    assert check_calibration_drift({"body_size": 12.0, "apparatus_ceiling": 11.04, "superscript_ceiling": 9.0}).passed


def test_packaged_baseline_has_every_metric_and_leaves_scans_out():
    baseline = load_baseline()
    assert baseline["n"] > 3000
    for metric in METRICS:
        assert 0 < baseline[metric]["min"] <= baseline[metric]["max"]
