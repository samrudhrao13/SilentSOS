"""Finds faces with YuNet. Only measures them; it never identifies anyone."""
from dataclasses import dataclass

import cv2
import numpy as np

from .. import config


@dataclass(frozen=True)
class Face:
    x: int
    y: int
    w: int
    h: int
    score: float
    raw: np.ndarray  # YuNet's full row (box + 5 landmarks + score); SFace needs it later

    @property
    def area(self) -> int:
        return self.w * self.h

    @property
    def center(self) -> tuple[float, float]:
        return (self.x + self.w / 2, self.y + self.h / 2)


def nearest_face(faces: list[Face]) -> Face | None:
    """The face closest to the camera is the one that looks biggest."""
    return max(faces, key=lambda f: f.area, default=None)


class FaceDetector:
    def __init__(self, model_path=config.YUNET_MODEL):
        if not model_path.exists():
            raise FileNotFoundError(f"{model_path} not found. Run: python scripts/download_models.py")
        self._net = cv2.FaceDetectorYN.create(
            str(model_path), "", (config.FRAME_WIDTH, config.FRAME_HEIGHT),
            config.DETECT_SCORE_MIN, config.DETECT_NMS, config.DETECT_TOP_K,
        )

    def detect(self, frame) -> list[Face]:
        h, w = frame.shape[:2]
        self._net.setInputSize((w, h))
        _, rows = self._net.detect(frame)
        if rows is None:
            return []
        return [
            Face(int(r[0]), int(r[1]), int(r[2]), int(r[3]), float(r[14]), r)
            for r in rows
        ]
