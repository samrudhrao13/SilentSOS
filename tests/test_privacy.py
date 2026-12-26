from datetime import datetime, timedelta, timezone

import numpy as np
import pytest
from cryptography.fernet import Fernet

from silentsos import config
from silentsos.storage import clips, retention
from silentsos.storage.crypto import Crypto
from silentsos.vision.blur import blur_except, blurred_jpeg


def noisy(seed=0):
    """A detailed image: blurring it changes almost every pixel."""
    return np.random.default_rng(seed).integers(0, 255, (480, 640, 3), dtype=np.uint8)


USER = (250, 150, 120, 140)


def test_everything_outside_the_users_face_is_blurred_face_stays_sharp():
    f = noisy()
    out = blur_except(f, USER)
    x, y, w, h = USER
    assert np.array_equal(out[y:y + h, x:x + w], f[y:y + h, x:x + w])      # user's face untouched
    mask = np.ones(f.shape[:2], bool)
    m = int(0.15 * max(w, h)) + 1
    mask[max(0, y - m):y + h + m, max(0, x - m):x + w + m] = False
    changed = np.abs(out.astype(int) - f.astype(int))[mask].mean()
    assert changed > 40                                                     # background clearly destroyed


def test_bystander_beside_user_is_blurred_even_if_never_detected():
    f = noisy(1)
    out = blur_except(f, USER)                       # no other boxes given: detector "missed" them
    bystander = (30, 150, 120, 140)
    assert not np.array_equal(out[150:290, 30:150], f[150:290, 30:150])


def test_no_user_face_means_whole_frame_blurred():
    f = noisy(2)
    out = blur_except(f, None)
    assert np.abs(out.astype(int) - f.astype(int)).mean() > 40


def test_bystander_overlapping_the_sharp_area_is_reblurred():
    f = noisy(3)
    overlap = (330, 160, 100, 120)                   # overlaps the margin of the user's box
    out = blur_except(f, USER, [overlap])
    x, y, w, h = overlap
    assert not np.array_equal(out[y:y + h, x:x + w], f[y:y + h, x:x + w])


def test_jpeg_output_is_valid():
    assert blurred_jpeg(noisy(), USER)[:2] == b"\xff\xd8"


def test_clip_file_is_encrypted_and_roundtrips(tmp_path, crypto):
    jpegs = [blurred_jpeg(noisy(i), USER) for i in range(5)]
    path = tmp_path / clips.new_filename()
    clips.save_clip(crypto, path, jpegs, 10)
    raw = path.read_bytes()
    assert b"\xff\xd8" not in raw and b"JFIF" not in raw           # no readable JPEG anywhere in the file
    fps, back = clips.load_clip(crypto, path)
    assert fps == 10 and back == jpegs
    with pytest.raises(ValueError):
        clips.load_clip(Crypto(Fernet.generate_key()), path)        # wrong key cannot open it


def _clip(db, tmp_path, crypto, uid, expires):
    name = clips.new_filename()
    clips.save_clip(crypto, db.clips_dir / name, [b"x"], 10)
    eid = db.add_event(uid, "HIGH", ["r"], True)
    return db.add_clip(eid, name, expires.isoformat(timespec="seconds")), name


def test_expired_clips_deleted_fresh_ones_kept(db, crypto, tmp_path):
    uid = db.add_user("A", ["LEFT", "RIGHT", "UP"], [np.ones(128, np.float32)], "1")
    now = datetime.now(timezone.utc)
    old_id, old_name = _clip(db, tmp_path, crypto, uid, now - timedelta(minutes=1))
    new_id, new_name = _clip(db, tmp_path, crypto, uid, now + timedelta(hours=23))
    assert retention.purge_expired(db) == 1
    assert not (db.clips_dir / old_name).exists() and (db.clips_dir / new_name).exists()
    assert db.get_clip_file(old_id) is None and db.get_clip_file(new_id) == new_name
    assert len(db.list_events()) == 2                                # the log of the alert itself stays


def test_clips_expire_after_24_hours_by_default():
    assert config.CLIP_TTL_HOURS == 24


def test_stray_old_clip_file_removed_but_new_one_kept(db, crypto):
    import os, time
    db.clips_dir.mkdir(parents=True, exist_ok=True)
    stray, fresh = db.clips_dir / "stray.clip", db.clips_dir / "fresh.clip"
    stray.write_bytes(b"x"); fresh.write_bytes(b"x")
    os.utime(stray, (time.time() - 3600, time.time() - 3600))
    retention.purge_expired(db)
    assert not stray.exists() and fresh.exists()


def test_deleting_user_removes_events_clips_and_files(db, crypto, tmp_path):
    uid = db.add_user("A", ["LEFT", "RIGHT", "UP"], [np.ones(128, np.float32)], "1")
    other = db.add_user("B", ["LEFT", "RIGHT", "UP"], [np.ones(128, np.float32) * 2], "1")
    now = datetime.now(timezone.utc) + timedelta(hours=1)
    cid, name = _clip(db, tmp_path, crypto, uid, now)
    _, keep_name = _clip(db, tmp_path, crypto, other, now)
    assert db.delete_user(uid)
    assert not (db.clips_dir / name).exists() and (db.clips_dir / keep_name).exists()
    assert db.get_clip_file(cid) is None
    assert [e["user_name"] for e in db.list_events()] == ["B"]
