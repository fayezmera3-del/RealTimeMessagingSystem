"""LAN chat server. Run from the repository root with python S1_server/server.py."""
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
sys.path.insert(0, str(ROOT))
from S4_database import db, message_repo, user_repo

from SC3_protocols import delivery, protocol_a, protocol_b  # Student 3: two protocols + acks/resends

sessions = {}  # WebSocket -> username, including multiple phones for one user
protocols = {}  # WebSocket -> protocol module (protocol_a or protocol_b) chosen in the URL
groups = {}  # group name -> usernames, including offline members


class ClientFiles(SimpleHTTPRequestHandler):
    def do_GET(self):
        if urlsplit(self.path).path != "/stats":
            return super().do_GET()
        data = json.dumps(stats.get_stats()).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def init_storage():
    db.init_db()
    delivery.init(db.DB_PATH)
    with closing(sqlite3.connect(db.DB_PATH)) as conn, conn:
        conn.execute("CREATE TABLE IF NOT EXISTS server_memberships "
                     "(name TEXT, username TEXT, PRIMARY KEY(name, username))")
        groups.clear()
        for name, user in conn.execute("SELECT name, username FROM server_memberships"):
            groups.setdefault(name, set()).add(user)


def join(name, user):
    if user in groups.get(name, ()):
        return
    with closing(sqlite3.connect(db.DB_PATH)) as conn, conn:
        conn.execute("INSERT OR IGNORE INTO server_memberships VALUES (?, ?)", (name, user))
    groups.setdefault(name, set()).add(user)


def codec(ws):
    """Protocol used by this connection: ws://host:8765/?proto=b means B, anything else A."""
    return protocols.get(ws, protocol_a)


async def send(ws, message):
    try:
        await ws.send(codec(ws).encode(message))
    except ConnectionClosed:
        pass  # Its own connection handler performs cleanup.


async def broadcast(sockets, message):
    await asyncio.gather(*(send(ws, message) for ws in sockets))


async def presence():
    await broadcast(list(sessions), dict(type="user_list", users=sorted(set(sessions.values())),
                                         registered=user_repo.list_users()))


def field(message, key):
    value = message.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Missing or invalid {key}")
    return value


async def handle(ws, msg):
    kind = msg.get("type")
    user = sessions.get(ws)
    if kind == "login" and user is None:
        user, password = field(msg, "username"), field(msg, "password")
        if not re.fullmatch(r"[A-Za-z0-9_]{2,20}", user):
            raise ValueError("Invalid username")
        if not 4 <= len(password) <= 64:
            raise ValueError("Password must be 4 to 64 characters")
        # A new username is created with this password; an existing one must match.
        # Hashing is slow on purpose, so it runs in a thread and does not block other clients.
        if not await asyncio.to_thread(user_repo.login_user, user, password):
            raise ValueError("Wrong password")
        join("General", user)
        history = [dict(item, type="message") for item in message_repo.get_history(user)
                   if not item["to"].startswith("group:") or
                   user in groups.get(item["to"][6:], ())]
        sessions[ws] = user
        await send(ws, dict(type="history", messages=history))
        await presence()
        return
    if user is None:
        raise ValueError("Log in first")
    if kind == "join_group":
        name = field(msg, "group")
        if not re.fullmatch(r"[A-Za-z0-9_ ]{2,20}", name):
            raise ValueError("Invalid group name")
        join(name, user)
        return
    if kind == "ack":
        # The receiver's phone has the message. Once every recipient acked it,
        # tell the sender's phones that it was delivered.
        sender = delivery.acked(field(msg, "id"), user)
        if sender:
            await broadcast([s for s, name in sessions.items() if name == sender],
                            dict(type="delivered", id=msg["id"]))
        return
    if kind != "message":
        raise ValueError("Unknown or unexpected message type")
    mid, target, body = (field(msg, key) for key in ("id", "to", "text"))
    ts = msg.get("timestamp")
    if type(ts) is not int or not 0 < ts < 2**63 or msg.get("from") != user:
        raise ValueError("Invalid sender or timestamp")
    recipients = {target}
    if target.startswith("group:"):
        recipients = groups.get(target[6:], set())
        if user not in recipients:
            raise ValueError("Join this group before sending")
    elif not user_repo.user_exists(target):
        raise ValueError("Unknown user: " + target)  # no message stays pending for a typo
    # No await between lookup and save: two sessions cannot accept the same ID.
    # Checking durable IDs also covers retries after a server restart.
    with closing(sqlite3.connect(db.DB_PATH)) as conn:
        prior = conn.execute("SELECT sender, recipient, text, ts FROM messages WHERE id=?",
                             (mid,)).fetchone()
    if prior and prior != (user, target, body, ts):
        raise ValueError("Message ID already used")
    if not prior:
        message = {"type": "message", "id": mid, "from": user, "to": target,
                   "text": body, "timestamp": ts}
        message_repo.save_message(message)
        stats.message_accepted()
        delivery.expect(message, recipients)  # before sending, so no ack can arrive first
        peers = [peer for peer, name in sessions.items()
                 if peer != ws and (name in recipients or name == user)]
        await broadcast(peers, message)
    await send(ws, dict(type="ack", id=mid))


async def connection(ws):
    stats.connection_change(1)
    protocols[ws] = protocol_b if parse_qs(urlsplit(ws.request.path).query).get("proto") == ["b"] else protocol_a
    try:
        async for raw in ws:
            msg = None
            try:
                msg = codec(ws).decode(raw)
                if not isinstance(msg, dict):
                    raise ValueError("Expected a message object")
                await handle(ws, msg)
            except (ValueError, RecursionError) as exc:
                error = dict(type="error", reason=str(exc))
                if isinstance(msg, dict) and isinstance(msg.get("id"), str):
                    error["id"] = msg["id"]  # lets the phone stop retrying that message
                await send(ws, error)
            except sqlite3.Error:
                logging.exception("Database operation failed")
                await send(ws, dict(type="error", reason="Database unavailable"))
    except ConnectionClosed:
        pass
    finally:
        stats.connection_change(-1)
        protocols.pop(ws, None)
        if sessions.pop(ws, None) is not None:
            await presence()


async def resend_unacked():
    """Every 5 seconds, send again what online recipients have not acked."""
    while True:
        await asyncio.sleep(5)
        for user, message in delivery.due(set(sessions.values())):
            await broadcast([s for s, name in sessions.items() if name == user], message)


async def main():
    init_storage()
    asyncio.create_task(resend_unacked())
    async with serve(connection, "0.0.0.0", 8765):
        handler = partial(ClientFiles, directory=str(ROOT / "C2_client"))
        with ThreadingHTTPServer(("0.0.0.0", 8000), handler) as http:
            thread = Thread(target=http.serve_forever, daemon=True)
            thread.start()
            print("Chat on port 8000 | WebSocket on 8765 | Metrics at /stats", flush=True)
            try:
                await asyncio.Future()
            finally:
                http.shutdown()
                thread.join()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        passessage_repo, user_repo

try:
    from SC3_protocols.protocol_a import decode, encode
except ModuleNotFoundError as exc:
    if exc.name != "SC3_protocols.protocol_a":
        raise
    # Protocol A's documented wire format while Student 3's module is pending.
    decode, encode = json.loads, json.dumps
from SC3_protocols import delivery  # Student 3: receiver acks and resends

sessions = {}  # WebSocket -> username, including multiple phones for one user
groups = {}  # group name -> usernames, including offline members


class ClientFiles(SimpleHTTPRequestHandler):
    def do_GET(self):
        if urlsplit(self.path).path != "/stats":
            return super().do_GET()
        data = json.dumps(stats.get_stats()).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def init_storage():
    db.init_db()
    delivery.init(db.DB_PATH)
    with closing(sqlite3.connect(db.DB_PATH)) as conn, conn:
        conn.execute("CREATE TABLE IF NOT EXISTS server_memberships "
                     "(name TEXT, username TEXT, PRIMARY KEY(name, username))")
        groups.clear()
        for name, user in conn.execute("SELECT name, username FROM server_memberships"):
            groups.setdefault(name, set()).add(user)


def join(name, user):
    if user in groups.get(name, ()):
        return
    with closing(sqlite3.connect(db.DB_PATH)) as conn, conn:
        conn.execute("INSERT OR IGNORE INTO server_memberships VALUES (?, ?)", (name, user))
    groups.setdefault(name, set()).add(user)


async def send(ws, message):
    try:
        await ws.send(encode(message))
    except ConnectionClosed:
        pass  # Its own connection handler performs cleanup.


async def broadcast(sockets, message):
    await asyncio.gather(*(send(ws, message) for ws in sockets))


async def presence():
    await broadcast(list(sessions), dict(type="user_list", users=sorted(set(sessions.values()))))


def field(message, key):
    value = message.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Missing or invalid {key}")
    return value


async def handle(ws, msg):
    kind = msg.get("type")
    user = sessions.get(ws)
    if kind == "login" and user is None:
        user = field(msg, "username")
        if not re.fullmatch(r"[A-Za-z0-9_]{2,20}", user):
            raise ValueError("Invalid username")
        user_repo.register_user(user)
        join("General", user)
        history = [dict(item, type="message") for item in message_repo.get_history(user)
                   if not item["to"].startswith("group:") or
                   user in groups.get(item["to"][6:], ())]
        sessions[ws] = user
        await send(ws, dict(type="history", messages=history))
        await presence()
        return
    if user is None:
        raise ValueError("Log in first")
    if kind == "join_group":
        name = field(msg, "group")
        if not re.fullmatch(r"[A-Za-z0-9_ ]{2,20}", name):
            raise ValueError("Invalid group name")
        join(name, user)
        return
    if kind == "ack":
        # The receiver's phone has the message. Once every recipient acked it,
        # tell the sender's phones that it was delivered.
        sender = delivery.acked(field(msg, "id"), user)
        if sender:
            await broadcast([s for s, name in sessions.items() if name == sender],
                            dict(type="delivered", id=msg["id"]))
        return
    if kind != "message":
        raise ValueError("Unknown or unexpected message type")
    mid, target, body = (field(msg, key) for key in ("id", "to", "text"))
    ts = msg.get("timestamp")
    if type(ts) is not int or not 0 < ts < 2**63 or msg.get("from") != user:
        raise ValueError("Invalid sender or timestamp")
    recipients = {target}
    if target.startswith("group:"):
        recipients = groups.get(target[6:], set())
        if user not in recipients:
            raise ValueError("Join this group before sending")
    # No await between lookup and save: two sessions cannot accept the same ID.
    # Checking durable IDs also covers retries after a server restart.
    with closing(sqlite3.connect(db.DB_PATH)) as conn:
        prior = conn.execute("SELECT sender, recipient, text, ts FROM messages WHERE id=?",
                             (mid,)).fetchone()
    if prior and prior != (user, target, body, ts):
        raise ValueError("Message ID already used")
    if not prior:
        message = {"type": "message", "id": mid, "from": user, "to": target,
                   "text": body, "timestamp": ts}
        message_repo.save_message(message)
        stats.message_accepted()
        delivery.expect(message, recipients)  # before sending, so no ack can arrive first
        peers = [peer for peer, name in sessions.items()
                 if peer != ws and (name in recipients or name == user)]
        await broadcast(peers, message)
    await send(ws, dict(type="ack", id=mid))


async def connection(ws):
    stats.connection_change(1)
    try:
        async for raw in ws:
            try:
                msg = decode(raw)
                if not isinstance(msg, dict):
                    raise ValueError("Expected a message object")
                await handle(ws, msg)
            except (ValueError, RecursionError) as exc:
                await send(ws, dict(type="error", reason=str(exc)))
            except sqlite3.Error:
                logging.exception("Database operation failed")
                await send(ws, dict(type="error", reason="Database unavailable"))
    except ConnectionClosed:
        pass
    finally:
        stats.connection_change(-1)
        if sessions.pop(ws, None) is not None:
            await presence()


async def resend_unacked():
    """Every 5 seconds, send again what online recipients have not acked."""
    while True:
        await asyncio.sleep(5)
        for user, message in delivery.due(set(sessions.values())):
            await broadcast([s for s, name in sessions.items() if name == user], message)


async def main():
    init_storage()
    asyncio.create_task(resend_unacked())
    async with serve(connection, "0.0.0.0", 8765):
        handler = partial(ClientFiles, directory=str(ROOT / "C2_client"))
        with ThreadingHTTPServer(("0.0.0.0", 8000), handler) as http:
            thread = Thread(target=http.serve_forever, daemon=True)
            thread.start()
            print("Chat on port 8000 | WebSocket on 8765 | Metrics at /stats", flush=True)
            try:
                await asyncio.Future()
            finally:
                http.shutdown()
                thread.join()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
