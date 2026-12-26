"""The user screen must look and sound the same for every risk level."""
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from silentsos import config
from silentsos.logic.risk import Risk
from silentsos.pipeline import Engine
from silentsos.web.app import create_app

from .conftest import FakeCamera, FakeDetector, FakePose, FakeRecogniser, make_face, wait_until

WINDOW = 1.6
STEPS = [(0.3, (0, 0)), (0.5, (0.3, 0)), (0.7, (0, 0)), (0.9, (0, -0.25)), (1.1, (0, 0)), (1.3, (-0.3, 0))]


def signal_script(t):                     # rest, LEFT, centre, UP, centre, RIGHT, centre
    return next((pose for until, pose in STEPS if t < until), (0, 0))


@pytest.fixture
def setup(db, monkeypatch):
    monkeypatch.setattr(config, "SIGNAL_CAL_S", 0.3)
    monkeypatch.setattr(config, "MOVE_MIN_HOLD_S", 0.05)
    monkeypatch.setattr(config, "SECOND_MIN_S", 0.4)
    det, pose = FakeDetector(), FakePose()
    engine = Engine(db, FakeCamera(), det, FakeRecogniser(), pose, enrol_gap_s=0, window_s=WINDOW)
    assert engine.start_enrol("Asha", ["LEFT", "UP", "RIGHT"])
    assert wait_until(lambda: engine.enrol_status()["state"] == "done")
    client = TestClient(create_app(engine, db, secret_key="t"))
    return engine, det, pose, db, client


def run(engine, det, pose, client, signal, second):
    det.faces = [make_face(150)] + ([make_face(120)] if second else [])
    pose.script = signal_script if signal else (lambda t: (0, 0))
    seen, t0 = [], time.monotonic()
    assert client.post("/api/verify/start").json() == {"ok": True}
    while True:
        body = client.get("/api/verify/status").text
        seen.append(body)
        if '"checking"' not in body:
            break
        time.sleep(0.01)
    return seen, time.monotonic() - t0


SCENARIOS = [(False, False, Risk.NORMAL), (False, True, Risk.LOW), (True, False, Risk.HIGH), (True, True, Risk.CRITICAL)]


def test_user_sees_identical_responses_and_timing_for_all_four_risk_levels(setup):
    engine, det, pose, db, client = setup
    results = {}
    for signal, second, level in SCENARIOS:
        seen, elapsed = run(engine, det, pose, client, signal, second)
        assert engine.last_analysis.assessment.level is level          # the scenario really produced that level
        results[level] = (seen, elapsed)
        wait_until(lambda: not engine._busy)
        time.sleep(0.4)                                                # let the background save finish
    finals = {lvl: r[0][-1] for lvl, r in results.items()}
    assert set(finals.values()) == {'{"state":"granted"}'}             # same final response, byte for byte
    for lvl, (seen, _) in results.items():
        assert set(seen) <= {'{"state":"checking"}', '{"state":"granted"}'}, lvl
    times = [r[1] for r in results.values()]
    assert all(t >= WINDOW - 0.05 for t in times)                      # every matched user waits the full window
    assert max(times) - min(times) < 0.35                              # and no level is slower or faster


def test_what_gets_saved_for_each_level(setup):
    engine, det, pose, db, client = setup
    for signal, second, level in SCENARIOS:
        run(engine, det, pose, client, signal, second)
        wait_until(lambda: not engine._busy)
        time.sleep(0.4)
    events = {e["risk"]: e for e in db.list_events(alerts_only=False)}
    assert "NORMAL" not in events                                      # normal: nothing kept
    assert events["LOW"]["is_alert"] == 0 and events["LOW"]["clip_id"] is None   # low: logged, no alert, no clip
    for lvl in ("HIGH", "CRITICAL"):
        assert events[lvl]["is_alert"] == 1 and events[lvl]["review_status"] == "pending"
        assert events[lvl]["clip_id"] is not None
    assert len(events["CRITICAL"]["reasons"]) == 2 and len(events["HIGH"]["reasons"]) == 1
    assert len(list(db.clips_dir.glob("*.clip"))) == 2


def test_slow_saving_never_delays_the_answer(setup, monkeypatch):
    engine, det, pose, db, client = setup
    monkeypatch.setattr(engine, "_record", lambda *a: time.sleep(1.5))
    seen, elapsed = run(engine, det, pose, client, True, True)
    assert seen[-1] == '{"state":"granted"}' and elapsed < WINDOW + 0.4
    assert db.list_events(alerts_only=False) == []                     # still saving; user already answered


def test_a_saving_error_does_not_change_the_answer(setup, monkeypatch):
    engine, det, pose, db, client = setup

    def boom(*a):
        raise RuntimeError("disk full")

    monkeypatch.setattr(engine, "_record", boom)
    seen, _ = run(engine, det, pose, client, True, False)
    assert seen[-1] == '{"state":"granted"}'


def test_user_page_has_no_sound_and_no_risk_wording():
    web = Path(__file__).resolve().parent.parent / "silentsos" / "web"
    text = "".join((web / f).read_text().lower() for f in ("templates/user.html", "static/user.js"))
    for banned in ("<audio", "new audio", "audiocontext", "speechsynthesis", "beep", ".play(", "vibrate",
                   "alert(", "critical", "high", "risk", "duress", "signal", "second person"):
        assert banned not in text, banned
