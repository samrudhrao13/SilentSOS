"""SQLite database. Face embeddings and secret sequences are encrypted before they are stored."""
import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from .crypto import Crypto

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE COLLATE NOCASE,
    consent_at TEXT NOT NULL,
    consent_version TEXT NOT NULL,
    sequence_enc BLOB NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS embeddings (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    data_enc BLOB NOT NULL
);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL,
    risk TEXT NOT NULL,
    reasons TEXT NOT NULL,
    is_alert INTEGER NOT NULL,
    is_test INTEGER NOT NULL DEFAULT 0,
    review_status TEXT NOT NULL DEFAULT 'none'
        CHECK (review_status IN ('none', 'pending', 'confirmed', 'false_alarm')),
    reviewed_by TEXT,
    reviewed_at TEXT,
    alert_delay_s REAL
);
CREATE TABLE IF NOT EXISTS clips (
    id INTEGER PRIMARY KEY,
    event_id INTEGER NOT NULL REFERENCES events(id) ON DELETE CASCADE,
    filename TEXT NOT NULL,
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS trials (
    id INTEGER PRIMARY KEY,
    created_at TEXT NOT NULL,
    label TEXT NOT NULL CHECK (label IN ('normal', 'duress')),
    lighting TEXT NOT NULL CHECK (lighting IN ('bright', 'dim', 'backlit')),
    user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    identified INTEGER NOT NULL,
    risk TEXT,
    alert INTEGER NOT NULL DEFAULT 0,
    signal_detected INTEGER NOT NULL DEFAULT 0,
    second_detected INTEGER NOT NULL DEFAULT 0,
    alert_delay_s REAL,
    brightness REAL
);
CREATE TABLE IF NOT EXISTS staff (
    id INTEGER PRIMARY KEY,
    username TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('admin', 'operator'))
);
"""
# trials keep only labels and outcomes; deleting a user sets trials.user_id to NULL.


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Database:
    def __init__(self, path, crypto: Crypto, clips_dir=None):
        self.path = path
        self.crypto = crypto
        self.clips_dir = Path(clips_dir) if clips_dir else None

    @contextmanager
    def _conn(self):
        con = sqlite3.connect(self.path, timeout=10)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA foreign_keys = ON")
        con.execute("PRAGMA secure_delete = ON")  # overwrite deleted data instead of leaving it
        try:
            yield con
            con.commit()
        except Exception:
            con.rollback()
            raise
        finally:
            con.close()

    def init_schema(self):
        with self._conn() as con:
            con.executescript(SCHEMA)

    # ---- users ----
    def name_exists(self, name: str) -> bool:
        with self._conn() as con:
            return con.execute("SELECT 1 FROM users WHERE name = ?", (name,)).fetchone() is not None

    def add_user(self, name, sequence, embeddings, consent_version) -> int:
        """Save a user, their encrypted sequence and encrypted embeddings in one transaction."""
        now = _now()
        with self._conn() as con:
            cur = con.execute(
                "INSERT INTO users (name, consent_at, consent_version, sequence_enc, created_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (name, now, consent_version, self.crypto.encrypt_json(list(sequence)), now),
            )
            uid = cur.lastrowid
            con.executemany(
                "INSERT INTO embeddings (user_id, data_enc) VALUES (?, ?)",
                [(uid, self.crypto.encrypt_array(e)) for e in embeddings],
            )
            return uid

    def list_users(self) -> list[dict]:
        with self._conn() as con:
            rows = con.execute(
                "SELECT u.id, u.name, u.consent_at, u.consent_version, "
                "(SELECT COUNT(*) FROM embeddings e WHERE e.user_id = u.id) AS samples "
                "FROM users u ORDER BY u.id"
            ).fetchall()
        return [dict(r) for r in rows]

    def get_user_name(self, user_id: int):
        with self._conn() as con:
            r = con.execute("SELECT name FROM users WHERE id = ?", (user_id,)).fetchone()
        return r["name"] if r else None

    def get_sequence(self, user_id: int):
        with self._conn() as con:
            r = con.execute("SELECT sequence_enc FROM users WHERE id = ?", (user_id,)).fetchone()
        return self.crypto.decrypt_json(r["sequence_enc"]) if r else None

    def get_gallery(self) -> dict[int, np.ndarray]:
        """All enrolled embeddings, grouped by user id."""
        gallery: dict[int, list] = {}
        with self._conn() as con:
            for r in con.execute("SELECT user_id, data_enc FROM embeddings ORDER BY id"):
                gallery.setdefault(r["user_id"], []).append(self.crypto.decrypt_array(r["data_enc"]))
        return {uid: np.vstack(v) for uid, v in gallery.items()}

    def delete_user(self, user_id: int) -> bool:
        """Delete the user, their embeddings, events and clip rows (cascade) AND their clip files."""
        with self._conn() as con:
            names = [r["filename"] for r in con.execute(
                "SELECT c.filename FROM clips c JOIN events e ON e.id = c.event_id WHERE e.user_id = ?",
                (user_id,))]
            deleted = con.execute("DELETE FROM users WHERE id = ?", (user_id,)).rowcount > 0
        if deleted and self.clips_dir:
            for n in names:
                (self.clips_dir / n).unlink(missing_ok=True)
        return deleted

    # ---- events and clips ----
    def add_event(self, user_id, risk, reasons, is_alert, is_test=False, alert_delay_s=None) -> int:
        with self._conn() as con:
            return con.execute(
                "INSERT INTO events (user_id, created_at, risk, reasons, is_alert, is_test, review_status, alert_delay_s) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (user_id, _now(), risk, json.dumps(reasons), int(is_alert), int(is_test),
                 "pending" if is_alert else "none", alert_delay_s),
            ).lastrowid

    def add_clip(self, event_id: int, filename: str, expires_at: str) -> int:
        with self._conn() as con:
            return con.execute(
                "INSERT INTO clips (event_id, filename, created_at, expires_at) VALUES (?, ?, ?, ?)",
                (event_id, filename, _now(), expires_at),
            ).lastrowid

    def list_events(self, alerts_only=True, status=None, include_test=False, limit=200) -> list[dict]:
        where, args = [], []
        if alerts_only:
            where.append("e.is_alert = 1")
        if status:
            where.append("e.review_status = ?")
            args.append(status)
        if not include_test:
            where.append("e.is_test = 0")
        sql = ("SELECT e.*, u.name AS user_name, (SELECT c.id FROM clips c WHERE c.event_id = e.id) AS clip_id "
               "FROM events e JOIN users u ON u.id = e.user_id "
               + ("WHERE " + " AND ".join(where) if where else "") + " ORDER BY e.id DESC LIMIT ?")
        with self._conn() as con:
            rows = con.execute(sql, (*args, limit)).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["reasons"] = json.loads(d["reasons"])
            out.append(d)
        return out

    def get_event(self, event_id: int):
        with self._conn() as con:
            r = con.execute("SELECT * FROM events WHERE id = ?", (event_id,)).fetchone()
        return dict(r) if r else None

    def set_review(self, event_id: int, decision: str, reviewer: str) -> bool:
        """Confirm or mark as false alarm. Only a pending alert can be reviewed (once)."""
        if decision not in ("confirmed", "false_alarm"):
            raise ValueError("decision must be 'confirmed' or 'false_alarm'")
        with self._conn() as con:
            return con.execute(
                "UPDATE events SET review_status = ?, reviewed_by = ?, reviewed_at = ? "
                "WHERE id = ? AND review_status = 'pending'",
                (decision, reviewer, _now(), event_id),
            ).rowcount > 0

    def get_clip_file(self, clip_id: int):
        with self._conn() as con:
            r = con.execute("SELECT filename FROM clips WHERE id = ?", (clip_id,)).fetchone()
        return r["filename"] if r else None

    def expired_clips(self, now_iso: str) -> list[tuple]:
        with self._conn() as con:
            return [(r["id"], r["filename"]) for r in
                    con.execute("SELECT id, filename FROM clips WHERE expires_at <= ?", (now_iso,))]

    def delete_clip(self, clip_id: int):
        with self._conn() as con:
            con.execute("DELETE FROM clips WHERE id = ?", (clip_id,))

    def all_clip_filenames(self) -> set:
        with self._conn() as con:
            return {r["filename"] for r in con.execute("SELECT filename FROM clips")}

    # ---- trials (test mode) ----
    def add_trial(self, label, lighting, user_id, identified, risk=None, alert=False, signal=False,
                  second=False, alert_delay_s=None, brightness=None) -> int:
        with self._conn() as con:
            return con.execute(
                "INSERT INTO trials (created_at, label, lighting, user_id, identified, risk, alert, "
                "signal_detected, second_detected, alert_delay_s, brightness) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (_now(), label, lighting, user_id, int(identified), risk, int(alert), int(signal),
                 int(second), alert_delay_s, brightness),
            ).lastrowid

    def list_trials(self) -> list[dict]:
        with self._conn() as con:
            return [dict(r) for r in con.execute("SELECT * FROM trials ORDER BY id DESC")]

    def delete_trial(self, trial_id: int) -> bool:
        with self._conn() as con:
            return con.execute("DELETE FROM trials WHERE id = ?", (trial_id,)).rowcount > 0

    # ---- staff ----
    def add_staff(self, username: str, password_hash: str, role: str):
        with self._conn() as con:
            con.execute(
                "INSERT INTO staff (username, password_hash, role) VALUES (?, ?, ?)",
                (username, password_hash, role),
            )

    def get_staff(self, username: str):
        with self._conn() as con:
            r = con.execute("SELECT * FROM staff WHERE username = ?", (username,)).fetchone()
        return dict(r) if r else None

    def count_staff(self) -> int:
        with self._conn() as con:
            return con.execute("SELECT COUNT(*) FROM staff").fetchone()[0]
