"""Staff area: login, user list/deletion, enrolment. Admin-only parts are checked on the server."""
import base64
import csv
import io

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import JSONResponse, RedirectResponse, Response

from .. import config
from ..logic.metrics import compute_metrics
from ..storage import clips
from . import auth
from .user_routes import NO_STORE, video_response

router = APIRouter(prefix="/staff")


def _page(request, name, **ctx):
    ctx.setdefault("session", request.session)
    return request.app.state.templates.TemplateResponse(request, name, ctx)


@router.get("/login")
async def login_page(request: Request):
    return _page(request, "staff_login.html", error=None)


@router.post("/login")
async def login(request: Request, username: str = Form(""), password: str = Form("")):
    guard = request.app.state.login_guard
    if guard.is_locked(username):
        return _page(request, "staff_login.html", error="Too many attempts. Wait a minute and try again.")
    staff = auth.check_login(request.app.state.db, username, password)
    if staff is None:
        guard.record_failure(username)
        return _page(request, "staff_login.html", error="Wrong username or password.")
    guard.record_success(username)
    request.session.clear()
    request.session.update({"staff_id": staff["id"], "username": staff["username"], "role": staff["role"]})
    return RedirectResponse("/staff", status_code=303)


@router.post("/logout")
async def logout(request: Request):
    request.session.clear()
    return RedirectResponse("/staff/login", status_code=303)


@router.get("", dependencies=[Depends(auth.require_staff)])
async def home(request: Request):
    return _page(request, "staff_home.html")


@router.get("/users", dependencies=[Depends(auth.require_admin)])
async def users_page(request: Request):
    return _page(request, "staff_users.html", users=request.app.state.db.list_users())


@router.post("/users/{user_id}/delete", dependencies=[Depends(auth.require_admin)])
async def delete_user(request: Request, user_id: int):
    request.app.state.db.delete_user(user_id)
    return RedirectResponse("/staff/users", status_code=303)


@router.get("/enrol", dependencies=[Depends(auth.require_admin)])
async def enrol_page(request: Request):
    return _page(request, "staff_enrol.html", consent_text=config.CONSENT_TEXT, moves=config.MOVES,
                 seq_min=config.SEQUENCE_MIN, seq_max=config.SEQUENCE_MAX)


@router.post("/api/enrol/start", dependencies=[Depends(auth.require_admin)])
async def enrol_start(request: Request):
    body = await request.json()
    if body.get("consent") is not True:
        return JSONResponse({"ok": False, "error": "The volunteer must give consent first."}, status_code=400)
    try:
        started = request.app.state.engine.start_enrol(body.get("name"), body.get("sequence"))
    except ValueError as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=400)
    if not started:
        return JSONResponse({"ok": False, "error": "The camera is busy. Try again in a moment."}, status_code=409)
    return JSONResponse({"ok": True}, headers=NO_STORE)


@router.get("/api/enrol/status", dependencies=[Depends(auth.require_admin)])
async def enrol_status(request: Request):
    return JSONResponse(request.app.state.engine.enrol_status(), headers=NO_STORE)


@router.post("/api/enrol/cancel", dependencies=[Depends(auth.require_admin)])
async def enrol_cancel(request: Request):
    request.app.state.engine.cancel_enrol()
    return JSONResponse({"ok": True})


@router.get("/video", dependencies=[Depends(auth.require_staff)])
async def staff_video(request: Request):
    return video_response(request)


@router.get("/practice", dependencies=[Depends(auth.require_admin)])
async def practice_page(request: Request):
    return _page(request, "staff_practice.html", users=request.app.state.db.list_users())


@router.post("/api/practice/start", dependencies=[Depends(auth.require_admin)])
async def practice_start(request: Request):
    body = await request.json()
    try:
        started = request.app.state.engine.start_practice(int(body.get("user_id")))
    except (ValueError, TypeError) as e:
        return JSONResponse({"ok": False, "error": str(e) or "Choose a user."}, status_code=400)
    if not started:
        return JSONResponse({"ok": False, "error": "The camera is busy."}, status_code=409)
    return JSONResponse({"ok": True}, headers=NO_STORE)


@router.get("/api/practice/status", dependencies=[Depends(auth.require_admin)])
async def practice_status(request: Request):
    return JSONResponse(request.app.state.engine.practice_status(), headers=NO_STORE)


# ---------- alert dashboard (operators and admins) ----------
@router.get("/dashboard", dependencies=[Depends(auth.require_staff)])
async def dashboard_page(request: Request):
    return _page(request, "staff_dashboard.html")


@router.get("/api/alerts", dependencies=[Depends(auth.require_staff)])
async def alerts(request: Request, status: str = "pending", include_low: int = 0):
    if status not in ("pending", "confirmed", "false_alarm", "all"):
        return JSONResponse({"error": "bad status"}, status_code=400)
    rows = request.app.state.db.list_events(alerts_only=not include_low,
                                            status=None if status == "all" or include_low else status)
    if include_low and status != "all":
        rows = [r for r in rows if r["review_status"] == status or not r["is_alert"]]
    pending = len(request.app.state.db.list_events(alerts_only=True, status="pending"))
    return JSONResponse({"pending_count": pending, "alerts": [
        {"id": r["id"], "time": r["created_at"], "user": r["user_name"], "risk": r["risk"],
         "reasons": r["reasons"], "status": r["review_status"], "reviewed_by": r["reviewed_by"],
         "reviewed_at": r["reviewed_at"], "clip_id": r["clip_id"], "is_alert": bool(r["is_alert"])}
        for r in rows]}, headers=NO_STORE)


@router.post("/api/events/{event_id}/review", dependencies=[Depends(auth.require_staff)])
async def review(request: Request, event_id: int):
    body = await request.json()
    decision = body.get("decision")
    if decision not in ("confirmed", "false_alarm"):
        return JSONResponse({"ok": False, "error": "decision must be confirmed or false_alarm"}, status_code=400)
    done = request.app.state.db.set_review(event_id, decision, request.session["username"])
    if not done:
        return JSONResponse({"ok": False, "error": "This alert was already reviewed, or does not exist."},
                            status_code=409)
    return JSONResponse({"ok": True})


@router.get("/api/clips/{clip_id}", dependencies=[Depends(auth.require_staff)])
async def clip(request: Request, clip_id: int):
    db = request.app.state.db
    name = db.get_clip_file(clip_id)
    path = (db.clips_dir / name) if (name and db.clips_dir) else None
    if path is None or not path.exists():
        return JSONResponse({"error": "clip not available (it may have expired)"}, status_code=404)
    fps, jpegs = clips.load_clip(db.crypto, path)
    return JSONResponse({"fps": fps, "frames": [base64.b64encode(j).decode() for j in jpegs]}, headers=NO_STORE)


# ---------- test mode and metrics (admin only) ----------
@router.get("/trials", dependencies=[Depends(auth.require_admin)])
async def trials_page(request: Request):
    return _page(request, "staff_trials.html")


@router.post("/api/trials/start", dependencies=[Depends(auth.require_admin)])
async def trial_start(request: Request):
    body = await request.json()
    try:
        started = request.app.state.engine.start_trial(body.get("label"), body.get("lighting"))
    except ValueError as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=400)
    if not started:
        return JSONResponse({"ok": False, "error": "The camera is busy."}, status_code=409)
    return JSONResponse({"ok": True}, headers=NO_STORE)


@router.get("/api/trials/status", dependencies=[Depends(auth.require_admin)])
async def trial_status(request: Request):
    return JSONResponse(request.app.state.engine.trial_status(), headers=NO_STORE)


@router.get("/api/trials", dependencies=[Depends(auth.require_admin)])
async def trials_list(request: Request):
    return JSONResponse({"trials": request.app.state.db.list_trials()}, headers=NO_STORE)


@router.get("/api/metrics", dependencies=[Depends(auth.require_admin)])
async def metrics(request: Request):
    return JSONResponse(compute_metrics(request.app.state.db.list_trials()), headers=NO_STORE)


@router.post("/api/trials/{trial_id}/delete", dependencies=[Depends(auth.require_admin)])
async def trial_delete(request: Request, trial_id: int):
    ok = request.app.state.db.delete_trial(trial_id)
    return JSONResponse({"ok": ok}, status_code=200 if ok else 404)


@router.get("/trials.csv", dependencies=[Depends(auth.require_admin)])
async def trials_csv(request: Request):
    cols = ["id", "created_at", "label", "lighting", "identified", "risk", "alert", "signal_detected",
            "second_detected", "alert_delay_s", "brightness"]
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(cols)
    for tr in reversed(request.app.state.db.list_trials()):
        w.writerow([tr[c] for c in cols])
    return Response(buf.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": "attachment; filename=silentsos_trials.csv"})
