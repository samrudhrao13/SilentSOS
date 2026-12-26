"""Automatic deletion: clips are removed 24 hours after they were saved."""
import logging
import threading
import time
from datetime import datetime, timezone

from .. import config

log = logging.getLogger("silentsos")
ORPHAN_MIN_AGE_S = 120   # a clip file with no database row is only removed once it is this old


def purge_expired(db, now: datetime | None = None) -> int:
    """Delete expired clips (file and row) and stray clip files. Returns how many clips were removed."""
    now = now or datetime.now(timezone.utc)
    removed = 0
    for clip_id, filename in db.expired_clips(now.isoformat(timespec="seconds")):
        if db.clips_dir:
            (db.clips_dir / filename).unlink(missing_ok=True)
        db.delete_clip(clip_id)
        removed += 1
    if db.clips_dir and db.clips_dir.exists():
        known = db.all_clip_filenames()
        for f in db.clips_dir.iterdir():
            old = time.time() - f.stat().st_mtime > ORPHAN_MIN_AGE_S
            if f.is_file() and f.name not in known and old:
                f.unlink(missing_ok=True)
    return removed


def start_background(db, interval_s: int = config.RETENTION_INTERVAL_S) -> threading.Thread:
    def loop():
        while True:
            try:
                n = purge_expired(db)
                if n:
                    log.info("retention: deleted %d expired clip(s)", n)
            except Exception:
                log.exception("retention run failed")
            time.sleep(interval_s)

    t = threading.Thread(target=loop, daemon=True, name="retention")
    t.start()
    return t
