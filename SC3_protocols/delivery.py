"""Reliable delivery: remember which recipients have not acked a message yet.

How it works (application-level acks, the same idea as TCP's acks):
1. When the server forwards a message, it calls expect() with every recipient
   except the sender. Each (message, recipient) pair becomes one "pending" row.
2. When a recipient's phone acks the message, the server calls acked(). That
   row is deleted. When the last row for a message is gone, every recipient
   has it, so the sender is told it was "delivered".
3. Every few seconds the server calls due() and sends the still-pending
   messages again to recipients who are online. The phone ignores IDs it has
   already shown, so a resend can never show a message twice.

The rows live in the same SQLite file as the chat, so they survive a restart.
"""
import sqlite3
import time
from contextlib import closing

from SC3_protocols.protocol_a import decode, encode

DB_PATH = None  # set by init()
RESEND_AFTER_MS = 5000  # resend if no ack arrived within 5 seconds


def _now_ms():
    return int(time.time() * 1000)


def _connect():
    return closing(sqlite3.connect(DB_PATH, timeout=5))


def init(db_path):
    """Create the pending table if it is missing. Call once at server start."""
    global DB_PATH
    DB_PATH = db_path
    with _connect() as conn, conn:
        conn.execute("CREATE TABLE IF NOT EXISTS pending_delivery ("
                     "id TEXT, "              # message id
                     "username TEXT, "        # recipient who has not acked yet
                     "sender TEXT, "          # who to tell once everyone acked
                     "wire TEXT, "            # the encoded message, ready to resend
                     "last_sent INTEGER, "    # ms, when it was last sent to them
                     "PRIMARY KEY(id, username))")


def expect(message, recipients):
    """Record that every user in recipients still has to ack this message."""
    wire = encode(message)
    rows = [(message["id"], user, message["from"], wire, _now_ms())
            for user in recipients if user != message["from"]]
    with _connect() as conn, conn:
        conn.executemany("INSERT OR IGNORE INTO pending_delivery VALUES (?, ?, ?, ?, ?)", rows)


def acked(msg_id, username):
    """A recipient acked msg_id. Return the sender's name if this was the last
    missing ack (so the sender can be told "delivered"), otherwise None."""
    with _connect() as conn, conn:
        row = conn.execute("SELECT sender FROM pending_delivery WHERE id=? AND username=?",
                           (msg_id, username)).fetchone()
        if row is None:
            return None  # not pending: already acked, or not a recipient
        conn.execute("DELETE FROM pending_delivery WHERE id=? AND username=?", (msg_id, username))
        left = conn.execute("SELECT COUNT(*) FROM pending_delivery WHERE id=?", (msg_id,)).fetchone()[0]
    return row[0] if left == 0 else None


def due(online_users):
    """Return (username, message) pairs to send again: still not acked after
    RESEND_AFTER_MS, for users who are online now. Marks them as just sent."""
    users = list(online_users)
    if not users:
        return []
    now = _now_ms()
    marks = ",".join("?" * len(users))
    with _connect() as conn, conn:
        rows = conn.execute(f"SELECT id, username, wire FROM pending_delivery "
                            f"WHERE last_sent <= ? AND username IN ({marks})",
                            [now - RESEND_AFTER_MS, *users]).fetchall()
        conn.executemany("UPDATE pending_delivery SET last_sent=? WHERE id=? AND username=?",
                         [(now, mid, user) for mid, user, _ in rows])
    return [(user, decode(wire)) for _, user, wire in rows]
