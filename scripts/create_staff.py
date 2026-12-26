"""Create a staff login (admin or operator).

Run:  python scripts/create_staff.py
You will be asked for a username, a role and a password (typing is hidden).
"""
import getpass
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from silentsos import config  # noqa: E402
from silentsos.storage.crypto import Crypto  # noqa: E402
from silentsos.storage.db import Database  # noqa: E402
from silentsos.web.auth import hash_password  # noqa: E402


def create_staff(db, username: str, password: str, role: str):
    if role not in ("admin", "operator"):
        raise ValueError("Role must be 'admin' or 'operator'.")
    if not username.strip():
        raise ValueError("Username cannot be empty.")
    if len(password) < config.STAFF_PASSWORD_MIN:
        raise ValueError(f"Password must be at least {config.STAFF_PASSWORD_MIN} characters.")
    db.add_staff(username.strip(), hash_password(password), role)


def main():
    config.DATA_DIR.mkdir(exist_ok=True)
    db = Database(config.DB_PATH, Crypto.from_keyring(), config.CLIPS_DIR)
    db.init_schema()
    username = input("Username: ").strip()
    role = input("Role (admin/operator): ").strip().lower()
    password = getpass.getpass("Password: ")
    if getpass.getpass("Repeat password: ") != password:
        sys.exit("Passwords do not match.")
    try:
        create_staff(db, username, password, role)
    except Exception as e:
        sys.exit(f"Could not create account: {e}")
    print(f"Created {role} '{username}'.")


if __name__ == "__main__":
    main()
