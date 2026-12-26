"""The Engine connects camera, detector, recogniser, head pose and database.

Only one camera job (enrolment, verification or practice) runs at a time.
The user-facing state exposed to the web is ONLY: idle / checking / granted / not_recognised.
Who was matched, and any signal or risk result, stay inside the Engine / staff area.
"""
import logging
import sqlite3
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from . import config
from .logic.matching import identify, majority
from .logic.risk import Risk, assess, is_alert
from .logic.second_person import detect_second_person
from .logic.signal import Sample, detect_signal, validate_sequence
from .storage import clips
from .vision.blur import blurred_jpeg
from .vision.detector import Face, nearest_face

log = logging.getLogger("silentsos")


@dataclass
class FrameObs:
    """What was seen in one frame (numbers only, no identities for bystanders)."""
    t: float                      # seconds since the window started
    user: Face | None             # nearest face
    others: list = field(default_factory=list)
    pose: tuple | None = None     # (yaw, pitch) of the user


@dataclass
class Window:
    obs: list
    jpegs: list                   # blurred, JPEG-encoded clip frames (raw frames are never kept)
    brightness: list              # mean grey level of each clip frame (for lighting checks)
    t0_wall: float                # wall-clock time the window started


@dataclass
class Analysis:
    user_id: int
    signal: object                # SignalResult
    second: object                # SecondResult
    assessment: object            # Assessment (risk level and reasons)


class Engine:
    def __init__(self, db, camera, detector, recogniser, pose_tracker=None, preview_detector=None, *,
                 enrol_gap_s=config.ENROL_GAP_S, window_s=None, frame_interval_s=config.FRAME_INTERVAL_S):
        self.db = db
        self.camera = camera
        self.detector = detector
        self.recogniser = recogniser
        self.pose_tracker = pose_tracker
        self.preview_detector = preview_detector
        self.enrol_gap_s = enrol_gap_s
        self.window_s = window_s if window_s is not None else config.WINDOW_S
        self.frame_interval_s = frame_interval_s
        self._lock = threading.Lock()
        self._busy = False
        self._job_seq = 0     # lets a finishing job release only ITS OWN claim on the camera
        self._verify_state = "idle"
        self._verify_done_at = 0.0
        self._enrol = self._new_enrol_status()
        self._practice = {"state": "idle"}
        self._trial = {"state": "idle"}
        self._cancel = threading.Event()
        self.last_analysis: Analysis | None = None   # internal; never sent to the user screen

    # ---------- job runner ----------
    def _start_job(self, fn, *args) -> bool:
        with self._lock:
            if self._busy:
                return False
            self._busy = True
            self._job_seq += 1
            mine = self._job_seq

        def run():
            try:
                fn(*args)
            except Exception:
                log.exception("camera job crashed")
            finally:
                with self._lock:
                    if self._job_seq == mine:      # never release a newer job's claim
                        self._busy = False

        threading.Thread(target=run, daemon=True).start()
        return True

    def _run_window(self, on_frame, record_clip=False) -> Window:
        """Watch the user for window_s seconds. `on_frame(frame, obs)` may return False to stop early."""
        import cv2

        t0, t0_wall = time.monotonic(), time.time()
        obs, jpegs, brightness, last_clip = [], [], [], -1e9
        while True:
            el = time.monotonic() - t0
            if el >= self.window_s:
                break
            frame = self.camera.read()
            if frame is None:
                time.sleep(0.02)
                continue
            faces = self.detector.detect(frame)
            user = nearest_face(faces)
            others = [f for f in faces if f is not user]
            pose = None
            if user is not None and self.pose_tracker is not None and min(user.w, user.h) >= config.POSE_MIN_FACE_PX:
                pose = self.pose_tracker.measure(frame, user, el)
            o = FrameObs(el, user, others, pose)
            obs.append(o)
            if record_clip and el - last_clip >= 1.0 / config.CLIP_FPS:
                last_clip = el
                box = None if user is None else (user.x, user.y, user.w, user.h)
                jpegs.append(blurred_jpeg(frame, box, [(f.x, f.y, f.w, f.h) for f in others]))
                brightness.append(float(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY).mean()))
            if on_frame(frame, o) is False:
                break
            time.sleep(self.frame_interval_s)
        return Window(obs, jpegs, brightness, t0_wall)

    @staticmethod
    def _samples(win: Window) -> list[Sample]:
        return [Sample(o.t, o.pose[0], o.pose[1]) for o in win.obs if o.pose is not None]

    # ---------- verification ----------
    def start_verify(self) -> bool:
        with self._lock:
            if self._busy:
                return False
            self._verify_state = "checking"
        return self._start_job(self._verify_job)

    @property
    def verify_state(self) -> str:
        with self._lock:
            if self._verify_state in ("granted", "not_recognised") and \
                    time.monotonic() - self._verify_done_at > config.RESULT_SHOW_S:
                self._verify_state = "idle"
            return self._verify_state

    def _finish_verify(self, state, release=True):
        """Publish the final state. The camera is released in the same instant, so anyone who sees
        the result can start the next check straight away."""
        with self._lock:
            self._verify_done_at = time.monotonic()
            self._verify_state = state
            if release:
                self._busy = False

    def _verify_job(self, trial=None):
        win, analysis = None, None
        try:
            gallery = self.db.get_gallery()
            votes, result = [], {"uid": None, "decided": False}

            def on_frame(frame, o):
                if result["decided"] or o.user is None or min(o.user.w, o.user.h) < config.VERIFY_MIN_FACE_PX:
                    return True
                votes.append(identify(self.recogniser.embed(frame, o.user), gallery)[0])
                if len(votes) >= config.VERIFY_FRAMES:
                    result["uid"] = majority(votes, config.VERIFY_AGREE)
                    result["decided"] = True
                    if result["uid"] is None:
                        return False          # stranger: no need to keep watching
                return True

            win = self._run_window(on_frame, record_clip=True)
            uid = result["uid"] if result["decided"] else majority(votes, config.VERIFY_AGREE)
            if uid is not None:
                analysis = self.last_analysis = self._analyse(uid, win)
        except Exception:
            log.exception("verification failed")
            uid, analysis = None, None   # an error must never grant access
        # 1) answer the user first: the same words for every risk level ...
        self._finish_verify("granted" if uid is not None else "not_recognised", release=trial is None)
        # 2) ... then save in the background, so saving time can never show on screen.
        if trial is not None:
            self._finish_trial(trial, uid, analysis, win)
        elif analysis is not None:
            threading.Thread(target=self._record_safely, args=(analysis, win), daemon=True).start()

    def _analyse(self, uid, win: Window) -> Analysis:
        sequence = self.db.get_sequence(uid)
        boxes = [(o.t, None if o.user is None else (o.user.x, o.user.y, o.user.w, o.user.h),
                  [(f.x, f.y, f.w, f.h) for f in o.others]) for o in win.obs]
        signal = detect_signal(self._samples(win), sequence)
        second = detect_second_person(boxes)
        return Analysis(uid, signal, second, assess(signal.detected, second.detected, second.longest_s))

    # ---------- saving results (runs after the user has been answered) ----------
    def _record_safely(self, analysis: Analysis, win: Window):
        try:
            self._record(analysis, win)
        except Exception:
            log.exception("could not save the result")

    def _record(self, analysis: Analysis, win: Window, is_test=False):
        """Save the event (and clip for alerts). Returns (risk level, alert delay in seconds or None)."""
        level = analysis.assessment.level
        if level is Risk.NORMAL:
            return level, None                       # nothing to keep
        alert = is_alert(level)
        clip_name = None
        if alert and win.jpegs and self.db.clips_dir:
            clip_name = clips.new_filename()
            clips.save_clip(self.db.crypto, self.db.clips_dir / clip_name, win.jpegs, config.CLIP_FPS)
        delay = None
        if analysis.signal.detected:
            delay = max(0.0, time.time() - (win.t0_wall + analysis.signal.completed_at))
        try:
            event_id = self.db.add_event(analysis.user_id, level.value, analysis.assessment.reasons, alert,
                                         is_test=is_test, alert_delay_s=delay)
            if clip_name:
                expires = datetime.now(timezone.utc) + timedelta(hours=config.CLIP_TTL_HOURS)
                self.db.add_clip(event_id, clip_name, expires.isoformat(timespec="seconds"))
        except Exception:
            if clip_name:
                (self.db.clips_dir / clip_name).unlink(missing_ok=True)
            raise
        return level, delay

    # ---------- test mode: labelled trials ----------
    def trial_status(self) -> dict:
        with self._lock:
            st = dict(self._trial)
        if st.get("state") == "running":
            st["elapsed"] = round(time.monotonic() - st["started"], 2)
        st.pop("started", None)
        return st

    def start_trial(self, label: str, lighting: str) -> bool:
        """Run one labelled check. The result is stored in the trials table and shown on the staff page only."""
        if label not in ("normal", "duress"):
            raise ValueError("Label must be 'normal' or 'duress'.")
        if lighting not in ("bright", "dim", "backlit"):
            raise ValueError("Lighting must be 'bright', 'dim' or 'backlit'.")
        with self._lock:
            if self._busy:
                return False
            self._verify_state = "checking"
            self._trial = {"state": "running", "started": time.monotonic(), "window_s": self.window_s}
        return self._start_job(self._verify_job, {"label": label, "lighting": lighting})

    def _finish_trial(self, trial, uid, analysis, win):
        try:
            if uid is None or analysis is None:
                self.db.add_trial(trial["label"], trial["lighting"], None, False)
                result = {"identified": False, "risk": None, "alert": False, "delay_s": None}
            else:
                level, delay = self._record(analysis, win, is_test=True)
                bright = sum(win.brightness) / len(win.brightness) if win.brightness else None
                self.db.add_trial(trial["label"], trial["lighting"], uid, True, level.value, is_alert(level),
                                  analysis.signal.detected, analysis.second.detected, delay, bright)
                result = {"identified": True, "risk": level.value, "alert": is_alert(level), "delay_s": delay}
            with self._lock:
                self._trial = {"state": "done", "label": trial["label"], "lighting": trial["lighting"], "result": result}
        except Exception:
            log.exception("could not save the trial")
            with self._lock:
                self._trial = {"state": "failed"}

    # ---------- practice (staff tool: dry run of the signal for one user) ----------
    def practice_status(self) -> dict:
        with self._lock:
            return dict(self._practice)

    def _set_practice(self, **kw):
        with self._lock:
            self._practice.update(kw)

    def start_practice(self, user_id: int) -> bool:
        sequence = self.db.get_sequence(user_id)
        if sequence is None:
            raise ValueError("Unknown user.")
        with self._lock:
            if self._busy:
                return False
            self._practice = {"state": "running", "window_s": self.window_s, "yaw": None, "pitch": None,
                              "elapsed": 0.0}
        return self._start_job(self._practice_job, sequence)

    def _practice_job(self, sequence):
        def on_frame(frame, o):
            self._set_practice(elapsed=round(o.t, 2),
                               yaw=None if o.pose is None else round(o.pose[0], 3),
                               pitch=None if o.pose is None else round(o.pose[1], 3))
            return True

        try:
            win = self._run_window(on_frame)
            res = detect_signal(self._samples(win), sequence)
            self._set_practice(state="done", detected=res.detected,
                               moves_seen=[e.move for e in res.events],
                               face_seen=any(o.user is not None for o in win.obs))
        except Exception:
            log.exception("practice failed")
            self._set_practice(state="failed")

    # ---------- enrolment ----------
    @staticmethod
    def _new_enrol_status(state="idle", collected=0, message=""):
        return {"state": state, "collected": collected, "target": config.ENROL_SAMPLES, "message": message}

    def enrol_status(self) -> dict:
        with self._lock:
            return dict(self._enrol)

    def _set_enrol(self, **kw):
        with self._lock:
            self._enrol.update(kw)

    def start_enrol(self, name: str, sequence) -> bool:
        """Validate then start capturing samples. Raises ValueError for bad input."""
        name = (name or "").strip()
        if not 1 <= len(name) <= 60:
            raise ValueError("Enter a name (1 to 60 characters).")
        if self.db.name_exists(name):
            raise ValueError("A user with that name already exists.")
        sequence = validate_sequence(sequence)
        with self._lock:
            if self._busy:
                return False
            self._enrol = self._new_enrol_status("running", 0, "Starting...")
        self._cancel.clear()
        return self._start_job(self._enrol_job, name, sequence)

    def cancel_enrol(self):
        self._cancel.set()

    def _enrol_job(self, name, sequence):
        samples, last = [], 0.0
        deadline = time.monotonic() + config.ENROL_TIMEOUT_S
        while len(samples) < config.ENROL_SAMPLES and not self._cancel.is_set() and time.monotonic() < deadline:
            frame = self.camera.read()
            if frame is None:
                time.sleep(0.02)
                continue
            faces = self.detector.detect(frame)
            if not faces:
                self._set_enrol(message="No face found. Look at the camera.")
            elif len(faces) > 1:
                self._set_enrol(message="Only the volunteer should be in view.")
            elif faces[0].score < config.ENROL_MIN_SCORE or min(faces[0].w, faces[0].h) < config.ENROL_MIN_FACE_PX:
                self._set_enrol(message="Move closer and face the camera.")
            elif time.monotonic() - last >= self.enrol_gap_s:
                samples.append(self.recogniser.embed(frame, faces[0]))
                last = time.monotonic()
                self._set_enrol(collected=len(samples), message="Good. Slowly turn your head a little.")
            else:
                time.sleep(0.02)
        if self._cancel.is_set():
            self._set_enrol(state="cancelled", message="Cancelled. Nothing was saved.")
            return
        if len(samples) < config.ENROL_SAMPLES:
            self._set_enrol(state="failed", message="Timed out. Nothing was saved.")
            return
        hits = [identify(e, self.db.get_gallery())[0] for e in samples]
        if majority(hits, config.VERIFY_AGREE) is not None:
            self._set_enrol(state="failed", message="This face is already enrolled. Nothing was saved.")
            return
        try:
            self.db.add_user(name, sequence, samples, config.CONSENT_VERSION)
        except sqlite3.IntegrityError:
            self._set_enrol(state="failed", message="A user with that name already exists.")
            return
        self._set_enrol(state="done", message=f"{name} is enrolled.")

    # ---------- preview video ----------
    def preview_jpeg(self):
        import cv2

        frame = self.camera.read()
        if frame is None:
            return None
        if self.preview_detector is not None:
            face = nearest_face(self.preview_detector.detect(frame))
            if face is not None:
                cv2.rectangle(frame, (face.x, face.y), (face.x + face.w, face.y + face.h), (255, 255, 255), 2)
        frame = cv2.flip(frame, 1)  # mirror, like a mirror, feels natural
        ok, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 70])
        return buf.tobytes() if ok else None
