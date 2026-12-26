"""Screenshots of the REAL QuietSOS pages, filled with SIMULATED demo data (illustrated scene, fake head movements).

Starts the real web app on a throwaway database, then uses headless Chrome to photograph the pages.
Output: website/assets/shots/*.png
"""
import base64, json, subprocess, sys, tempfile, threading, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "marketing"))

import numpy as np  # noqa: E402
import uvicorn  # noqa: E402
from cryptography.fernet import Fernet  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import cv2  # noqa: E402
from quietsos import config  # noqa: E402
from quietsos.pipeline import Engine  # noqa: E402
from quietsos.storage.crypto import Crypto  # noqa: E402
from quietsos.storage.db import Database  # noqa: E402
from quietsos.vision.detector import Face  # noqa: E402
from quietsos.web.app import create_app  # noqa: E402
from quietsos.web.auth import hash_password  # noqa: E402

CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
OUT = ROOT / "website" / "assets" / "shots"; OUT.mkdir(parents=True, exist_ok=True)
PORT = 8765

config.RESULT_SHOW_S = 9999          # keep the result on screen for the photo; every detection rule stays at its real default
# the same illustration as the website (marketing/make_scene.py), scaled to the camera's 640x480
scene = cv2.resize(cv2.imread(str(ROOT / "website" / "assets" / "clip-original.png")), (640, 480), interpolation=cv2.INTER_AREA)
USER_BOX, BYST_BOX = (263, 157, 114, 149), (437, 153, 81, 106)
face = lambda b: Face(*b, 0.95, np.zeros(15, np.float32))
USER, BYST = face(USER_BOX), face(BYST_BOX)

class Cam:
    def read(self): return scene.copy()
class Det:
    faces = [USER]
    def detect(self, f): return list(self.faces)
class Rec:
    def embed(self, f, fc):
        v = np.random.default_rng(5).normal(size=128).astype(np.float32) + np.random.normal(scale=.02, size=128).astype(np.float32)
        return v / np.linalg.norm(v)
class Pose:
    script = staticmethod(lambda t: (0, 0))
    def measure(self, f, fc, t=None): return self.script(t or 0)
steps = [(1.3, (0, 0)), (1.7, (0.3, 0)), (2.1, (0, 0)), (2.5, (0, -0.25)), (2.9, (0, 0)), (3.3, (-0.3, 0))]   # rest, LEFT, UP, RIGHT
SIGNAL = lambda t: next((p for u, p in steps if t < u), (0, 0))

tmp = Path(tempfile.mkdtemp(prefix="quietsos_shots_"))
db = Database(tmp / "s.db", Crypto(Fernet.generate_key()), tmp / "clips"); db.init_schema()
db.add_staff("operator", hash_password("operatorpass1"), "operator"); db.add_staff("admin", hash_password("adminpassword1"), "admin")
det, pose = Det(), Pose()
engine = Engine(db, Cam(), det, Rec(), pose, enrol_gap_s=0)        # default 6-second window
engine.preview_detector = det
app = create_app(engine, db, secret_key="shots")

class Inject:                        # adds a pre-made login cookie, only inside this screenshot script
    def __init__(self, a): self.a, self.cookie = a, None
    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and self.cookie:
            scope = dict(scope, headers=[(k, v) for k, v in scope["headers"] if k != b"cookie"] + [(b"cookie", self.cookie.encode())])
        await self.a(scope, receive, send)
wrapped = Inject(app)
server = uvicorn.Server(uvicorn.Config(wrapped, host="127.0.0.1", port=PORT, log_level="error"))
threading.Thread(target=server.run, daemon=True).start()
while not server.started: time.sleep(0.05)

def cookie_for(user, pw):
    c = TestClient(app, follow_redirects=False); c.post("/staff/login", data={"username": user, "password": pw})
    return "quietsos_staff=" + c.cookies.get("quietsos_staff")
ADMIN, OPER = cookie_for("admin", "adminpassword1"), cookie_for("operator", "operatorpass1")

def wait(fn, t=30):
    end = time.time() + t
    while time.time() < end and not fn(): time.sleep(0.02)

# ---- build realistic demo data by running the real engine ----
engine.start_enrol("Volunteer A", ["LEFT", "UP", "RIGHT"]); wait(lambda: engine.enrol_status()["state"] != "running")
client = TestClient(app)
for sig, sec in [(1, 0), (0, 1), (1, 1), (1, 0)]:
    det.faces = [USER] + ([BYST] if sec else []); pose.script = SIGNAL if sig else (lambda t: (0, 0))
    client.post("/api/verify/start"); wait(lambda: engine.verify_state != "checking"); wait(lambda: not engine._busy); time.sleep(0.6)
ev = {e["id"]: e for e in db.list_events(alerts_only=False)}
first_high = min(i for i, e in ev.items() if e["risk"] == "HIGH")
db.set_review(first_high, "confirmed", "operator")
det.faces = [USER]; pose.script = lambda t: (0, 0)

def shot(name, path, cookie=None, w=1440, h=900, budget=3500):
    wrapped.cookie = cookie
    out = OUT / f"{name}.png"
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run", "--disable-extensions",
                    f"--user-data-dir={tmp / ('chrome_' + name)}", f"--window-size={w},{h}", "--force-device-scale-factor=1",
                    f"--virtual-time-budget={budget}", f"--screenshot={out}", f"http://127.0.0.1:{PORT}{path}"],
                   timeout=90, capture_output=True)
    print(f"{name:16}", "ok" if out.exists() and out.stat().st_size > 5000 else "FAILED")

engine._verify_state = "idle"
shot("user-idle", "/")
engine._verify_state = "checking"; shot("user-checking", "/")
engine._verify_state = "granted"; engine._verify_done_at = time.monotonic(); shot("user-granted", "/", budget=2000)
shot("dashboard", "/staff/dashboard", OPER)
shot("dashboard-all", "/staff/dashboard?x=1", OPER)
shot("enrol", "/staff/enrol", ADMIN)
shot("practice", "/staff/practice", ADMIN)
shot("trials", "/staff/trials", ADMIN)
shot("users", "/staff/users", ADMIN)
shot("login", "/staff/login")
server.should_exit = True
