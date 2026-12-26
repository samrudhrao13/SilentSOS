"""All settings in one place. Numbers here are starting values, tuned later by testing."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MODELS_DIR = ROOT / "models"
DATA_DIR = ROOT / "data"

# Model files (downloaded by scripts/download_models.py)
YUNET_MODEL = MODELS_DIR / "face_detection_yunet_2023mar.onnx"
SFACE_MODEL = MODELS_DIR / "face_recognition_sface_2021dec.onnx"
LANDMARKER_MODEL = MODELS_DIR / "face_landmarker.task"

# Camera
CAMERA_INDEX = 0
FRAME_WIDTH = 640
FRAME_HEIGHT = 480

# Face detection (YuNet)
DETECT_SCORE_MIN = 0.7      # ignore weak detections
DETECT_NMS = 0.3            # merge overlapping boxes
DETECT_TOP_K = 20

# ---- Stage 2: storage, matching, enrolment ----
DB_PATH = DATA_DIR / "silentsos.db"   # old name kept so saved data is found
KEYRING_SERVICE = "SilentSOS"          # name of the entry in Windows Credential Manager; old name kept so saved data still opens
KEYRING_USERNAME = "data-encryption-key"

# Face matching (SFace). 0.363 is the cosine value OpenCV publishes for SFace.
MATCH_THRESHOLD = 0.363
MATCH_TOP_K = 3             # a user's score = average of their 3 best-matching samples
VERIFY_FRAMES = 5           # look at 5 frames ...
VERIFY_AGREE = 3            # ... and 3 must point to the same person
VERIFY_MIN_FACE_PX = 80     # ignore faces too small / too far away
RESULT_SHOW_S = 5.0         # after a result, the state returns to "idle"

ENROL_SAMPLES = 15
ENROL_MIN_SCORE = 0.9
ENROL_MIN_FACE_PX = 110
ENROL_GAP_S = 0.4
ENROL_TIMEOUT_S = 90.0

# Secret head-movement sequence rules
MOVES = ("LEFT", "RIGHT", "UP", "DOWN")
SEQUENCE_MIN = 3
SEQUENCE_MAX = 4

# Staff login
HOST = "127.0.0.1"          # this computer only
PORT = 8000
STAFF_PASSWORD_MIN = 10
SESSION_HOURS = 8
LOGIN_MAX_FAILS = 5
LOGIN_LOCK_S = 60

CONSENT_VERSION = "2"
CONSENT_TEXT = (
    "This is a research prototype, not a certified security product. "
    "If you agree: (1) the system stores numbers that describe your face (an 'embedding'), "
    "not photos of you; (2) it stores your secret head-movement sequence, encrypted; "
    "(3) when an alert is raised it may save a short clip in which everyone except you is blurred, "
    "and that clip is deleted automatically after 24 hours; "
    "(4) a human reviewer sees alerts; nobody is called automatically; "
    "(5) you can ask an admin to delete you and all your data at any time."
)

# ---- Stage 3: secret head-movement signal ----
WINDOW_S = 6.0              # every verification watches the user for exactly this long
FRAME_INTERVAL_S = 0.02     # pause between processed frames
POSE_MIN_FACE_PX = 80
SIGNAL_CAL_S = 1.0          # first second = "resting position"; user should look at the camera
# Head pose comes from YuNet's 5 landmarks, so the numbers are in units of the eye distance
# (yaw) and of the eye-to-mouth distance (pitch). These are STARTING GUESSES: tune with the
# practice screen (staff > Practice), which shows live values.
YAW_ON, YAW_OFF = 0.15, 0.07        # beyond ON = a turn; inside OFF = back at centre
PITCH_ON, PITCH_OFF = 0.12, 0.05
MOVE_MIN_HOLD_S = 0.12      # a turn must last at least this long
MOVE_MAX_GAP_S = 3.0        # max time between two moves of the sequence
SMOOTH_N = 3                # average over 3 samples to calm landmark jitter

# ---- Stage 4: second person ----
SECOND_MIN_S = 3.0          # must be close for MORE than this long
SECOND_MAX_GAP_S = 0.5      # a short drop-out (blink, detector miss) does not reset the timer
SECOND_SIZE_RATIO = 0.5     # other face must be at least half as wide as the user's face
SECOND_MAX_DIST = 2.5       # and within 2.5 user-face-widths (centre to centre)

# ---- Stage 5: risk, clips, retention ----
CLIPS_DIR = DATA_DIR / "clips"
CLIP_FPS = 10
CLIP_TTL_HOURS = 24
CLIP_JPEG_QUALITY = 70
BLUR_BLOCK_PX = 24          # faces are pixelated into blocks this big, then smoothed
KEEP_MARGIN = 0.15          # the user's face box is kept sharp, plus this margin
RETENTION_INTERVAL_S = 300  # delete expired clips every 5 minutes (and at start-up)
