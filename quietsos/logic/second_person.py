"""Is another person standing close to the user for more than 3 seconds? Pure logic.

Only face boxes (x, y, w, h) are used. Bystanders are never identified or recognised.
"""
from dataclasses import dataclass

from .. import config


def is_close(user_box, other_box) -> bool:
    ux, uy, uw, uh = user_box
    ox, oy, ow, oh = other_box
    if uw <= 0 or ow < config.SECOND_SIZE_RATIO * uw:
        return False           # too small = too far behind the user
    dx = (ox + ow / 2) - (ux + uw / 2)
    dy = (oy + oh / 2) - (uy + uh / 2)
    return (dx * dx + dy * dy) ** 0.5 <= config.SECOND_MAX_DIST * uw


@dataclass
class SecondResult:
    detected: bool
    longest_s: float = 0.0
    started_at: float | None = None


def detect_second_person(observations) -> SecondResult:
    """`observations`: list of (t, user_box or None, [other_boxes]) in time order."""
    flagged = [t for t, user, others in observations
               if user is not None and any(is_close(user, o) for o in others)]
    best, best_start = 0.0, None
    run_start = prev = None
    for t in flagged:
        if run_start is None or t - prev > config.SECOND_MAX_GAP_S:
            run_start = t
        prev = t
        if prev - run_start > best or best_start is None:
            best, best_start = prev - run_start, run_start
    return SecondResult(best > config.SECOND_MIN_S, best, best_start)
