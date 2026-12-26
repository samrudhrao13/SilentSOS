"""Reads the webcam in a background thread so the rest of the app always gets the newest frame."""
import sys
import threading

import cv2

from . import config


class Camera:
    def __init__(self, index: int = config.CAMERA_INDEX):
        backend = cv2.CAP_DSHOW if sys.platform == "win32" else cv2.CAP_ANY
        self._cap = cv2.VideoCapture(index, backend)
        if not self._cap.isOpened():
            raise RuntimeError(
                f"Could not open camera {index}. Close other apps using the webcam "
                "(Teams, Zoom, browser tabs) and check Windows camera privacy settings."
            )
        self._cap.set(cv2.CAP_PROP_FRAME_WIDTH, config.FRAME_WIDTH)
        self._cap.set(cv2.CAP_PROP_FRAME_HEIGHT, config.FRAME_HEIGHT)
        self._lock = threading.Lock()
        self._frame = None
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def _loop(self):
        while not self._stop.is_set():
            ok, frame = self._cap.read()
            if ok:
                with self._lock:
                    self._frame = frame

    def read(self):
        """Newest frame (a copy), or None if the camera has not produced one yet."""
        with self._lock:
            return None if self._frame is None else self._frame.copy()

    def close(self):
        self._stop.set()
        self._thread.join(timeout=2)
        self._cap.release()
