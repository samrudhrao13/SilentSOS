"""Privacy blur for saved clips.

Everything is blurred EXCEPT the verified user's face box. So a bystander the detector missed is
still hidden. If the user's face is not found in a frame, the whole frame is blurred. Any other
detected face that overlaps the sharp area is blurred again.
"""
import cv2
import numpy as np

from .. import config


def _pixelate(img: np.ndarray) -> np.ndarray:
    h, w = img.shape[:2]
    b = config.BLUR_BLOCK_PX
    small = cv2.resize(img, (max(1, w // b), max(1, h // b)), interpolation=cv2.INTER_AREA)
    blocky = cv2.resize(small, (w, h), interpolation=cv2.INTER_NEAREST)
    return cv2.GaussianBlur(blocky, (0, 0), b / 3)


def _grow(box, margin, shape):
    x, y, w, h = box
    mx, my = int(w * margin), int(h * margin)
    x0, y0 = max(0, x - mx), max(0, y - my)
    x1, y1 = min(shape[1], x + w + mx), min(shape[0], y + h + my)
    return x0, y0, x1, y1


def blur_except(frame: np.ndarray, keep_box, other_boxes=()) -> np.ndarray:
    out = _pixelate(frame)
    if keep_box is None:
        return out
    x0, y0, x1, y1 = _grow(keep_box, config.KEEP_MARGIN, frame.shape)
    out[y0:y1, x0:x1] = frame[y0:y1, x0:x1]
    for ob in other_boxes:                      # a bystander overlapping the sharp area is hidden again
        a0, b0, a1, b1 = _grow(ob, 0.25, frame.shape)
        if a0 < x1 and a1 > x0 and b0 < y1 and b1 > y0:
            out[b0:b1, a0:a1] = _pixelate(frame)[b0:b1, a0:a1]
    return out


def blurred_jpeg(frame, keep_box, other_boxes=()) -> bytes:
    ok, buf = cv2.imencode(".jpg", blur_except(frame, keep_box, other_boxes),
                           [cv2.IMWRITE_JPEG_QUALITY, config.CLIP_JPEG_QUALITY])
    if not ok:
        raise RuntimeError("could not encode frame")
    return buf.tobytes()
