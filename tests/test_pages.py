"""Every page must actually render (template errors only show up when a page is drawn)."""
import numpy as np
import pytest
from fastapi.testclient import TestClient

from scripts.create_staff import create_staff
from silentsos.pipeline import Engine
from silentsos.web.app import create_app

from .conftest import FakeCamera, FakeDetector, FakePose, FakeRecogniser

ADMIN_PAGES = {"/staff": "Welcome", "/staff/dashboard": "Alerts", "/staff/enrol": "Enrol a volunteer",
               "/staff/users": "Enrolled users", "/staff/practice": "Practice the secret signal",
               "/staff/trials": "Test mode"}


@pytest.fixture
def client(db):
    create_staff(db, "boss", "bosspassword1", "admin")
    create_staff(db, "ola", "operatorpass1", "operator")
    db.add_user("Asha <b>", ["LEFT", "RIGHT", "UP"], [np.ones(128, np.float32)], "1")
    engine = Engine(db, FakeCamera(), FakeDetector(), FakeRecogniser(), FakePose())
    return TestClient(create_app(engine, db, secret_key="t"), follow_redirects=False)


def test_all_admin_pages_render(client):
    client.post("/staff/login", data={"username": "boss", "password": "bosspassword1"})
    for path, text in ADMIN_PAGES.items():
        r = client.get(path)
        assert r.status_code == 200 and text in r.text, path
    assert "Asha &lt;b&gt;" in client.get("/staff/users").text          # names are escaped


def test_operator_sees_only_dashboard_pages(client):
    client.post("/staff/login", data={"username": "ola", "password": "operatorpass1"})
    assert client.get("/staff").status_code == 200 and client.get("/staff/dashboard").status_code == 200
    for path in ("/staff/enrol", "/staff/users", "/staff/practice", "/staff/trials"):
        assert client.get(path).status_code == 403, path
    assert client.post("/staff/api/practice/start", json={"user_id": 1}).status_code == 403
    assert "Enrol" not in client.get("/staff").text                      # no admin links shown to operators


def test_static_files_served(client):
    for f in ("style.css", "user.js", "enrol.js", "practice.js", "dashboard.js", "trials.js"):
        assert client.get(f"/static/{f}").status_code == 200, f


def test_common_wrong_addresses_go_to_the_right_page(client):
    expected = {"/dashboard": "/staff/dashboard", "/alerts": "/staff/dashboard", "/staff/alerts": "/staff/dashboard",
                "/enrol": "/staff/enrol", "/login": "/staff/login", "/admin": "/staff", "/metrics": "/staff/trials",
                "/staff/metrics": "/staff/trials", "/users": "/staff/users", "/practice": "/staff/practice"}
    for src, dst in expected.items():
        r = client.get(src)
        assert r.status_code == 303 and r.headers["location"] == dst, src


def test_typing_staff_logout_does_not_log_you_out_or_error(client):
    client.post("/staff/login", data={"username": "boss", "password": "bosspassword1"})
    assert client.get("/staff/logout").status_code == 303
    assert client.get("/staff").status_code == 200                       # still logged in: logout stays a POST


def test_unknown_pages_get_a_friendly_page_and_apis_keep_json(client):
    r = client.get("/no/such/page")
    assert r.status_code == 404 and "Page not found" in r.text and "/no/such/page" in r.text
    assert client.get("/api/nothing").json() == {"detail": "Not Found"}
    assert client.get("/favicon.ico").status_code == 204


def test_unknown_path_text_is_escaped(client):
    r = client.get("/<script>alert(1)</script>")
    assert r.status_code == 404 and "<script>alert(1)</script>" not in r.text
