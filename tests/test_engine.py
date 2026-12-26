import pytest

from silentsos import config
from silentsos.pipeline import Engine

from .conftest import FakeCamera, FakeDetector, FakePose, FakeRecogniser, make_face, wait_until


@pytest.fixture
def parts(db):
    det, rec = FakeDetector(), FakeRecogniser()
    return Engine(db, FakeCamera(), det, rec, FakePose(), enrol_gap_s=0, window_s=1.0), det, rec


def enrol(engine, name="Asha", sequence=("LEFT", "RIGHT", "UP")):
    assert engine.start_enrol(name, list(sequence))
    assert wait_until(lambda: engine.enrol_status()["state"] != "running")
    return engine.enrol_status()


def verify(engine):
    assert engine.start_verify()
    assert wait_until(lambda: engine.verify_state != "checking")
    return engine.verify_state


def test_enrol_saves_user_with_all_samples(parts, db):
    engine, _, _ = parts
    st = enrol(engine)
    assert st["state"] == "done" and st["collected"] == config.ENROL_SAMPLES
    u = db.list_users()[0]
    assert u["name"] == "Asha" and u["samples"] == config.ENROL_SAMPLES
    assert db.get_sequence(u["id"]) == ["LEFT", "RIGHT", "UP"]


def test_enrol_refuses_when_two_people_in_view(parts, db, monkeypatch):
    engine, det, _ = parts
    det.faces = [make_face(), make_face()]
    monkeypatch.setattr(config, "ENROL_TIMEOUT_S", 0.3)
    st = enrol(engine)
    assert st["state"] == "failed" and db.list_users() == []


def test_enrol_rejects_bad_input(parts):
    engine, _, _ = parts
    with pytest.raises(ValueError):
        engine.start_enrol("", ["LEFT", "RIGHT", "UP"])
    with pytest.raises(ValueError):
        engine.start_enrol("Bo", ["LEFT", "LEFT", "UP"])


def test_same_face_cannot_be_enrolled_twice(parts, db):
    engine, _, _ = parts
    assert enrol(engine, "Asha")["state"] == "done"
    st = enrol(engine, "Copy")
    assert st["state"] == "failed" and len(db.list_users()) == 1


def test_verify_granted_for_enrolled_and_not_for_stranger(parts):
    engine, _, rec = parts
    enrol(engine)
    assert verify(engine) == "granted"
    rec.current = FakeRecogniser.person(99)
    assert verify(engine) == "not_recognised"


def test_verify_with_nobody_enrolled_or_no_face(parts, monkeypatch):
    engine, det, _ = parts
    assert verify(engine) == "not_recognised"        # empty gallery
    enrol(engine)
    det.faces = []
    assert verify(engine) == "not_recognised"        # nobody in front of camera


def test_error_never_grants_access(parts, monkeypatch):
    engine, _, rec = parts
    enrol(engine)

    def boom(*a):
        raise RuntimeError("model crashed")

    monkeypatch.setattr(rec, "embed", boom)
    assert verify(engine) == "not_recognised"


def test_verify_uses_nearest_face_only(parts):
    engine, det, rec = parts
    enrol(engine)
    det.faces = [make_face(w=90), make_face(w=160)]   # the bigger one is the user; recogniser sees Asha
    assert verify(engine) == "granted"


def test_user_state_exposes_only_four_values(parts):
    engine, _, _ = parts
    assert engine.verify_state == "idle"
    enrol(engine)
    assert verify(engine) in {"granted", "not_recognised"}


def test_signal_detected_inside_window_for_matched_user(db, monkeypatch):
    monkeypatch.setattr(config, "SIGNAL_CAL_S", 0.4)
    monkeypatch.setattr(config, "MOVE_MIN_HOLD_S", 0.05)

    # (until time, pose): rest, LEFT, centre, UP, centre, RIGHT, centre
    steps = [(0.5, (0, 0)), (0.9, (0.3, 0)), (1.2, (0, 0)), (1.6, (0, -0.25)), (1.9, (0, 0)), (2.3, (-0.3, 0))]

    def script(t):
        return next((pose for until, pose in steps if t < until), (0, 0))

    engine = Engine(db, FakeCamera(), FakeDetector(), FakeRecogniser(), FakePose(script), enrol_gap_s=0, window_s=2.8)
    enrol(engine, sequence=("LEFT", "UP", "RIGHT"))
    assert verify(engine) == "granted"
    a = engine.last_analysis
    assert a.signal.detected and [e.move for e in a.signal.events] == ["LEFT", "UP", "RIGHT"]


def test_no_signal_when_user_just_sits_still(parts):
    engine, _, _ = parts
    enrol(engine)
    assert verify(engine) == "granted"
    assert not engine.last_analysis.signal.detected


def test_practice_reports_result_and_saves_nothing(parts, db):
    engine, _, _ = parts
    enrol(engine)
    uid = db.list_users()[0]["id"]
    assert engine.start_practice(uid)
    assert wait_until(lambda: engine.practice_status()["state"] == "done")
    st = engine.practice_status()
    assert st["detected"] is False and st["face_seen"] is True
    with pytest.raises(ValueError):
        engine.start_practice(9999)


def test_next_check_can_start_the_instant_a_result_is_shown(parts):
    """Regression: 'granted' used to appear a few ms before the camera was released."""
    engine, _, rec = parts
    enrol(engine)
    for _ in range(5):
        assert verify(engine) == "granted"       # verify() starts immediately after the previous result
