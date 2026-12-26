import time

import numpy as np
import pytest
from cryptography.fernet import Fernet

from silentsos.storage.crypto import Crypto
from silentsos.storage.db import Database
from silentsos.vision.detector import Face


@pytest.fixture
def crypto():
    return Crypto(Fernet.generate_key())


@pytest.fixture
def db(tmp_path, crypto):
    d = Database(tmp_path / "test.db", crypto, tmp_path / "clips")
    d.init_schema()
    return d


def make_face(w=150, score=0.95):
    return Face(100, 100, w, w, score, np.zeros(15, np.float32))


class FakeCamera:
    def read(self):
        return np.zeros((480, 640, 3), np.uint8)


class FakeDetector:
    def __init__(self):
        self.faces = [make_face()]

    def detect(self, frame):
        return list(self.faces)


class FakeRecogniser:
    """Returns `current` plus a little noise, like a real face seen in different frames."""

    def __init__(self, seed=0):
        self.rng = np.random.default_rng(seed)
        self.current = self.person(1)

    @staticmethod
    def person(seed):
        v = np.random.default_rng(1000 + seed).normal(size=128).astype(np.float32)
        return v / np.linalg.norm(v)

    def embed(self, frame, face):
        v = self.current + self.rng.normal(scale=0.02, size=128).astype(np.float32)
        return v / np.linalg.norm(v)


def wait_until(fn, timeout=10):
    end = time.time() + timeout
    while time.time() < end:
        if fn():
            return True
        time.sleep(0.01)
    return False


class FakePose:
    """Scripted head pose: `script(t)` returns (yaw, pitch) for window time t."""

    def __init__(self, script=None):
        self.script = script or (lambda t: (0.0, 0.0))

    def measure(self, frame, face, t=None):
        return self.script(t or 0.0)
