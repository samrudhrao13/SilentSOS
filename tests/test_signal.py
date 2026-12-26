import random

import pytest

from silentsos import config
from silentsos.logic.signal import Sample, classify, detect_signal

HZ = 20
# amplitude of a clear move, well past the "on" thresholds
AMP = {"LEFT": (0.30, 0), "RIGHT": (-0.30, 0), "UP": (0, -0.25), "DOWN": (0, 0.25)}


def series(moves, hold=0.5, rest=0.5, lead=1.0, rest_pose=(0.0, 0.0), noise=0.004, seed=1,
           return_to_centre=True, tail=1.0):
    """Synthetic head movement: `lead` seconds at rest, then each move held `hold`s, then centre `rest`s."""
    rng = random.Random(seed)
    segs = [(lead, (0, 0))]
    for m in moves:
        segs.append((hold, AMP[m]))
        segs.append((rest, (0, 0)) if return_to_centre else (0.0, (0, 0)))
    segs.append((tail, (0, 0)))
    out, t = [], 0.0
    for dur, (dy, dp) in segs:
        for _ in range(int(dur * HZ)):
            out.append(Sample(t, rest_pose[0] + dy + rng.gauss(0, noise), rest_pose[1] + dp + rng.gauss(0, noise)))
            t += 1 / HZ
    return out


def test_classify_directions_and_dead_zone():
    assert classify(0.3, 0) == "LEFT" and classify(-0.3, 0) == "RIGHT"
    assert classify(0, 0.25) == "DOWN" and classify(0, -0.25) == "UP"
    assert classify(0.01, 0.01) == "CENTRE"
    assert classify(0.1, 0) is None          # between "off" and "on": ignored


def test_correct_sequence_detected():
    r = detect_signal(series(["LEFT", "UP", "RIGHT"]), ["LEFT", "UP", "RIGHT"])
    assert r.detected and [e.move for e in r.events] == ["LEFT", "UP", "RIGHT"]
    assert r.completed_at > config.SIGNAL_CAL_S


def test_four_move_sequence():
    seq = ["LEFT", "RIGHT", "UP", "DOWN"]
    assert detect_signal(series(seq), seq).detected


def test_wrong_order_not_detected():
    assert not detect_signal(series(["UP", "LEFT", "RIGHT"]), ["LEFT", "UP", "RIGHT"]).detected


def test_incomplete_sequence_not_detected():
    assert not detect_signal(series(["LEFT", "UP"]), ["LEFT", "UP", "RIGHT"]).detected


def test_too_slow_not_detected():
    slow = series(["LEFT", "UP", "RIGHT"], rest=3.5)   # more than MOVE_MAX_GAP_S between moves
    assert not detect_signal(slow, ["LEFT", "UP", "RIGHT"]).detected


def test_no_return_to_centre_between_moves_not_detected():
    # LEFT then straight to RIGHT without passing the centre: the second move must not count
    s = []
    for i in range(int(1.0 * HZ)): s.append(Sample(i / HZ, 0, 0))
    t0 = 1.0
    for i in range(int(0.5 * HZ)): s.append(Sample(t0 + i / HZ, 0.3, 0))
    for i in range(int(0.5 * HZ)): s.append(Sample(t0 + 0.5 + i / HZ, -0.3, 0))
    for i in range(int(0.5 * HZ)): s.append(Sample(t0 + 1.0 + i / HZ, 0, 0))
    r = detect_signal(s, ["LEFT", "RIGHT", "LEFT"])
    assert not r.detected and [e.move for e in r.events] == ["LEFT"]


def test_quick_flick_is_ignored():
    r = detect_signal(series(["LEFT", "UP", "RIGHT"], hold=0.05), ["LEFT", "UP", "RIGHT"])
    assert not r.detected and r.events == []


def test_noise_around_rest_makes_no_events():
    r = detect_signal(series([], tail=5.0, noise=0.02, seed=3), ["LEFT", "UP", "RIGHT"])
    assert r.events == []


def test_resting_position_is_the_users_own():
    # the head rests turned a little to one side and tilted: moves are measured from there
    seq = ["RIGHT", "DOWN", "LEFT"]
    assert detect_signal(series(seq, rest_pose=(0.12, -0.08)), seq).detected


def test_moves_during_calibration_second_do_not_count():
    s = series(["LEFT", "UP", "RIGHT"], lead=0.0, tail=1.5)   # starts moving at once
    assert not detect_signal(s, ["LEFT", "UP", "RIGHT"]).detected


def test_extra_moves_before_sequence_still_detected():
    assert detect_signal(series(["DOWN", "LEFT", "UP", "RIGHT"]), ["LEFT", "UP", "RIGHT"]).detected


def test_up_is_negative_pitch_and_left_is_positive_yaw():
    r = detect_signal(series(["LEFT", "UP"]), ["LEFT", "UP", "RIGHT"])
    assert [e.move for e in r.events] == ["LEFT", "UP"]


def test_no_samples_or_no_baseline():
    assert not detect_signal([], ["LEFT", "UP", "RIGHT"]).detected
    assert not detect_signal([Sample(2.0, 0.3, 0)] * 10, ["LEFT", "UP", "RIGHT"]).detected
