"""LAN messaging server.

Run from the repository root:
    python S1_server/server.py
"""

import asyncio
from contextlib import closing
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import logging
from pathlib import Path
import re
import sqlite3
import sys
from threading import Thread
from urllib.parse import parse_qs, urlsplit

from websockets.asyncio.server import serve
from websockets.exceptions import ConnectionClosed

import stats

ROOT = Path(__file__).resolve().parents[1]

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from S4_database import db, message_repo, user_repo
from SC3_protocols import delivery, protocol_a, protocol_b


# WebSocket -> username
sessions = {}

# WebSocket -> selected protocol
protocols = {}

# Group name -> set of usernames
groups = {}


class ClientFiles(SimpleHTTPRequestHandler):

    def do_GET(self):

        if urlsplit(self.path).path != "/stats":
            return super().do_GET()

        data = json.dumps(stats.get_stats()).encode("utf-8")

        self.send_response(200)
        self.send_header(
            "Content-Type",
            "application/json; charset=utf-8"
        )
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()

        self.wfile.write(data)


def init_storage():
    """Initialize database and load saved groups."""

    db.init_db()
    delivery.init(db.DB_PATH)

    with closing(sqlite3.connect(db.DB_PATH, timeout=5)) as conn, conn:

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS server_memberships (
                name TEXT NOT NULL,
                username TEXT NOT NULL,
                PRIMARY KEY(name, username)
            )
            """
        )

        groups.clear()

        rows = conn.execute(
            "SELECT name, username FROM server_memberships"
        ).fetchall()

        for group_name, username in rows:
            groups.setdefault(group_name, set()).add(username)


def join(group_name, username):
    """Add a user to a group and save membership."""

    if username in groups.get(group_name, set()):
        return

    with closing(sqlite3.connect(db.DB_PATH, timeout=5)) as conn, conn:

        conn.execute(
            """
            INSERT OR IGNORE INTO server_memberships(name, username)
            VALUES (?, ?)
            """,
            (group_name, username),
        )

    groups.setdefault(group_name, set()).add(username)


def get_codec(ws):
    """Return the protocol selected by this connection."""

    return protocols.get(ws, protocol_a)


async def send(ws, message):
    """Send a message using the connection's protocol."""

    try:
        await ws.send(get_codec(ws).encode(message))

    except ConnectionClosed:
        pass


async def broadcast(sockets, message):
    """Send a message to multiple connections."""

    await asyncio.gather(
        *(send(ws, message) for ws in sockets)
    )


async def presence():
    """Send online and registered users to connected clients."""

    await broadcast(
        list(sessions.keys()),
        {
            "type": "user_list",
            "users": sorted(set(sessions.values())),
            "registered": user_repo.list_users(),
        },
    )


def required_string(message, key, strip=True):
    """Read and validate a required string."""

    value = message.get(key)

    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Missing or invalid {key}")

    return value.strip() if strip else value


def groups_for_user(username):
    """Return all groups belonging to a user."""

    return sorted(
        group_name
        for group_name, members in groups.items()
        if username in members
    )


async def handle(ws, message):
    """Process a message received from a client."""

    kind = message.get("type")
    username = sessions.get(ws)

    # ---------------- LOGIN ----------------

    if kind == "login" and username is None:

        username = required_string(message, "username")

        password = required_string(
            message,
            "password",
            strip=False
        )

        if not re.fullmatch(r"[A-Za-z0-9_]{2,20}", username):
            raise ValueError("Invalid username")

        if not 4 <= len(password) <= 64:
            raise ValueError("Password must be 4 to 64 characters")

        valid_login = await asyncio.to_thread(
            user_repo.login_user,
            username,
            password,
        )

        if not valid_login:
            raise ValueError("Wrong password")

        join("General", username)

        sessions[ws] = username

        # FIX: Send all saved groups after login.
        await send(
            ws,
            {
                "type": "group_list",
                "groups": groups_for_user(username),
            },
        )

        # Load previous messages.
        history = []

        for item in message_repo.get_history(username):

            recipient = item["to"]

            if recipient.startswith("group:"):

                group_name = recipient[len("group:"):]

                if username not in groups.get(group_name, set()):
                    continue

            history.append(
                dict(item, type="message")
            )

        await send(
            ws,
            {
                "type": "history",
                "messages": history,
            },
        )

        await presence()

        return

    if username is None:
        raise ValueError("Log in first")

    # ---------------- JOIN GROUP ----------------

    if kind == "join_group":

        group_name = required_string(message, "group")

        if not re.fullmatch(r"[A-Za-z0-9_ ]{2,20}", group_name):
            raise ValueError("Invalid group name")

        join(group_name, username)

        # FIX: Send the complete updated group list.
        await send(
            ws,
            {
                "type": "group_list",
                "groups": groups_for_user(username),
            },
        )

        return

    # ---------------- ACKNOWLEDGEMENT ----------------

    if kind == "ack":

        message_id = required_string(message, "id")

        sender = delivery.acked(message_id, username)

        if sender:

            sender_sockets = [
                socket
                for socket, current_username in sessions.items()
                if current_username == sender
            ]

            await broadcast(
                sender_sockets,
                {
                    "type": "delivered",
                    "id": message_id,
                },
            )

        return

    # ---------------- CHAT MESSAGE ----------------

    if kind != "message":
        raise ValueError("Unknown or unexpected message type")

    message_id = required_string(message, "id")
    target = required_string(message, "to")

    # Preserve spaces and newlines in message text.
    body = required_string(
        message,
        "text",
        strip=False
    )

    timestamp = message.get("timestamp")

    if len(message_id) > 160:
        raise ValueError("Message ID is too long")

    if not body.strip():
        raise ValueError("Message cannot be empty")

    if len(body) > 10000:
        raise ValueError("Message is too long")

    if (
        type(timestamp) is not int
        or not 0 < timestamp < 2**63
        or message.get("from") != username
    ):
        raise ValueError("Invalid sender or timestamp")

    # Find recipients.
    if target.startswith("group:"):

        group_name = target[len("group:"):]

        recipients = groups.get(group_name, set())

        if username not in recipients:
            raise ValueError("Join this group before sending")

    else:

        if not re.fullmatch(r"[A-Za-z0-9_]{2,20}", target):
            raise ValueError("Invalid recipient")

        if not user_repo.user_exists(target):
            raise ValueError("Unknown user: " + target)

        recipients = {target}

    # Check for an existing message ID.
    with closing(sqlite3.connect(db.DB_PATH, timeout=5)) as conn:

        previous = conn.execute(
            """
            SELECT sender, recipient, text, ts
            FROM messages
            WHERE id = ?
            """,
            (message_id,),
        ).fetchone()

    expected_previous = (
        username,
        target,
        body,
        timestamp,
    )

    if previous and previous != expected_previous:
        raise ValueError("Message ID already used")

    if not previous:

        chat_message = {
            "type": "message",
            "id": message_id,
            "from": username,
            "to": target,
            "text": body,
            "timestamp": timestamp,
        }

        message_repo.save_message(chat_message)

        stats.message_accepted()

        delivery.expect(
            chat_message,
            recipients
        )

        # Send to recipients and the sender's other devices.
        peers = [
            peer
            for peer, current_username in sessions.items()
            if peer != ws and (
                current_username in recipients
                or current_username == username
            )
        ]

        await broadcast(peers, chat_message)

    # Tell the sender that the message was saved.
    await send(
        ws,
        {
            "type": "ack",
            "id": message_id,
        },
    )


async def connection(ws):
    """Handle one WebSocket connection."""

    stats.connection_change(1)

    query = parse_qs(urlsplit(ws.request.path).query)

    protocols[ws] = (
        protocol_b
        if query.get("proto") == ["b"]
        else protocol_a
    )

    try:

        async for raw in ws:

            decoded_message = None

            try:

                decoded_message = get_codec(ws).decode(raw)

                if not isinstance(decoded_message, dict):
                    raise ValueError("Expected a message object")

                await handle(ws, decoded_message)

            except (ValueError, RecursionError) as exc:

                error_message = {
                    "type": "error",
                    "reason": str(exc),
                }

                if (
                    isinstance(decoded_message, dict)
                    and isinstance(decoded_message.get("id"), str)
                ):
                    error_message["id"] = decoded_message["id"]

                await send(ws, error_message)

            except sqlite3.Error:

                logging.exception("Database operation failed")

                await send(
                    ws,
                    {
                        "type": "error",
                        "reason": "Database unavailable",
                    },
                )

    except ConnectionClosed:
        pass

    finally:

        stats.connection_change(-1)

        protocols.pop(ws, None)

        if sessions.pop(ws, None) is not None:
            await presence()


async def resend_unacked():
    """Resend unacknowledged messages to online users."""

    while True:

        await asyncio.sleep(5)

        online_users = set(sessions.values())

        for username, message in delivery.due(online_users):

            recipient_sockets = [
                socket
                for socket, current_username in sessions.items()
                if current_username == username
            ]

            await broadcast(
                recipient_sockets,
                message
            )


async def main():
    """Start the HTTP and WebSocket servers."""

    init_storage()

    asyncio.create_task(resend_unacked())

            asyncio.create_task(resend_unacked())

        async with serve(connection, "0.0.0.0", 8765, ...):   

        handler = partial(
            ClientFiles,
            directory=str(ROOT / "C2_client"),
        )

        with ThreadingHTTPServer(
            ("0.0.0.0", 8000),
            handler
        ) as http_server:

            http_thread = Thread(
                target=http_server.serve_forever,
                daemon=True,
            )

            http_thread.start()

            print(
                "Chat on port 8000 | WebSocket on 8765 | Metrics at /stats",
                flush=True,
            )

            try:
                await asyncio.Future()

            finally:
                http_server.shutdown()
                http_thread.join()


if __name__ == "__main__":

    try:
        asyncio.run(main())

    except KeyboardInterrupt:
        pass
