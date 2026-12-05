# Student 4 - message history
# A message is a dict: {"id", "from", "to", "text", "timestamp"}  (timestamp in ms)
import sqlite3
from . import db


def save_message(msg):
    """Save one message. If the id was already saved it is silently ignored (no duplicates)."""
    conn = sqlite3.connect(db.DB_PATH, timeout=5)
    conn.execute("INSERT OR IGNORE INTO messages(id, sender, recipient, text, ts) VALUES(?,?,?,?,?)",
                 (msg["id"], msg["from"], msg["to"], msg["text"], msg["timestamp"]))
    conn.commit()
    conn.close()


def get_history(username, since_ts=0):
    """All messages this user sent, received, plus every group message,
    newer than since_ts, oldest first. Use it when a user logs in or reconnects."""
    conn = sqlite3.connect(db.DB_PATH, timeout=5)
    rows = conn.execute(
        "SELECT id, sender, recipient, text, ts FROM messages "
        "WHERE ts > ? AND (sender = ? OR recipient = ? OR recipient LIKE 'group:%') "
        "ORDER BY ts ASC",
        (since_ts, username, username)).fetchall()
    conn.close()

    result = []
    for r in rows:
        result.append({"id": r[0], "from": r[1], "to": r[2], "text": r[3], "timestamp": r[4]})
    return result


def get_group_history(group, since_ts=0):
    """Messages of one group, oldest first. group can be "General" or "group:General"."""
    if not group.startswith("group:"):
        group = "group:" + group

    conn = sqlite3.connect(db.DB_PATH, timeout=5)
    rows = conn.execute(
        "SELECT id, sender, recipient, text, ts FROM messages "
        "WHERE recipient = ? AND ts > ? ORDER BY ts ASC",
        (group, since_ts)).fetchall()
    conn.close()

    result = []
    for r in rows:
        result.append({"id": r[0], "from": r[1], "to": r[2], "text": r[3], "timestamp": r[4]})
    return result
