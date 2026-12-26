import csv
import io

import numpy as np
import pytest
from fastapi.testclient import TestClient

from scripts.create_staff import create_staff
from silentsos import config
from silentsos.pipeline import Engine
from silentsos.web.app import create_app

from .conftest import FakeCamera, FakeDetector, FakePose, FakeRecogniser, make_face, wait_until
from .test_silence import STEPS, WINDOW, signal_script


@pytest.fixture
def env(db, monkeypatch):
    monkeypatch.setattr(config, "SIGNAL_CAL_S", 0.3)
    monkeypatch.setattr(config, "MOVE_MIN_HOLD_S", 0.05)
    monkeypatch.setattr(config, "SECOND_MIN_S", 0.4)
    det, pose, rec = FakeDetector(), FakePose(), FakeRecogniser()
    engine = Engine(db, FakeCamera(), det, rec, pose, enrol_gap_s=0, window_s=WINDOW)
    assert engine.start_enrol("Asha", ["LEFT", "UP", "RIGHT"])
    assert wait_until(lambda: engine.enrol_status()["state"] == "done")
    create_staff(db, "boss", "bosspassword1", "admin")
    create_staff(db, "ola", "operatorpass1", "operator")
    client = TestClient(create_app(engine, db, secret_key="t"), follow_redirects=False)
    return engine, det, pose, rec, db, client


def run_trial(engine, label, lighting="dim"):
    assert engine.start_trial(label, lighting)
    assert wait_until(lambda: engine.trial_status()["state"] in ("done", "failed"), timeout=15)
    return engine.trial_status()


def test_duress_trial_with_signal_is_recorded_as_a_detected_alert(env):
    engine, det, pose, rec, db, client = env
    pose.script = signal_script
    st = run_trial(engine, "duress", "dim")
    r = st["result"]
    assert r["identified"] and r["alert"] and r["risk"] == "HIGH" and r["delay_s"] > 0
    t = db.list_trials()[0]
    assert (t["label"], t["lighting"], t["identified"], t["alert"], t["signal_detected"]) == ("duress", "dim", 1, 1, 1)
    assert t["alert_delay_s"] == pytest.approx(r["delay_s"]) and t["brightness"] is not None
    assert db.list_events() == []                         # trials never show up on the operator dashboard
    assert len(db.list_events(include_test=True)) == 1


def test_normal_trial_without_signal_is_no_alert(env):
    engine, *_ , db, client = env
    r = run_trial(engine, "normal", "bright")["result"]
    assert r["identified"] and not r["alert"] and r["risk"] == "NORMAL" and r["delay_s"] is None


def test_second_person_only_is_low_and_not_an_alert_in_trials(env):
    engine, det, *_ , db, client = env
    det.faces = [make_face(150), make_face(120)]
    r = run_trial(engine, "normal")["result"]
    assert r["risk"] == "LOW" and r["alert"] is False


def test_unrecognised_person_is_counted_separately(env):
    engine, det, pose, rec, db, client = env
    rec.current = FakeRecogniser.person(77)
    r = run_trial(engine, "duress")["result"]
    assert r["identified"] is False
    assert db.list_trials()[0]["identified"] == 0


def test_bad_labels_rejected(env):
    engine, *_ = env
    with pytest.raises(ValueError):
        engine.start_trial("maybe", "dim")
    with pytest.raises(ValueError):
        engine.start_trial("normal", "disco")


def test_trial_pages_are_admin_only_and_csv_matches_trials(env):
    engine, det, pose, rec, db, client = env
    db.add_trial("normal", "bright", None, True, "NORMAL")
    db.add_trial("duress", "dim", None, True, "HIGH", True, True, False, 6.3, 120.0)
    for path in ["/staff/trials", "/staff/trials.csv", "/staff/api/metrics", "/staff/api/trials"]:
        assert client.get(path).status_code in (303, 401)
    client.post("/staff/login", data={"username": "ola", "password": "operatorpass1"})
    for path in ["/staff/trials", "/staff/trials.csv", "/staff/api/metrics"]:
        assert client.get(path).status_code == 403
    assert client.post("/staff/api/trials/start", json={"label": "normal", "lighting": "dim"}).status_code == 403
    client.post("/staff/logout")
    client.post("/staff/login", data={"username": "boss", "password": "bosspassword1"})
    rows = list(csv.DictReader(io.StringIO(client.get("/staff/trials.csv").text)))
    assert [r["label"] for r in rows] == ["normal", "duress"] and rows[1]["alert_delay_s"] == "6.3"
    m = client.get("/staff/api/metrics").json()["overall"]
    assert m["trials"] == 2 and m["duress"]["rate"] == 1.0 and m["normal"]["per_100"] == 0.0
    tid = db.list_trials()[0]["id"]
    assert client.post(f"/staff/api/trials/{tid}/delete").status_code == 200
    assert len(db.list_trials()) == 1


def test_deleting_a_user_keeps_trial_numbers_but_not_who(env):
    engine, det, pose, rec, db, client = env
    uid = db.list_users()[0]["id"]
    db.add_trial("normal", "dim", uid, True, "NORMAL")
    db.delete_user(uid)
    t = db.list_trials()[0]
    assert t["user_id"] is None and t["label"] == "normal"
