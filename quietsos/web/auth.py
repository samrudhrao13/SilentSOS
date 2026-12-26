"""Staff login: scrypt password hashes, sessions, login lockout, role checks."""
import base64
import hashlib
import hmac
import os
import time

from fastapi import Request

from .. import config


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    h = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1, dklen=32)
    return "scrypt$" + base64.b64encode(salt).decode() + "$" + base64.b64encode(h).decode()


def verify_password(password: str, stored: str) -> bool:
    try:
        _, salt_b64, hash_b64 = stored.split("$")
        salt, expected = base64.b64decode(salt_b64), base64.b64decode(hash_b64)
    except ValueError:
        return False
    h = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1, dklen=32)
    return hmac.compare_digest(h, expected)


_DUMMY_HASH = hash_password("not-a-real-password")


def check_login(db, username: str, password: str):
    """Return the staff row if the login is right, else None (same work either way)."""
    staff = db.get_staff(username)
    ok = verify_password(password, staff["password_hash"] if staff else _DUMMY_HASH)
    return staff if (staff and ok) else None


class LoginGuard:
    """Locks a username for a while after too many wrong passwords."""

    def __init__(self, max_fails=config.LOGIN_MAX_FAILS, lock_s=config.LOGIN_LOCK_S, clock=time.monotonic):
        self.max_fails, self.lock_s, self.clock = max_fails, lock_s, clock
        self._fails: dict[str, int] = {}
        self._locked_until: dict[str, float] = {}

    def is_locked(self, username: str) -> bool:
        key = username.lower()
        if self._locked_until.get(key, 0) > self.clock():
            return True
        if key in self._locked_until:
            del self._locked_until[key]
            self._fails.pop(key, None)
        return False

    def record_failure(self, username: str):
        key = username.lower()
        self._fails[key] = self._fails.get(key, 0) + 1
        if self._fails[key] >= self.max_fails:
            self._locked_until[key] = self.clock() + self.lock_s

    def record_success(self, username: str):
        self._fails.pop(username.lower(), None)


class NotLoggedIn(Exception):
    pass


class Forbidden(Exception):
    pass


def require_staff(request: Request) -> dict:
    s = request.session
    if "staff_id" not in s:
        raise NotLoggedIn()
    return s


def require_admin(request: Request) -> dict:
    s = require_staff(request)
    if s.get("role") != "admin":
        raise Forbidden()
    return s
