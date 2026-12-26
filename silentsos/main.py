"""Start SilentSOS:  python -m silentsos.main   then open http://127.0.0.1:8000"""
import logging

import uvicorn

from . import config
from .camera import Camera
from .pipeline import Engine
from .storage.crypto import Crypto
from .storage import retention
from .storage.db import Database
from .vision.detector import FaceDetector
from .vision.head_pose import LandmarkHeadPose
from .vision.recogniser import Recogniser
from .web.app import create_app


def main():
    logging.basicConfig(level=logging.INFO)
    config.DATA_DIR.mkdir(exist_ok=True)
    db = Database(config.DB_PATH, Crypto.from_keyring(), config.CLIPS_DIR)
    db.init_schema()
    if db.count_staff() == 0:
        print("\nNo staff accounts yet. Stop this program and run:\n  python scripts/create_staff.py\n")
    retention.start_background(db)   # deletes clips older than 24 h, now and every 5 minutes
    camera = Camera()
    engine = Engine(db, camera, FaceDetector(), Recogniser(), LandmarkHeadPose(), preview_detector=FaceDetector())
    app = create_app(engine, db)
    print(f"\nUser screen:  http://{config.HOST}:{config.PORT}/\nStaff login:  http://{config.HOST}:{config.PORT}/staff\n")
    try:
        uvicorn.run(app, host=config.HOST, port=config.PORT, log_level="warning")
    finally:
        camera.close()


if __name__ == "__main__":
    main()
