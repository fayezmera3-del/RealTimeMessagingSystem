# Student 4 - users
import hashlib
import hmac
import os
import sqlite3
from contextlib import closing
from . import db


def register_user(username):
    """Save a new username. Returns True if created, False if the name is taken (or empty)."""
    if username is None or username.strip() == "":
        return False
    username = username.strip()

    conn = sqlite3.connect(db.DB_PATH, timeout=5)
    try:
        conn.execute("INSERT INTO users(username) VALUES(?)", (username,))
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False  # name already exists
    finally:
        conn.close()


def user_exists(username):
    """True if this username is already registered."""
    if username is None:
        return False
    conn = sqlite3.connect(db.DB_PATH, timeout=5)
    row = conn.execute("SELECT 1 FROM users WHERE username = ?", (username.strip(),)).fetchone()
    conn.close()
    return row is not None


def _hash(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 100_000).hex()


def login_user(username, password):
    """Check a login. A new username is created with this password.
    Returns True if the login is OK, False if the password is wrong."""
    with closing(sqlite3.connect(db.DB_PATH, timeout=5)) as conn, conn:
        row = conn.execute("SELECT salt, pw_hash FROM users WHERE username = ?", (username,)).fetchone()
        if row is None or row[1] is None:      # new user (or an old user without a password)
            salt = os.urandom(16)
            conn.execute("INSERT OR IGNORE INTO users(username) VALUES(?)", (username,))
            conn.execute("UPDATE users SET salt = ?, pw_hash = ? WHERE username = ?",
                         (salt.hex(), _hash(password, salt), username))
            return True
        return hmac.compare_digest(row[1], _hash(password, bytes.fromhex(row[0])))


def list_users():
    """Every registered username, sorted. Used to show offline people in the client."""
    with closing(sqlite3.connect(db.DB_PATH, timeout=5)) as conn:
        return [r[0] for r in conn.execute("SELECT username FROM users ORDER BY username")]username = ?", (username.strip(),)).fetchone()
    conn.close()
    return row is not None
