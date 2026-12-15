# S4 - Database (Student 4)

SQLite file `S4_database/chat.db` (created on first start, ignored by git).

## Files

- `db.py` - `init_db()` creates the tables `users` and `messages`. It also adds the password columns to an older database.
- `user_repo.py` - `register_user`, `user_exists`, `login_user(username, password)` (creates the account on first login, then checks a salted PBKDF2-SHA256 hash), `list_users()`.
- `message_repo.py` - `save_message`, `get_history(user, since_ts)`, `get_group_history(group, since_ts)`.
- `test_db.py` - `python S4_database/test_db.py` (uses a temporary database).

## Tables

| Table | Columns | Created by | Purpose |
|---|---|---|---|
| `users` | `username` (primary key), `salt`, `pw_hash` | `db.py` | Accounts. The password is never stored, only a salted hash. |
| `messages` | `id` (primary key), `sender`, `recipient`, `text`, `ts` | `db.py` | Every chat message. `recipient` is a username or `group:<name>`. A repeated `id` is never stored twice. |
| `server_memberships` | `name`, `username` (together the primary key) | `S1_server/server.py` | Which users belong to which group. Reloaded when the server starts. |
| `group_creators` | `name` (primary key), `creator` | `S1_server/server.py` | The creator of each group. Only the creator can add members. |
| `pending_delivery` | `id`, `username` (together the primary key), `sender`, `wire`, `last_sent` | `SC3_protocols/delivery.py` | Messages a recipient has not acknowledged yet. The server resends them every 5 seconds. |

All tables are in the same `chat.db` file. Delete it (with the server stopped) to start with an empty database.
