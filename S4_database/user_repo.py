# Student 4 - users
import sqlite3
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
