"""Turns a face into 128 numbers (an 'embedding') with SFace. Photos are never stored."""
import cv2
import numpy as np

from .. import config
from .detector import Face


class Recogniser:
    def __init__(self, model_path=config.SFACE_MODEL):
        if not model_path.exists():
            raise FileNotFoundError(f"{model_path} not found. Run: python scripts/download_models.py")
        self._net = cv2.FaceRecognizerSF.create(str(model_path), "")

    def embed(self, frame, face: Face) -> np.ndarray:
        aligned = self._net.alignCrop(frame, face.raw)
        feat = self._net.feature(aligned).flatten().astype(np.float32)
        return feat / np.linalg.norm(feat)
