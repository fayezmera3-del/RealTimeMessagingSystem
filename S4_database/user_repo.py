"""User registration and password verification."""

import hashlib
import hmac
import os
import sqlite3
from contextlib import closing

from . import db


_ITERATIONS = 200_000


def _hash_password(password: str, salt: bytes) -> str:
    """Return a PBKDF2-SHA256 password hash."""
    return hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        _ITERATIONS,
    ).hex()


def register_user(username: str) -> bool:
    """Create a username-only legacy record."""

    if not isinstance(username, str):
        return False

    username = username.strip()

    if not username:
        return False

    try:
        with closing(sqlite3.connect(db.DB_PATH, timeout=5)) as conn, conn:
            conn.execute(
                "INSERT INTO users(username) VALUES (?)",
                (username,),
            )

        return True

    except sqlite3.IntegrityError:
        return False


def user_exists(username: str) -> bool:
    """Return True when the username exists."""

    if not isinstance(username, str):
        return False

    with closing(sqlite3.connect(db.DB_PATH, timeout=5)) as conn:
        row = conn.execute(
            "SELECT 1 FROM users WHERE username = ?",
            (username.strip(),),
        ).fetchone()

    return row is not None


def login_user(username: str, password: str) -> bool:
    """Create a new account or verify an existing account."""

    if not isinstance(username, str) or not isinstance(password, str):
        return False

    username = username.strip()

    if not username or not 4 <= len(password) <= 64:
        return False

    with closing(sqlite3.connect(db.DB_PATH, timeout=5)) as conn, conn:

        row = conn.execute(
            "SELECT salt, pw_hash FROM users WHERE username = ?",
            (username,),
        ).fetchone()

        # Create a new account.
        if row is None:

            salt = os.urandom(16)

            password_hash = _hash_password(password, salt)

            conn.execute(
                """
                INSERT INTO users(username, salt, pw_hash)
                VALUES (?, ?, ?)
                """,
                (username, salt.hex(), password_hash),
            )

            return True

        # Do not allow an old username-only account to be claimed.
        salt_hex, stored_hash = row

        if not salt_hex or not stored_hash:
            return False

        try:
            salt = bytes.fromhex(salt_hex)
        except ValueError:
            return False

        candidate_hash = _hash_password(password, salt)

        return hmac.compare_digest(
            stored_hash,
            candidate_hash,
        )


def list_users() -> list[str]:
    """Return all registered usernames alphabetically."""

    with closing(sqlite3.connect(db.DB_PATH, timeout=5)) as conn:

        rows = conn.execute(
            "SELECT username FROM users ORDER BY username"
        ).fetchall()

    return [row[0] for row in rows]
