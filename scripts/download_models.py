"""Download the three model files and check each one against a saved fingerprint (SHA-256).

Run:  python scripts/download_models.py
The fingerprints were taken from the files at the time the project was set up, so they
detect a damaged or changed download. They do not prove the original source was safe.
"""
import hashlib
import sys
import urllib.request
from pathlib import Path

MODELS_DIR = Path(__file__).resolve().parent.parent / "models"

MODELS = {
    "face_detection_yunet_2023mar.onnx": (
        "https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx",
        "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4",
    ),
    "face_recognition_sface_2021dec.onnx": (
        "https://github.com/opencv/opencv_zoo/raw/main/models/face_recognition_sface/face_recognition_sface_2021dec.onnx",
        "0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79",
    ),
    "face_landmarker.task": (
        "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task",
        "64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff",
    ),
}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    MODELS_DIR.mkdir(exist_ok=True)
    ok = True
    for name, (url, expected) in MODELS.items():
        path = MODELS_DIR / name
        if path.exists() and sha256(path) == expected:
            print(f"OK       {name} (already downloaded)")
            continue
        print(f"Download {name} ...")
        urllib.request.urlretrieve(url, path)
        if sha256(path) == expected:
            print(f"OK       {name}")
        else:
            print(f"FAILED   {name}: fingerprint does not match. Deleting it.")
            path.unlink()
            ok = False
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
