# Interfaces between team members

Everyone follows this document so that all project parts connect correctly.

## 1. Technology

- Server: Python 3.10 or newer.
- Client: HTML, CSS and JavaScript.
- Database: SQLite.
- WebSocket library: `websockets`.
- QR code library: `qrcode`.

Install the Python packages from the project root:

```bash
python -m pip install -r requirements.txt
```

Start the project from the project root:

```bash
python S1_server/server.py
```

## 2. How the parts connect

1. A phone browser opens `http://<LAPTOP_IP>:8000/index.html`.
2. The server serves the files inside `C2_client/`.
3. The browser connects to `ws://<LAPTOP_IP>:8765`.
4. S1 receives and processes the messages.
5. S1 uses SC3 to encode and decode the selected protocol.
6. S1 uses S4 to register users and save or load messages.

All phones and the laptop must be connected to the same Wi-Fi network.

## 3. Client messages — Protocol A

| Type | Fields |
|---|---|
| `login` | `username`, `password` |
| `message` | `id`, `from`, `to`, `text`, `timestamp` |
| `create_group` | `group`, `members` (list of usernames) |
| `add_member` | `group`, `username` |
| `join_group` | `group` (only for the public group `General`) |
| `ack` | `id` |

The password must contain between 4 and 64 characters.

A username must contain 2 to 20 letters, numbers or underscores.

## 4. Server messages — Protocol A

| Type | Fields |
|---|---|
| `user_list` | `users`, `registered` |
| `message` | `id`, `from`, `to`, `text`, `timestamp` |
| `history` | `messages` |
| `group_list` | `groups` |
| `ack` | `id` |
| `delivered` | `id` |
| `error` | `reason`, optionally `id` |

## 5. Message rules

- `to` is a username or a group address such as `group:General`.
- Every message has a unique ID.
- The server saves messages in the database.
- The server sends an acknowledgement after saving a message.
- A receiving client acknowledges a received message.
- The server resends messages that have not been acknowledged.
- The client uses message IDs to avoid displaying the same message twice.
- When a user reconnects, the server sends the available message history.
- Group history is sent only to users who belong to that group.
- `join_group` works only for the public group `General`.
- A group is created with `create_group`. The creator is added automatically and chooses the other members.
- Only the group creator can add members with `add_member`.
- A group name contains 2 to 20 letters, numbers, spaces or underscores.

## 6. Protocols

### Protocol A

Protocol A uses JSON text messages.

Example login message:

```json
{
  "type": "login",
  "username": "ali",
  "password": "pw1234"
}
```

### Protocol B

Protocol B uses compact text messages with fields separated by `|`.

The characters `|`, backslash, newline and carriage return are escaped.

Important message codes:

| Code | Meaning |
|---|---|
| `L` | Login |
| `M` | Chat message |
| `C` | Create group (`C\|group\|member1,member2`) |
| `N` | Add member to a group |
| `G` | Join group |
| `A` | Acknowledgement |
| `D` | Delivered |
| `U` | User list |
| `J` | Group list |
| `H` | Message history |
| `E` | Error |

## 7. Database functions

The `S4_database` folder provides:

- `db.init_db()` — creates the database tables.
- `user_repo.register_user(username)` — creates a legacy username-only record.
- `user_repo.login_user(username, password)` — creates an account or checks its password.
- `user_repo.user_exists(username)` — checks whether a username exists.
- `user_repo.list_users()` — returns registered usernames.
- `message_repo.save_message(message)` — saves a message.
- `message_repo.get_history(username, since_ts=0)` — loads the user's message history.
- `message_repo.get_group_history(group, since_ts=0)` — loads a group's message history.

## 8. Server endpoints

The HTTP server uses port `8000`.

| Address | Purpose |
|---|---|
| `/index.html` | Login page |
| `/chat.html` | Chat page |
| `/metrics.html` | Server dashboard |
| `/stats` | Live metrics in JSON |
| `/info` | Chat and dashboard addresses |
| `/qr.svg` | QR code for the chat website |

The WebSocket server uses port `8765`.

## 9. Git rules

- Each team member should work in their assigned folder.
- Commit changes regularly.
- Use clear commit messages.
- Tell the team before changing shared interfaces or message formats.
