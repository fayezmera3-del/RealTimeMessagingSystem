
# Student 4 - database test
# Run from the repository root:
# python S4_database/test_db.py

import os
import sys
import tempfile

sys.path.insert(
    0,
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
)

from S4_database import db, user_repo, message_repo

# Use a temporary database so the real chat database is not changed.
db.DB_PATH = os.path.join(tempfile.mkdtemp(), "test.db")
db.init_db()

print("register ali        :", user_repo.register_user("ali"))
print("register ali again  :", user_repo.register_user("ali"))
print("ali exists          :", user_repo.user_exists("ali"))
print("bob exists          :", user_repo.user_exists("bob"))

m1 = {
    "id": "m1",
    "from": "ali",
    "to": "sara",
    "text": "hi sara",
    "timestamp": 1000,
}

m2 = {
    "id": "m2",
    "from": "sara",
    "to": "ali",
    "text": "hi ali",
    "timestamp": 2000,
}

m3 = {
    "id": "m3",
    "from": "ali",
    "to": "group:General",
    "text": "hello all",
    "timestamp": 3000,
}

m4 = {
    "id": "m4",
    "from": "bob",
    "to": "sara",
    "text": "secret",
    "timestamp": 4000,
}

for message in (m1, m2, m3, m4, m1):
    message_repo.save_message(message)

# Passwords must be at least 4 characters.
print(
    "new login pw1234    :",
    user_repo.login_user("zed", "pw1234"),
)

print(
    "same user pw1234    :",
    user_repo.login_user("zed", "pw1234"),
)

print(
    "same user wrong pw  :",
    user_repo.login_user("zed", "wrongpw"),
)

print("list_users          :", user_repo.list_users())

history = message_repo.get_history("ali")

print(
    "ali history ids     :",
    [message["id"] for message in history],
)

print(
    "since 1500          :",
    [
        message["id"]
        for message in message_repo.get_history("ali", 1500)
    ],
)

print(
    "group history       :",
    [
        message["id"]
        for message in message_repo.get_group_history("General")
    ],
)
