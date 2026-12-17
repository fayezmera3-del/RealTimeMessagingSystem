"""LAN messaging server.

Run from the repository root:
    python S1_server/server.py
"""

import asyncio
from contextlib import closing, suppress
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
import json
import logging
import webbrowser
from pathlib import Path
import qrcode
from qrcode.image.svg import SvgPathImage
import re
import secrets #used for generating unguessable tokens for HTTP clients
import socket
import sqlite3
import sys
from threading import Condition , Thread
from urllib.parse import parse_qs, urlsplit

from websockets.asyncio.server import serve
from websockets.exceptions import ConnectionClosed

import stats

ROOT = Path(__file__).resolve().parents[1]

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from S4_database import db, message_repo, user_repo
from SC3_protocols import delivery, protocol_a, protocol_b


HTTP_PORT = 8000
WS_PORT = 8765

# WebSocket -> username
sessions = {}
#the asyncio loop , the HTTP thread uses it to run async code
main_loop = None
# WebSocket -> selected protocol
protocols = {}

# Group name -> set of usernames
groups = {}

# Group name -> creator username
group_creators = {}


def get_lan_ip():
    """Find this computer's local network IP address."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    try:
        sock.connect(("8.8.8.8", 80))
        return sock.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        sock.close()


def get_chat_url():
    """Return the address that phones on the same Wi-Fi can open."""
    return f"http://{get_lan_ip()}:{HTTP_PORT}/index.html"


def make_qr_svg():
    """Create an SVG QR code for the chat website."""
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=8,
        border=4,
    )
    qr.add_data(get_chat_url())
    qr.make(fit=True)

    output = BytesIO()
    image = qr.make_image(image_factory=SvgPathImage)
    image.save(output)
    return output.getvalue()

class HttpClient:

    def __init__(self):
        self.inbox = [] #the messages waiting for the client poll
        self.ready = Condition() #used to notify the HTTP thread that a new message has arrived
    
    async def send(self,text):
        with self.ready:#takes the lock for the indented block and immediatly realeses it afterwards
            self.inbox.append(text) #adds the message to the inbox
            self.ready.notify_all() #notify the HTTP thread that a new message has arrived

    def wait_for_messages(self, timeout):
        with self.ready:
            self.ready.wait_for(lambda: self.inbox, timeout)# sleep until inbox is not empty, max timeout
            messages = self.inbox.copy() #copy the inbox to a new list
            self.inbox.clear() #clear the inbox
            return messages #return the copied list of messages

http_clients = {} #holds the token:mailbox pairs for all the logged-in HTTP clients

class ClientFiles(SimpleHTTPRequestHandler):
    """Serve the browser client and server information endpoints."""

    def send_bytes(self, data, content_type , status=200):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def get_mailbox(self):
        auth = self.headers.get("Authorization" , "")
        token = auth.removeprefix("Bearer ") #removes the Bearer prefix leaving only the token
        mailbox = http_clients.get(token) #looks up the mailbox for the token in the global dictionary
        return mailbox #returns the mailbox or None if the token is invalid
    
    def do_GET(self):
        path = urlsplit(self.path).path

        if path == "/stats":
            data = json.dumps(stats.get_stats()).encode("utf-8")
            return self.send_bytes(
                data,
                "application/json; charset=utf-8",
            )
        
        if path == "/api/poll":
            mailbox = self.get_mailbox()
            if mailbox is None:
                reply = {"type" : "error" , "message" : "Invalid or missing token"}
                data = json.dumps(reply).encode("utf-8")
                return self.send_bytes(data, "application/json; charset=utf-8", 401)
            raw = mailbox.wait_for_messages(timeout=25) #wait for messages for 25 seconds
            messages = [json.loads(text) for text in raw]#because raw is a list of string and json loads run on a single string so we need to run it element by element
            data = json.dumps( {"type" : "batch" , "messages" : messages}).encode("utf-8") #builds the server answer with the messages and type batch
            return self.send_bytes(
                data,
                "application/json; charset=utf-8",
            )
        if path == "/info":
            ip = get_lan_ip()
            information = {
                "lan_ip": ip,
                "chat_url": f"http://{ip}:{HTTP_PORT}/index.html",
                "dashboard_url": f"http://{ip}:{HTTP_PORT}/metrics.html",
                "qr_url": f"http://{ip}:{HTTP_PORT}/qr.svg",
            }
            data = json.dumps(information).encode("utf-8")
            return self.send_bytes(
                data,
                "application/json; charset=utf-8",
            )

        if path == "/qr.svg":
            return self.send_bytes(
                make_qr_svg(),
                "image/svg+xml; charset=utf-8",
            )

        return super().do_GET()

    def do_POST(self):
        path= urlsplit(self.path).path

        if path == "/api/send":
            try : 
                mailbox = self.get_mailbox() #gets the mailbox for the client using the token in the Authorization header
                if mailbox is None: #if the token is invalid or missing, the mailbox will be None
                    reply = {"type": "error", "message": "Invalid or missing token"} #builds the server answer with the error message and type error
                    data = json.dumps(reply).encode("utf-8") # dict -> text -> bytes(formulate the response that will be sent to the client)
                    return self.send_bytes(data, "application/json; charset=utf-8", 401) #sends the response to the client with the appropriate content type and length using our own helper function with status code 401
                length = int(self.headers["Content-Length"]) #extracts the length of the data
                raw = self.rfile.read(length) #reads exactky the length of the data from the bytestream and stores it in raw
                message = json.loads(raw) #converts the raw bytes into a python dictionary
                message["type"] = "message" #the URL says it's a chat message; Protocol A's handle needs the type
                future = asyncio.run_coroutine_threadsafe(handle(mailbox, message), main_loop) #run Protocol A's checks, saving and delivery
                future.result(timeout=10) #wait; raises ValueError if a check failed (e.g. unknown user)
                reply = {"type": "ack", "id": message["id"]}# builds the server answer with the message id and type ack
                data = json.dumps(reply).encode("utf-8")   # dict -> text -> bytes(formulate the response that will be sent to the client)
                return self.send_bytes(data, "application/json; charset=utf-8")#sends the response to the client with the appropriate content type and length using our own helper function
            except KeyError as error: #key error is for data that is missing some keys
                text = "Missing field: " + str(error.args[0]) #error.args[0] is the name of the missing key, e.g. id
            except json.JSONDecodeError: # body is not valid JSON: the client's mistake
                reply = {"type": "error", "message": "Invalid JSON"}
                data = json.dumps(reply).encode("utf-8")
                return self.send_bytes(data, "application/json; charset=utf-8", 400)
            except ValueError as error: #Protocol A's checks failed (unknown user, too long, wrong sender...)
                text = str(error)
            # only reached when one of the two except blocks ran: answer 400 with the reason
            reply = {"type": "error", "message": text} #builds the server answer with the error message and type error
            data = json.dumps(reply).encode("utf-8") # dict -> text -> bytes(formulate the response that will be sent to the client)
            return self.send_bytes(data, "application/json; charset=utf-8",400) #sends the response to the client with the appropriate content type and length using our own helper function with status code 400
        
        elif path == "/api/ack":
            try : 
                mailbox = self.get_mailbox() #gets the mailbox for the client using the token in the Authorization header
                if mailbox is None: #if the token is invalid or missing, the mailbox will be None
                    reply = {"type": "error", "message": "Invalid or missing token"} #builds the server answer with the error message and type error
                    data = json.dumps(reply).encode("utf-8") # dict -> text -> bytes(formulate the response that will be sent to the client)
                    return self.send_bytes(data, "application/json; charset=utf-8", 401) #sends the response to the client with the appropriate content type and length using our own helper function with status code 401
                length = int(self.headers["Content-Length"]) #extracts the length of the data
                raw = self.rfile.read(length) #reads exactky the length of the data from the bytestream and stores it in raw
                message = json.loads(raw) #converts the raw bytes into a python dictionary
                message["type"] = "ack" #the URL says it's an ack; Protocol A's handle needs the type
                future = asyncio.run_coroutine_threadsafe(handle(mailbox, message), main_loop) #run Protocol A's ack handling , to send deliverd to the sender
                future.result(timeout=10) #wait; raises ValueError if a check failed (e.g. missing id)
                reply = {"type":"ok"}
                data = json.dumps(reply).encode("utf-8")   # dict -> text -> bytes(formulate the response that will be sent to the client)
                return self.send_bytes(data, "application/json; charset=utf-8")#sends the response to the client with the appropriate content type and length using our own helper function
            except KeyError as error: #key error is for data that is missing some keys
                text = "Missing field: " + str(error.args[0]) #error.args[0] is the name of the missing key, e.g. id
            except json.JSONDecodeError: # body is not valid JSON: the client's mistake
                reply = {"type": "error", "message": "Invalid JSON"}
                data = json.dumps(reply).encode("utf-8")
                return self.send_bytes(data, "application/json; charset=utf-8", 400)
            except ValueError as error: #Protocol A's checks failed (unknown user, too long, wrong sender...)
                text = str(error)
            # only reached when one of the two except blocks ran: answer 400 with the reason
            reply = {"type": "error", "message": text} #builds the server answer with the error message and type error
            data = json.dumps(reply).encode("utf-8") # dict -> text -> bytes(formulate the response that will be sent to the client)
            return self.send_bytes(data, "application/json; charset=utf-8",400) #sends the response to the client with the appropriate content type and length using our own helper function with status code 400         

        elif path == "/api/group":
            try : 
                mailbox = self.get_mailbox() #gets the mailbox for the client using the token in the Authorization header
                if mailbox is None: #if the token is invalid or missing, the mailbox will be None
                    reply = {"type": "error", "message": "Invalid or missing token"} #builds the server answer with the error message and type error
                    data = json.dumps(reply).encode("utf-8") # dict -> text -> bytes(formulate the response that will be sent to the client)
                    return self.send_bytes(data, "application/json; charset=utf-8", 401) #sends the response to the client with the appropriate content type and length using our own helper function with status code 401
                length = int(self.headers["Content-Length"]) #extracts the length of the data
                raw = self.rfile.read(length) #reads exactky the length of the data from the bytestream and stores it in raw
                message = json.loads(raw) #converts the raw bytes into a python dictionary
                # only group actions may come through this URL; otherwise someone could send e.g. {"type":"login"} here
                if message.get("type") not in ("join_group", "create_group", "add_member"):
                    raise ValueError("Unsupported group operation")
                # unlike /api/send and /api/ack we keep the type the browser sent: it says WHICH group action this is
                future = asyncio.run_coroutine_threadsafe(handle(mailbox, message), main_loop) #run Protocol A's group handling (join, create or add a member)
                future.result(timeout=10) #wait; raises ValueError if a check failed (e.g. missing group name, not allowed to add)
                reply = {"type":"ok"} #nothing to return: the new group list arrives in the mailbox via the next poll
                data = json.dumps(reply).encode("utf-8")   # dict -> text -> bytes(formulate the response that will be sent to the client)
                return self.send_bytes(data, "application/json; charset=utf-8")#sends the response to the client with the appropriate content type and length using our own helper function
            except KeyError as error: #key error is for data that is missing some keys
                text = "Missing field: " + str(error.args[0]) #error.args[0] is the name of the missing key, e.g. id
            except json.JSONDecodeError: # body is not valid JSON: the client's mistake
                reply = {"type": "error", "message": "Invalid JSON"}
                data = json.dumps(reply).encode("utf-8")
                return self.send_bytes(data, "application/json; charset=utf-8", 400)
            except ValueError as error: #unsupported type, or Protocol A's group checks failed
                text = str(error)
            # only reached when the KeyError or ValueError block ran: answer 400 with the reason
            reply = {"type": "error", "message": text} #builds the server answer with the error message and type error
            data = json.dumps(reply).encode("utf-8") # dict -> text -> bytes(formulate the response that will be sent to the client)
            return self.send_bytes(data, "application/json; charset=utf-8",400) #sends the response to the client with the appropriate content type and length using our own helper function with status code 400


        elif path == "/api/login":
            try :
                length = int(self.headers["Content-Length"]) #extracts the length of the data
                raw = self.rfile.read(length)
                message = json.loads(raw)
                mailbox = HttpClient() #creates a new mailbox for the client
                login = {"type": "login", "username": message.get("username"), "password": message.get("password")} #builds the login message that will be sent to the websocket server
                future = asyncio.run_coroutine_threadsafe(handle(mailbox , login),main_loop)  #asks the asyncio loop to run Protocol A's login with our mailbox
                future.result(timeout = 10) #waits for the result of the login, with a timeout of 10 seconds
                token = secrets.token_hex(16) #generates a random token for the client
                http_clients[token] = mailbox #stores the mailbox in the global dictionary with the token as the key
                reply = {"token" : token} #adding the type here is not necessary because the client knows that this is a login response(unlike protocol A where everything is sent over a single websocket connection)
                data = json.dumps(reply).encode("utf-8") # dict -> text -> bytes(formulate the response that will be sent to the client)
                return self.send_bytes(data, "application/json; charset=utf-8")
            except json.JSONDecodeError: # body is not valid JSON: the client's mistake, not a failed login
                reply = {"type": "error", "message": "Invalid JSON"}
                data = json.dumps(reply).encode("utf-8")
                return self.send_bytes(data, "application/json; charset=utf-8", 400)
            except ValueError as error:
                reply = {"type": "error", "message": str(error)} 
                data = json.dumps(reply).encode("utf-8")
                return self.send_bytes(data, "application/json; charset=utf-8", 401)
        else: 
            return self.send_error(404)#sends error if the path is not as desired

    def log_message(self, format, *args):
        # The dashboard asks for /stats every second. Keep those requests out of
        # the terminal so the links and the QR code stay visible.
        if urlsplit(self.path).path in ("/stats", "/info", "/qr.svg"):
            return
        super().log_message(format, *args)


def init_storage():
    """Initialize the database and load saved groups and creators."""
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

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS group_creators (
                name TEXT PRIMARY KEY,
                creator TEXT NOT NULL
            )
            """
        )

        groups.clear()
        group_creators.clear()

        rows = conn.execute(
            "SELECT name, username FROM server_memberships"
        ).fetchall()

        for group_name, username in rows:
            groups.setdefault(group_name, set()).add(username)

        creator_rows = conn.execute(
            "SELECT name, creator FROM group_creators"
        ).fetchall()

        for group_name, creator in creator_rows:
            group_creators[group_name] = creator


def join(group_name, username):
    """Add a user to a group and save the membership."""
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
    """Send a message using this connection's protocol."""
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


async def send_group_list(username):
    """Send the updated group list to all devices of one user."""
    user_sockets = [
        ws
        for ws, current_username in sessions.items()
        if current_username == username
    ]

    await broadcast(
        user_sockets,
        {
            "type": "group_list",
            "groups": groups_for_user(username),
        },
    )


async def handle(ws, message):
    """Process one message received from a client."""
    kind = message.get("type")
    username = sessions.get(ws)

    # ---------------- LOGIN ----------------

    if kind == "login" and username is None:
        username = required_string(message, "username")
        password = required_string(
            message,
            "password",
            strip=False,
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

        await send(
            ws,
            {
                "type": "group_list",
                "groups": groups_for_user(username),
            },
        )

        # Load previous messages, but only groups this user belongs to.
        history = []

        for item in message_repo.get_history(username):
            recipient = item["to"]

            if recipient.startswith("group:"):
                group_name = recipient[len("group:"):]

                if username not in groups.get(group_name, set()):
                    continue

            history.append(dict(item, type="message"))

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

    # ---------------- CREATE GROUP ----------------

    if kind == "create_group":
        group_name = required_string(message, "group")

        if not re.fullmatch(r"[A-Za-z0-9_ ]{2,20}", group_name):
            raise ValueError("Invalid group name")

        if group_name in groups:
            raise ValueError("A group with this name already exists")

        selected_members = message.get("members")

        if not isinstance(selected_members, list):
            raise ValueError("Group members must be a list")

        # The creator is automatically included.
        members = [username]

        for member in selected_members:
            if not isinstance(member, str):
                raise ValueError("Invalid group member")

            member = member.strip()

            if not re.fullmatch(r"[A-Za-z0-9_]{2,20}", member):
                raise ValueError("Invalid username in group members")

            if not user_repo.user_exists(member):
                raise ValueError("Unknown user: " + member)

            if member not in members:
                members.append(member)

        # Save all memberships and the creator in the database.
        with closing(sqlite3.connect(db.DB_PATH, timeout=5)) as conn, conn:
            for member in members:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO server_memberships(name, username)
                    VALUES (?, ?)
                    """,
                    (group_name, member),
                )

            conn.execute(
                """
                INSERT INTO group_creators(name, creator)
                VALUES (?, ?)
                """,
                (group_name, username),
            )

        # Update the in-memory group information.
        groups[group_name] = set(members)
        group_creators[group_name] = username

        # Update every connected device belonging to a group member.
        for member in members:
            await send_group_list(member)

        return

    # ---------------- ADD MEMBER ----------------

    if kind == "add_member":
        group_name = required_string(message, "group")
        new_member = required_string(message, "username")

        if not re.fullmatch(r"[A-Za-z0-9_ ]{2,20}", group_name):
            raise ValueError("Invalid group name")

        if not re.fullmatch(r"[A-Za-z0-9_]{2,20}", new_member):
            raise ValueError("Invalid username")

        if group_name not in groups:
            raise ValueError("Group does not exist")

        # Only the original creator can add members.
        if group_creators.get(group_name) != username:
            raise ValueError("Only the group creator can add members")

        if not user_repo.user_exists(new_member):
            raise ValueError("Unknown user: " + new_member)

        # Save the new membership.
        join(group_name, new_member)

        # Update the new member's devices automatically.
        await send_group_list(new_member)

        # Also refresh the creator's group list.
        await send_group_list(username)

        return

    # ---------------- JOIN GROUP ----------------

    if kind == "join_group":
        group_name = required_string(message, "group")

        # General is the public group. Other groups require
        # their creator to add new members.
        if group_name != "General":
            raise ValueError(
                "Only the group creator can add members to this group"
            )

        join("General", username)

        await send(
            ws,
            {
                "type": "group_list",
                "groups": groups_for_user(username),
            },
        )
        return

    # ---------------- MESSAGE ACKNOWLEDGEMENT ----------------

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

    body = required_string(
        message,
        "text",
        strip=False,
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

    # Find the recipients.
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

    # Check whether this message ID was already saved.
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

        delivery.expect(chat_message, recipients)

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
    """Resend unacknowledged messages to users who are online."""
    while True:
        await asyncio.sleep(5)

        online_users = set(sessions.values())

        for username, message in delivery.due(online_users):
            recipient_sockets = [
                socket
                for socket, current_username in sessions.items()
                if current_username == username
            ]

            await broadcast(recipient_sockets, message)


def print_startup_information():
    """Print the links and QR code, then open the pages in a browser."""
    ip = get_lan_ip()

    chat_url = f"http://{ip}:{HTTP_PORT}/index.html"
    dashboard_url = f"http://{ip}:{HTTP_PORT}/metrics.html"
    qr_url = f"http://{ip}:{HTTP_PORT}/qr.svg"

    print("\n" + "=" * 58)
    print("REAL-TIME MESSAGING SYSTEM IS RUNNING")
    print("=" * 58)

    print(f"\nChat website:  {chat_url}")
    print(f"Dashboard:     {dashboard_url}")
    print(f"QR code page:  {qr_url}")
    print(f"WebSocket:     ws://{ip}:{WS_PORT}")

    print("\nOpening the chat website and dashboard...")

    webbrowser.open_new_tab(chat_url)
    webbrowser.open_new_tab(dashboard_url)

    print("\nScan this QR code with your phone:\n")

    qr = qrcode.QRCode(box_size=1, border=2)
    qr.add_data(chat_url)
    qr.make(fit=True)
    qr.print_ascii(invert=True)

    print("\nKeep this terminal open while using the chat.")
    print("=" * 58 + "\n")


async def main():
    """Start the HTTP and WebSocket servers."""
    global main_loop 
    main_loop = asyncio.get_running_loop() #store the asyncio loop in a global variable so that the HTTP thread can use it to run async code
    init_storage()

    handler = partial(
        ClientFiles,
        directory=str(ROOT / "C2_client"),
    )

    http_server = ThreadingHTTPServer(
        ("0.0.0.0", HTTP_PORT),
        handler,
    )

    http_thread = Thread(
        target=http_server.serve_forever,
        daemon=True,
    )
    http_thread.start()

    resend_task = None

    try:
        print_startup_information()

        async with serve(
            connection,
            "0.0.0.0",
            WS_PORT,
            ping_interval=5,
            ping_timeout=5,
        ):
            resend_task = asyncio.create_task(resend_unacked())
            await asyncio.Future()

    finally:
        if resend_task is not None:
            resend_task.cancel()

            with suppress(asyncio.CancelledError):
                await resend_task

        http_server.shutdown()
        http_server.server_close()
        http_thread.join()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nServer stopped.")
