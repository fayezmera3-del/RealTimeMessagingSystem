# S4 - Database (Student 4)

SQLite file `S4_database/chat.db` (created on first start, ignored by git).
- `db.py` - `init_db()` creates the tables `users` (username, salt, password hash) and `messages` (id is the primary key, so a repeated id is never stored twice). Adds the password columns to an older database.
- `user_repo.py` - `register_user`, `user_exists`, `login_user(username, password)` (creates the account on first login, checks a salted PBKDF2 hash afterwards), `list_users()`.
- `message_repo.py` - `save_message`, `get_history(user, since_ts)`, `get_group_history(group, since_ts)`.
- `test_db.py` - `python S4_database/test_db.py` (uses a temporary database).
