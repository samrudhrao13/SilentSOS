import pytest

from silentsos.logic.metrics import compute_metrics, wilson


def T(label, alert, identified=True, lighting="bright", delay=None):
    return {"label": label, "lighting": lighting, "identified": identified, "alert": alert, "alert_delay_s": delay}


def test_no_trials_says_no_data_instead_of_zero():
    m = compute_metrics([])["overall"]
    assert m["trials"] == 0 and m["duress"]["rate"] is None and m["normal"]["per_100"] is None
    assert m["alert_delay"]["mean_s"] is None and m["duress"]["rate_range"] is None


def test_hand_worked_example():
    trials = (
        [T("normal", False)] * 8 + [T("normal", True)] * 2                       # 2 false alerts in 10 normal
        + [T("duress", True, delay=6.0)] * 3 + [T("duress", True, delay=6.4)] * 3  # 6 detected ...
        + [T("duress", False)] * 2                                               # ... 2 missed (of 8)
        + [T("duress", False, identified=False)]                                 # not recognised: left out
    )
    m = compute_metrics(trials)["overall"]
    assert m["trials"] == 19 and m["unidentified"] == 1
    assert m["normal"]["n"] == 10 and m["normal"]["false_alerts"] == 2 and m["normal"]["per_100"] == 20.0
    assert m["duress"]["n"] == 8 and m["duress"]["detected"] == 6 and m["duress"]["missed"] == 2
    assert m["duress"]["rate"] == 0.75
    assert m["alert_delay"]["n"] == 6 and m["alert_delay"]["mean_s"] == pytest.approx(6.2)
    assert m["alert_delay"]["min_s"] == 6.0 and m["alert_delay"]["max_s"] == 6.4


def test_wilson_matches_hand_calculation():
    lo, hi = wilson(6, 8)
    assert lo == pytest.approx(0.409, abs=0.002) and hi == pytest.approx(0.929, abs=0.002)
    lo, hi = wilson(0, 10)
    assert lo == 0.0 and hi == pytest.approx(0.2775, abs=0.002)
    assert wilson(0, 0) is None


def test_split_by_lighting():
    trials = [T("duress", True, lighting="bright", delay=6.1), T("duress", False, lighting="dim"),
              T("duress", False, lighting="dim"), T("normal", False, lighting="backlit")]
    m = compute_metrics(trials)
    assert set(m["by_lighting"]) == {"bright", "dim", "backlit"}
    assert m["by_lighting"]["bright"]["duress"]["rate"] == 1.0
    assert m["by_lighting"]["dim"]["duress"]["rate"] == 0.0 and m["by_lighting"]["dim"]["duress"]["missed"] == 2
    assert m["by_lighting"]["backlit"]["duress"]["rate"] is None


def test_low_risk_is_not_counted_as_an_alert():
    # a normal trial that only produced LOW has alert == False, so it is not a false alert
    assert compute_metrics([T("normal", False)])["overall"]["normal"]["false_alerts"] == 0
