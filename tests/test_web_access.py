import pytest
from fastapi.testclient import TestClient

from scripts.create_staff import create_staff
from silentsos.pipeline import Engine
from silentsos.web.app import create_app
from silentsos.web.auth import LoginGuard, hash_password, verify_password

from .conftest import FakeCamera, FakeDetector, FakeRecogniser


def test_password_hashing():
    h = hash_password("correct horse battery")
    assert "correct" not in h
    assert verify_password("correct horse battery", h)
    assert not verify_password("wrong password", h)
    assert not verify_password("x", "garbage")


def test_login_guard_locks_then_unlocks():
    t = [0.0]
    g = LoginGuard(max_fails=3, lock_s=60, clock=lambda: t[0])
    for _ in range(3):
        g.record_failure("Ann")
    assert g.is_locked("ann")
    t[0] = 61
    assert not g.is_locked("ann")


@pytest.fixture
def client(db):
    create_staff(db, "boss", "bosspassword1", "admin")
    create_staff(db, "ola", "operatorpass1", "operator")
    engine = Engine(db, FakeCamera(), FakeDetector(), FakeRecogniser(), enrol_gap_s=0)
    return TestClient(create_app(engine, db, secret_key="test"), follow_redirects=False)


def login(client, user, pw):
    return client.post("/staff/login", data={"username": user, "password": pw})


def test_staff_pages_need_login(client):
    for path in ["/staff", "/staff/users", "/staff/enrol"]:
        r = client.get(path)
        assert r.status_code == 303 and r.headers["location"] == "/staff/login"
    assert client.get("/staff/api/enrol/status").status_code == 401
    assert client.post("/staff/api/enrol/start", json={}).status_code == 401
    assert client.post("/staff/users/1/delete").status_code == 303   # redirected to login, not executed


def test_wrong_password_rejected_and_locked_after_five(client):
    for _ in range(5):
        assert "Wrong username" in login(client, "boss", "nope").text
    assert "Too many attempts" in login(client, "boss", "bosspassword1").text


def test_operator_cannot_enrol_or_delete(client, db):
    uid = db.add_user("Asha", ["LEFT", "RIGHT", "UP"], [FakeRecogniser.person(1)], "1")
    assert login(client, "ola", "operatorpass1").status_code == 303
    assert client.get("/staff").status_code == 200
    assert client.get("/staff/enrol").status_code == 403
    assert client.get("/staff/users").status_code == 403
    assert client.post("/staff/api/enrol/start", json={"consent": True, "name": "X", "sequence": ["UP", "DOWN", "UP"]}).status_code == 403
    assert client.post(f"/staff/users/{uid}/delete").status_code == 403
    assert db.get_user_name(uid) == "Asha"


def test_admin_enrol_needs_consent_and_can_delete(client, db):
    assert login(client, "boss", "bosspassword1").status_code == 303
    body = {"name": "Asha", "consent": False, "sequence": ["LEFT", "RIGHT", "UP"]}
    assert client.post("/staff/api/enrol/start", json=body).status_code == 400
    assert db.list_users() == []
    body["consent"] = True
    assert client.post("/staff/api/enrol/start", json=dict(body, sequence=["UP", "UP", "LEFT"])).status_code == 400
    uid = db.add_user("Asha", ["LEFT", "RIGHT", "UP"], [FakeRecogniser.person(1)], "1")
    assert client.post(f"/staff/users/{uid}/delete").status_code == 303
    assert db.list_users() == []


def test_user_screen_is_public_and_leaks_nothing_extra(client):
    assert client.get("/").status_code == 200
    r = client.get("/api/verify/status")
    assert set(r.json()) == {"state"} and r.json()["state"] == "idle"
