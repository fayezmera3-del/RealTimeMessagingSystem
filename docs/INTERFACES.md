# Interfaces between team members

Everyone follows this page so that all parts connect. If you need to change something, tell the whole team first.

## 1. Stack (agreed)
- **Server side (S1, SC3, S4): Python 3.10+.**
- **Client (C2): HTML / CSS / JavaScript.** It runs in the phone's browser, so it cannot be Python.
- Libraries: `websockets` (server), `sqlite3` (built in, database). Install: `pip install websockets`
- Run everything with one command from the repo root: `python S1_server/server.py`

## 2. How the pieces connect
- Phone browser opens `http://<LAPTOP_IP>:8000/index.html`. S1's server serves the `C2_client/` folder on port 8000.
- The page then opens a WebSocket to `ws://<LAPTOP_IP>:8765`.
- S1 (server) calls S3 (protocols) to decode/encode and S4 (database) to save/load.
- S1 adds the repo root to the Python path so imports work: `from SC3_protocols import protocol_a`, `from S4_database import db`.
- All phones and the laptop must be on the same Wi-Fi.

## 3. Message format (Protocol A: JSON, used by the browser)
Client sends:
| type | fields |
|---|---|
| `login` | `username` |
| `message` | `id`, `from`, `to`, `text`, `timestamp` (ms) |
| `join_group` | `group` |
| `ack` | `id`, `from` |

Server sends:
| type | fields |
|---|---|
| `user_list` | `users` (list of usernames online) |
| `message` | `id`, `from`, `to`, `text`, `timestamp` |
| `history` | `messages` (list of `message` objects) |
| `ack` | `id` (the server saved your message) |
| `delivered` | `id` (every recipient's phone acked your message) |
| `error` | `reason` |

Rules:
- `to` is a username, or `"group:<name>"` for a group chat (example: `"group:General"`).
- `id` is unique per message. The server must drop any message whose `id` it already saw (no duplicates).
- After a user logs in, the server sends a `history` message with everything they missed (reconnect sync).
- The server forwards a private message to `to` and group messages to all group members, then sends `ack` to the sender.
- A phone sends `ack` for every message it receives, including `history`. When all recipients acked, the server sends `delivered` to the sender.
- The server resends a message every 5 seconds to an online recipient who has not acked it. The phone resends its own messages on reconnect until the server acks them. Duplicate IDs are dropped on both sides.

## 4. Functions each folder provides (Python)

**SC3_protocols** (Student 3)
- `protocol_a.encode(msg: dict) -> str` and `protocol_a.decode(raw: str) -> dict` (JSON)
- `protocol_b.encode(msg: dict) -> str` and `protocol_b.decode(raw: str) -> dict` (custom format, used for the comparison)
- `message_id.new_id(sender: str) -> str`
- `message_id.is_duplicate(msg_id: str) -> bool`
- `benchmark/compare.py` prints latency and size of Protocol A vs B

**S4_database** (Student 4)
- `db.init_db() -> None`: create tables if missing
- `user_repo.register_user(username: str) -> bool`: False if the name is taken
- `user_repo.user_exists(username: str) -> bool`
- `message_repo.save_message(msg: dict) -> None`
- `message_repo.get_history(username: str, since_ts: int = 0) -> list[dict]`: private + group messages for this user
- `message_repo.get_group_history(group: str, since_ts: int = 0) -> list[dict]`

**S1_server** (Student 1)
- `server.py`: starts the WebSocket server (port 8765) and serves `C2_client/` (port 8000)
- `stats.py`: `get_stats() -> dict` with active connections, messages per second, total messages

## 5. Who calls whom
- C2 (browser) <-> S1 over WebSocket (section 3)
- S1 -> SC3: decode incoming data, encode outgoing data, check duplicates
- S1 -> S4: save every message, load history on login
- C2 never talks to SC3 or S4 directly.

## 6. Git rules
- Only edit files in your own folder.
- Commit often with clear messages (contributions are graded).
