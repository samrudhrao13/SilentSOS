"""Test-mode metrics. Pure maths on a list of trials; every number comes from real trial rows.

Definitions (an "alert" = risk HIGH or CRITICAL; LOW is logged but is NOT an alert):
  detection rate        = duress trials that gave an alert / identified duress trials
  false alerts per 100  = normal trials that gave an alert * 100 / identified normal trials
  missed cases          = identified duress trials that gave no alert
  average alert delay   = mean seconds from finishing the secret signal to the alert being saved
                          (this includes the rest of the 6-second window)
Trials where the person was not recognised are counted separately and left out of the rates.
Ranges are 95% Wilson intervals; with few trials they are wide, and that is the honest answer.
"""
from collections import defaultdict
from math import sqrt

LIGHTING = ("bright", "dim", "backlit")


def wilson(k: int, n: int, z: float = 1.96):
    """95% range for a proportion k out of n. Returns (low, high), or None when n == 0."""
    if n == 0:
        return None
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return max(0.0, centre - half), min(1.0, centre + half)


def _group(trials: list[dict]) -> dict:
    ident = [t for t in trials if t["identified"]]
    normal = [t for t in ident if t["label"] == "normal"]
    duress = [t for t in ident if t["label"] == "duress"]
    fa = sum(1 for t in normal if t["alert"])
    hit = sum(1 for t in duress if t["alert"])
    delays = [t["alert_delay_s"] for t in duress if t["alert"] and t["alert_delay_s"] is not None]
    fa_ci, hit_ci = wilson(fa, len(normal)), wilson(hit, len(duress))
    return {
        "trials": len(trials),
        "unidentified": len(trials) - len(ident),
        "normal": {
            "n": len(normal), "false_alerts": fa,
            "per_100": None if not normal else 100 * fa / len(normal),
            "per_100_range": None if fa_ci is None else [100 * fa_ci[0], 100 * fa_ci[1]],
        },
        "duress": {
            "n": len(duress), "detected": hit, "missed": len(duress) - hit,
            "rate": None if not duress else hit / len(duress),
            "rate_range": None if hit_ci is None else list(hit_ci),
        },
        "alert_delay": {
            "n": len(delays),
            "mean_s": None if not delays else sum(delays) / len(delays),
            "min_s": None if not delays else min(delays),
            "max_s": None if not delays else max(delays),
        },
    }


def compute_metrics(trials: list[dict]) -> dict:
    """trials: dicts with label, lighting, identified, alert, alert_delay_s."""
    by_light = defaultdict(list)
    for t in trials:
        by_light[t["lighting"]].append(t)
    return {
        "overall": _group(trials),
        "by_lighting": {k: _group(by_light[k]) for k in LIGHTING if k in by_light},
    }
