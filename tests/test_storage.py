import sqlite3

import numpy as np
import pytest
from cryptography.fernet import Fernet

from silentsos.storage.crypto import Crypto


def emb(seed):
    v = np.random.default_rng(seed).normal(size=128).astype(np.float32)
    return v / np.linalg.norm(v)


def test_crypto_roundtrip_and_wrong_key(crypto):
    arr = emb(1)
    assert np.allclose(crypto.decrypt_array(crypto.encrypt_array(arr)), arr)
    assert crypto.decrypt_json(crypto.encrypt_json(["LEFT", "UP"])) == ["LEFT", "UP"]
    other = Crypto(Fernet.generate_key())
    with pytest.raises(ValueError):
        other.decrypt(crypto.encrypt(b"secret"))


def test_stored_data_is_not_readable(db, tmp_path):
    arr = emb(2)
    db.add_user("Asha", ["LEFT", "RIGHT", "UP"], [arr, emb(3)], "1")
    raw = (tmp_path / "test.db").read_bytes()
    assert arr.tobytes() not in raw          # embedding not stored as plain numbers
    assert b"RIGHT" not in raw               # secret sequence not stored as plain text


def test_roundtrip_gallery_and_sequence(db):
    uid = db.add_user("Asha", ["LEFT", "RIGHT", "UP"], [emb(1), emb(2), emb(3)], "1")
    assert db.get_sequence(uid) == ["LEFT", "RIGHT", "UP"]
    g = db.get_gallery()
    assert g[uid].shape == (3, 128) and np.allclose(g[uid][0], emb(1))
    assert db.list_users()[0]["samples"] == 3 and db.list_users()[0]["consent_version"] == "1"


def test_delete_user_removes_everything(db, tmp_path):
    keep = db.add_user("Keep", ["UP", "DOWN", "UP"], [emb(1)], "1")
    gone = db.add_user("Gone", ["LEFT", "RIGHT", "LEFT"], [emb(2), emb(3)], "1")
    assert db.delete_user(gone) is True
    assert db.delete_user(gone) is False
    assert gone not in db.get_gallery() and keep in db.get_gallery()
    con = sqlite3.connect(tmp_path / "test.db")
    assert con.execute("SELECT COUNT(*) FROM users WHERE id=?", (gone,)).fetchone()[0] == 0
    assert con.execute("SELECT COUNT(*) FROM embeddings WHERE user_id=?", (gone,)).fetchone()[0] == 0
    assert db.get_sequence(gone) is None


def test_duplicate_name_rejected_case_insensitive(db):
    db.add_user("Asha", ["LEFT", "RIGHT", "UP"], [emb(1)], "1")
    assert db.name_exists("asha")
    with pytest.raises(sqlite3.IntegrityError):
        db.add_user("ASHA", ["LEFT", "RIGHT", "UP"], [emb(2)], "1")
