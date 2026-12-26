from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

from scripts.create_staff import create_staff
from silentsos.pipeline import Engine
from silentsos.storage import clips
from silentsos.vision.blur import blurred_jpeg
from silentsos.web.app import create_app

from .conftest import FakeCamera, FakeDetector, FakePose, FakeRecogniser


@pytest.fixture
def env(db, crypto):
    create_staff(db, "ola", "operatorpass1", "operator")
    uid = db.add_user("Asha", ["LEFT", "RIGHT", "UP"], [np.ones(128, np.float32)], "1")
    engine = Engine(db, FakeCamera(), FakeDetector(), FakeRecogniser(), FakePose())
    client = TestClient(create_app(engine, db, secret_key="t"), follow_redirects=False)
    return client, db, crypto, uid


def alert(db, crypto, uid, risk="HIGH", reasons=("Secret head-movement sequence detected",), expires_h=24, test=False):
    jpegs = [blurred_jpeg(np.full((120, 160, 3), 90, np.uint8), None)] * 3
    name = clips.new_filename()
    clips.save_clip(crypto, db.clips_dir / name, jpegs, 10)
    eid = db.add_event(uid, risk, list(reasons), True, is_test=test)
    cid = db.add_clip(eid, name, (datetime.now(timezone.utc) + timedelta(hours=expires_h)).isoformat(timespec="seconds"))
    return eid, cid


def login(client):
    assert client.post("/staff/login", data={"username": "ola", "password": "operatorpass1"}).status_code == 303


def test_dashboard_requires_login(env):
    client, *_ = env
    assert client.get("/staff/dashboard").status_code == 303
    for path in ["/staff/api/alerts", "/staff/api/clips/1"]:
        assert client.get(path).status_code == 401
    assert client.post("/staff/api/events/1/review", json={"decision": "confirmed"}).status_code == 401


def test_alert_list_shows_time_user_risk_reasons_and_hides_test_trials(env):
    client, db, crypto, uid = env
    alert(db, crypto, uid, "CRITICAL", ["a", "b"])
    alert(db, crypto, uid, test=True)
    login(client)
    data = client.get("/staff/api/alerts").json()
    assert data["pending_count"] == 1 and len(data["alerts"]) == 1
    a = data["alerts"][0]
    assert a["user"] == "Asha" and a["risk"] == "CRITICAL" and a["reasons"] == ["a", "b"] and a["time"] and a["clip_id"]


def test_low_events_only_listed_when_asked_and_cannot_be_reviewed(env):
    client, db, crypto, uid = env
    low = db.add_event(uid, "LOW", ["Second person close to the user for 3.4 s"], False)
    login(client)
    assert client.get("/staff/api/alerts").json()["alerts"] == []
    assert [a["risk"] for a in client.get("/staff/api/alerts?include_low=1").json()["alerts"]] == ["LOW"]
    assert client.post(f"/staff/api/events/{low}/review", json={"decision": "confirmed"}).status_code == 409


def test_confirm_and_false_alarm_are_saved_once(env):
    client, db, crypto, uid = env
    e1, _ = alert(db, crypto, uid)
    e2, _ = alert(db, crypto, uid)
    login(client)
    assert client.post(f"/staff/api/events/{e1}/review", json={"decision": "confirmed"}).json() == {"ok": True}
    assert client.post(f"/staff/api/events/{e2}/review", json={"decision": "false_alarm"}).status_code == 200
    assert client.post(f"/staff/api/events/{e1}/review", json={"decision": "false_alarm"}).status_code == 409
    assert client.post(f"/staff/api/events/{e1}/review", json={"decision": "maybe"}).status_code == 400
    ev = db.get_event(e1)
    assert ev["review_status"] == "confirmed" and ev["reviewed_by"] == "ola" and ev["reviewed_at"]
    assert db.get_event(e2)["review_status"] == "false_alarm"
    assert client.get("/staff/api/alerts?status=pending").json()["alerts"] == []
    assert len(client.get("/staff/api/alerts?status=confirmed").json()["alerts"]) == 1
    assert len(client.get("/staff/api/alerts?status=all").json()["alerts"]) == 2


def test_clip_plays_back_and_is_gone_after_expiry_purge(env):
    client, db, crypto, uid = env
    _, cid = alert(db, crypto, uid)
    login(client)
    d = client.get(f"/staff/api/clips/{cid}").json()
    assert d["fps"] == 10 and len(d["frames"]) == 3
    from silentsos.storage.retention import purge_expired
    purge_expired(db, datetime.now(timezone.utc) + timedelta(hours=25))
    assert client.get(f"/staff/api/clips/{cid}").status_code == 404
    assert client.get("/staff/api/alerts").json()["alerts"][0]["clip_id"] is None   # shows "expired"


def test_dashboard_script_never_uses_innerhtml():
    js = (Path(__file__).resolve().parent.parent / "silentsos/web/static/dashboard.js").read_text()
    assert "innerHTML" not in js and "insertAdjacentHTML" not in js
