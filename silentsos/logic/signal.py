"""The secret head-movement signal: validation and detection. Pure logic, no camera.

How it works, in simple words:
  1. The first second of the window is the user's resting position (the "baseline").
  2. After that, each sample is compared with the baseline and called LEFT, RIGHT, UP, DOWN,
     CENTRE, or in-between.
  3. A move counts only if it is held briefly AND the head came back to centre since the last move.
  4. The sequence is found if the moves appear one after another, each within a few seconds.
"""
import statistics
from dataclasses import dataclass, field

from .. import config


def validate_sequence(moves) -> list[str]:
    """Return the cleaned sequence or raise ValueError with a plain-English reason."""
    if not isinstance(moves, (list, tuple)):
        raise ValueError("The sequence must be a list of moves.")
    cleaned = [str(m).strip().upper() for m in moves]
    if not config.SEQUENCE_MIN <= len(cleaned) <= config.SEQUENCE_MAX:
        raise ValueError(f"Choose {config.SEQUENCE_MIN} or {config.SEQUENCE_MAX} moves.")
    for m in cleaned:
        if m not in config.MOVES:
            raise ValueError(f"'{m}' is not a valid move. Use: {', '.join(config.MOVES)}.")
    for a, b in zip(cleaned, cleaned[1:]):
        if a == b:
            raise ValueError("Do not repeat the same move twice in a row.")
    return cleaned


@dataclass(frozen=True)
class Sample:
    t: float      # seconds since the window started
    yaw: float
    pitch: float


@dataclass(frozen=True)
class Event:
    t: float
    move: str


@dataclass
class SignalResult:
    detected: bool
    completed_at: float | None = None      # window time when the last move was recognised
    events: list = field(default_factory=list)


def baseline(samples: list[Sample]):
    """The user's resting (yaw, pitch): median of the first SIGNAL_CAL_S seconds."""
    cal = [s for s in samples if s.t < config.SIGNAL_CAL_S]
    if len(cal) < 3:
        return None
    yaw_sd = statistics.pstdev(s.yaw for s in cal)
    pitch_sd = statistics.pstdev(s.pitch for s in cal)
    if yaw_sd > config.YAW_OFF or pitch_sd > config.PITCH_OFF:   # head was moving: use whole window
        cal = samples
    return statistics.median(s.yaw for s in cal), statistics.median(s.pitch for s in cal)


def _smooth(values: list[float], n: int) -> list[float]:
    if n <= 1:
        return list(values)
    out = []
    for i in range(len(values)):
        chunk = values[max(0, i - n + 1): i + 1]
        out.append(sum(chunk) / len(chunk))
    return out


def classify(yaw: float, pitch: float):
    """'LEFT'/'RIGHT'/'UP'/'DOWN', 'CENTRE', or None (in between, ignore)."""
    ny, np_ = yaw / config.YAW_ON, pitch / config.PITCH_ON
    if max(abs(ny), abs(np_)) >= 1.0:
        if abs(ny) >= abs(np_):
            return "LEFT" if yaw > 0 else "RIGHT"    # yaw > 0 = nose toward image right = user's left
        return "DOWN" if pitch > 0 else "UP"
    if abs(yaw) < config.YAW_OFF and abs(pitch) < config.PITCH_OFF:
        return "CENTRE"
    return None


def extract_events(samples: list[Sample], base) -> list[Event]:
    """Turn the stream of samples into a list of deliberate moves."""
    if base is None:
        return []
    use = [s for s in samples if s.t >= config.SIGNAL_CAL_S]
    yaws = _smooth([s.yaw - base[0] for s in use], config.SMOOTH_N)
    pitches = _smooth([s.pitch - base[1] for s in use], config.SMOOTH_N)
    events, armed, cand, cand_t = [], True, None, 0.0
    for s, y, p in zip(use, yaws, pitches):
        c = classify(y, p)
        if c == "CENTRE":
            armed, cand = True, None
        elif c is None:
            continue
        elif not armed:
            continue                       # still away from centre after the last move
        elif c != cand:
            cand, cand_t = c, s.t
        elif s.t - cand_t >= config.MOVE_MIN_HOLD_S:
            events.append(Event(s.t, c))
            armed, cand = False, None
    return events


def find_sequence(events: list[Event], sequence: list[str]):
    """Window time of the last move if the sequence appears as consecutive events, else None."""
    n = len(sequence)
    moves = [e.move for e in events]
    for i in range(len(events) - n + 1):
        if moves[i:i + n] != list(sequence):
            continue
        gaps_ok = all(events[j + 1].t - events[j].t <= config.MOVE_MAX_GAP_S for j in range(i, i + n - 1))
        if gaps_ok:
            return events[i + n - 1].t
    return None


def detect_signal(samples: list[Sample], sequence: list[str]) -> SignalResult:
    samples = sorted(samples, key=lambda s: s.t)
    events = extract_events(samples, baseline(samples))
    done = find_sequence(events, sequence)
    return SignalResult(done is not None, done, events)
