"""Clips are stored as encrypted JPEG frames in one file (never as a normal video file).

File layout: repeated records of [4-byte length][encrypted bytes]. Record 0 is JSON metadata,
the rest are frames. Nothing readable is ever written to disk.
"""
import json
import os
import secrets
import struct
from pathlib import Path

from .crypto import Crypto


def new_filename() -> str:
    return secrets.token_hex(16) + ".clip"


def save_clip(crypto: Crypto, path: Path, jpegs: list[bytes], fps: int):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    records = [json.dumps({"fps": fps, "frames": len(jpegs)}).encode()] + list(jpegs)
    with tmp.open("wb") as f:
        for rec in records:
            token = crypto.encrypt(rec)
            f.write(struct.pack(">I", len(token)) + token)
    os.replace(tmp, path)


def load_clip(crypto: Crypto, path: Path):
    """Return (fps, [jpeg bytes])."""
    data = Path(path).read_bytes()
    records, pos = [], 0
    while pos < len(data):
        (n,) = struct.unpack(">I", data[pos:pos + 4])
        records.append(crypto.decrypt(data[pos + 4:pos + 4 + n]))
        pos += 4 + n
    meta = json.loads(records[0].decode())
    return meta["fps"], records[1:]
