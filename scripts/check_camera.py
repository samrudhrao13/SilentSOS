"""Stage 1 test: live camera with face boxes.

Run from the project folder:  python scripts/check_camera.py
Green box = nearest face (the "user"). Orange box = any other face.
Press Q in the video window to quit.
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import cv2  # noqa: E402

from silentsos.camera import Camera  # noqa: E402
from silentsos.vision.detector import FaceDetector, nearest_face  # noqa: E402

GREEN, ORANGE, WHITE = (0, 200, 0), (0, 140, 255), (255, 255, 255)


def main():
    detector = FaceDetector()
    cam = Camera()
    fps, last = 0.0, time.time()
    try:
        while True:
            frame = cam.read()
            if frame is None:
                time.sleep(0.01)
                continue
            faces = detector.detect(frame)
            user = nearest_face(faces)
            for f in faces:
                is_user = f is user
                color = GREEN if is_user else ORANGE
                cv2.rectangle(frame, (f.x, f.y), (f.x + f.w, f.y + f.h), color, 2)
                label = "user (nearest)" if is_user else "other"
                cv2.putText(frame, f"{label} {f.score:.2f}", (f.x, max(f.y - 6, 12)),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1)
            now = time.time()
            fps = 0.9 * fps + 0.1 / max(now - last, 1e-6)
            last = now
            cv2.putText(frame, f"FPS {fps:.0f}  faces {len(faces)}  (Q = quit)", (8, 20),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.55, WHITE, 1)
            cv2.imshow("SilentSOS - stage 1", frame)
            if cv2.waitKey(1) & 0xFF in (ord("q"), ord("Q")):
                break
    finally:
        cam.close()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
