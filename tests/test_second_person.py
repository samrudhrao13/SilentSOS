from silentsos import config
from silentsos.logic.second_person import detect_second_person, is_close
from silentsos.pipeline import Engine

from .conftest import FakeCamera, FakeDetector, FakePose, FakeRecogniser, make_face, wait_until

USER = (200, 100, 100, 100)
NEAR = (320, 110, 90, 90)      # beside the user, similar size
FAR_SMALL = (320, 110, 40, 40) # small face = far behind the user
FAR_AWAY = (900, 110, 90, 90)  # same size but far to the side


def obs(present, hz=20, total=None, others_box=NEAR):
    """present: list of (start, end) times when the other person is near."""
    total = total or max(e for _, e in present) + 1
    out = []
    for i in range(int(total * hz)):
        t = i / hz
        near = any(a <= t <= b for a, b in present)
        out.append((t, USER, [others_box] if near else []))
    return out


def test_is_close_rules():
    assert is_close(USER, NEAR)
    assert not is_close(USER, FAR_SMALL)
    assert not is_close(USER, FAR_AWAY)


def test_just_under_and_over_three_seconds():
    assert not detect_second_person(obs([(0.5, 3.4)])).detected     # 2.9 s
    assert detect_second_person(obs([(0.5, 3.7)])).detected         # 3.2 s


def test_exactly_three_seconds_is_not_enough():
    assert not detect_second_person(obs([(0.5, 3.5)])).detected     # "over 3 seconds"


def test_short_gap_is_forgiven_long_gap_resets():
    assert detect_second_person(obs([(0.0, 1.5), (1.8, 3.5)])).detected          # 0.3 s gap bridged
    assert not detect_second_person(obs([(0.0, 1.5), (2.5, 4.0)])).detected      # 1.0 s gap splits


def test_person_walking_past_is_not_flagged():
    assert not detect_second_person(obs([(1.0, 2.0)])).detected


def test_far_or_small_faces_never_flag():
    assert not detect_second_person(obs([(0, 5)], others_box=FAR_SMALL)).detected
    assert not detect_second_person(obs([(0, 5)], others_box=FAR_AWAY)).detected


def test_no_user_no_flag_and_empty_input():
    assert not detect_second_person([(i / 20, None, [NEAR]) for i in range(100)]).detected
    assert not detect_second_person([]).detected


def test_reports_duration_and_start():
    r = detect_second_person(obs([(1.0, 4.5)]))
    assert r.detected and abs(r.longest_s - 3.5) < 0.1 and abs(r.started_at - 1.0) < 0.06


def test_engine_flags_second_person_for_matched_user(db, monkeypatch):
    monkeypatch.setattr(config, "SECOND_MIN_S", 0.4)
    det = FakeDetector()
    engine = Engine(db, FakeCamera(), det, FakeRecogniser(), FakePose(), enrol_gap_s=0, window_s=1.0)
    assert engine.start_enrol("Asha", ["LEFT", "RIGHT", "UP"])
    assert wait_until(lambda: engine.enrol_status()["state"] == "done")
    det.faces = [make_face(w=150), make_face(w=120)]        # second face close and similar size
    assert engine.start_verify()
    assert wait_until(lambda: engine.verify_state != "checking")
    assert engine.last_analysis.second.detected
