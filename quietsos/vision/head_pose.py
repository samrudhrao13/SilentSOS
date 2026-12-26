"""Head turn / nod measurements from YuNet's 5 landmarks (no MediaPipe needed).

Both numbers are relative: the signal detector subtracts the user's own resting values.
  yaw   > 0  means the nose moved toward the RIGHT of the camera image, which is the
             user's LEFT (the camera faces the user, so left and right swap).
  pitch > 0  means the nose moved toward the mouth (head tilted DOWN); < 0 means UP.
Swap in another tracker (e.g. MediaPipe) by providing the same `measure()` method.
"""
from .detector import Face


def pose_from_landmarks(face: Face):
    r = face.raw
    eye1x, eye1y, eye2x, eye2y = float(r[4]), float(r[5]), float(r[6]), float(r[7])
    nose_x, nose_y = float(r[8]), float(r[9])
    mouth_y = (float(r[11]) + float(r[13])) / 2
    eye_dx = abs(eye2x - eye1x)
    eye_mid_y = (eye1y + eye2y) / 2
    mouth_dy = mouth_y - eye_mid_y
    if eye_dx < 1e-3 or mouth_dy < 1e-3:
        return None
    yaw = (nose_x - (eye1x + eye2x) / 2) / eye_dx
    pitch = (nose_y - eye_mid_y) / mouth_dy
    return yaw, pitch


class LandmarkHeadPose:
    def measure(self, frame, face: Face, t=None):
        """Return (yaw, pitch) or None. `frame` and `t` are unused here but kept for other trackers."""
        return pose_from_landmarks(face)
