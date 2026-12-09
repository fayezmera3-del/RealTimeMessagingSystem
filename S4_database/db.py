# Student 4 - database setup
# Used by S1 like this:  from S4_database import db   then   db.init_db()
import os
import sqlite3

# the database file is created next to this file
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "chat.db")


def init_db():
    """Create the tables if they do not exist yet. Call once when the server starts."""
    conn = sqlite3.connect(DB_PATH, timeout=5)
    conn.execute("CREATE TABLE IF NOT EXISTS users ("
                 "username TEXT PRIMARY KEY, "
                 "salt TEXT, "          # random salt for this user's password
                 "pw_hash TEXT)")       # hashed password (never the password itself)
    # An older chat.db was created without the password columns: add them.
    columns = [row[1] for row in conn.execute("PRAGMA table_info(users)")]
    for name in ("salt", "pw_hash"):
        if name not in columns:
            conn.execute(f"ALTER TABLE users ADD COLUMN {name} TEXT")
    conn.execute("CREATE TABLE IF NOT EXISTS messages ("
                 "id TEXT PRIMARY KEY, "      # same id twice = duplicate, it is ignored
                 "sender TEXT NOT NULL, "
                 "recipient TEXT NOT NULL, "  # username or "group:<name>"
                 "text TEXT NOT NULL, "
                 "ts INTEGER NOT NULL)")      # timestamp in milliseconds
    conn.execute("CREATE INDEX IF NOT EXISTS idx_messages_ts ON messages(ts)")
    conn.commit()
    conn.close()
