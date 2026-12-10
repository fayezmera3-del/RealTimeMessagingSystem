# Real-Time Client-Server Messaging System (CSEN 503, Winter 2026)

A real-time chat. One laptop runs the server. Every team member's phone is a client that opens the chat as a web page in its browser, on the same Wi-Fi.

## Features
- One-to-one chat and group chat, with a separate chat log for every person and group
- Two application-layer protocols, chosen on the login page: **Protocol A** (JSON) and **Protocol B** (compact text)
- Reliable delivery: unique message IDs, acknowledgements, resend of unacknowledged messages, no duplicates
- Offline users receive their missed messages automatically when they reconnect
- Additional feature 1: **user registration with passwords and persistent storage** (SQLite, salted PBKDF2-SHA256 hashes, full history on any device)
- Additional feature 2: **group chat** (members saved on the server, history only for members)
- Live server metrics: active connections, messages per second, total messages

## Folders
| Folder | Part | Content |
|---|---|---|
| `S1_server/` | Server and network | `server.py` (WebSocket + web server), `stats.py` (metrics) |
| `C2_client/` | Client (browser) | HTML, CSS, JavaScript (login, chat, groups, emoji, metrics page) |
| `SC3_protocols/` | Protocols | `protocol_a.py`, `protocol_b.py`, `delivery.py` (acks and resend), `benchmark/` |
| `S4_database/` | Database | `db.py`, `user_repo.py`, `message_repo.py` (SQLite) |
| `docs/` | Team contract | `INTERFACES.md`: message formats and function names |

## How to run
1. Install Python 3.10 or newer, then: `pip install websockets`
2. Open a terminal in the project's main folder (the one that contains `S1_server`) and run: `python S1_server/server.py`
3. It prints: `Chat on port 8000 | WebSocket on 8765 | Metrics at /stats`. Keep the window open.
4. Connect the laptop and all phones to the **same Wi-Fi**. Find the laptop's address with `ipconfig` (IPv4 Address).
5. On each phone open `http://<laptop IP>:8000/index.html`. On the laptop itself use `http://localhost:8000/index.html`.
6. Sign in. A new username creates an account (password of 4 to 64 characters).
7. Live metrics: `http://<laptop IP>:8000/metrics.html` (raw data at `/stats`).

The database file `S4_database/chat.db` is created automatically. Delete it (with the server stopped) to start from empty.

## How it works
- **Ports:** 8000 serves the web page (HTTP, only to load the client); 8765 carries the chat (WebSocket over TCP).
- **Protocol A:** one JSON object per WebSocket text frame, with a `type` field (`login`, `message`, `ack`, `join_group`, `user_list`, `history`, `group_list`, `delivered`, `error`).
- **Protocol B:** one text line per message, fields separated by `|` (for example `M|id|from|to|text|timestamp`). The characters `|`, `\` and new lines are escaped. It is smaller than JSON.
- **Delivery:** each message has a unique ID. The server saves it, forwards it, and the receiving phone sends an `ack`. Unacknowledged messages are resent every 5 seconds to online users. A phone ignores IDs it already shows, so nothing appears twice.
- **Disconnects:** a closed socket is removed from the server's session list; other clients keep working.

See `docs/INTERFACES.md` for the message fields and function names.
