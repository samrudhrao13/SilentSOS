"""Encryption of stored data. The key lives in Windows Credential Manager, not next to the data.

If the key is lost, the encrypted data cannot be recovered.
"""
import json

import numpy as np
from cryptography.fernet import Fernet, InvalidToken

from .. import config


class Crypto:
    def __init__(self, key: bytes):
        self._f = Fernet(key)

    @classmethod
    def from_keyring(cls) -> "Crypto":
        import keyring

        try:
            key = keyring.get_password(config.KEYRING_SERVICE, config.KEYRING_USERNAME)
            if key is None:
                key = Fernet.generate_key().decode()
                keyring.set_password(config.KEYRING_SERVICE, config.KEYRING_USERNAME, key)
        except Exception as e:  # keyring raises many kinds of errors
            raise RuntimeError(f"Could not read or create the encryption key in the system keyring: {e}")
        return cls(key.encode())

    def encrypt(self, data: bytes) -> bytes:
        return self._f.encrypt(data)

    def decrypt(self, token: bytes) -> bytes:
        try:
            return self._f.decrypt(token)
        except InvalidToken:
            raise ValueError("Cannot decrypt: wrong key or damaged data.")

    def encrypt_array(self, arr: np.ndarray) -> bytes:
        return self.encrypt(np.asarray(arr, dtype=np.float32).tobytes())

    def decrypt_array(self, token: bytes) -> np.ndarray:
        return np.frombuffer(self.decrypt(token), dtype=np.float32).copy()

    def encrypt_json(self, obj) -> bytes:
        return self.encrypt(json.dumps(obj).encode())

    def decrypt_json(self, token: bytes):
        return json.loads(self.decrypt(token).decode())
