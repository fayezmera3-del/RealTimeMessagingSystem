# Student 4 - test. Run from the repo root:   python S4_database/test_db.py
# Uses a temporary database, so it never touches the real chat.db.
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from S4_database import db, user_repo, message_repo

db.DB_PATH = os.path.join(tempfile.mkdtemp(), "test.db")
db.init_db()

print("register ali        :", user_repo.register_user("ali"))     # True
print("register ali again  :", user_repo.register_user("ali"))     # False
print("ali exists          :", user_repo.user_exists("ali"))       # True
print("bob exists          :", user_repo.user_exists("bob"))       # False

m1 = {"id": "m1", "from": "ali", "to": "sara", "text": "hi sara", "timestamp": 1000}
m2 = {"id": "m2", "from": "sara", "to": "ali", "text": "hi ali", "timestamp": 2000}
m3 = {"id": "m3", "from": "ali", "to": "group:General", "text": "hello all", "timestamp": 3000}
m4 = {"id": "m4", "from": "bob", "to": "sara", "text": "secret", "timestamp": 4000}
for m in (m1, m2, m3, m4, m1):  # m1 twice on purpose
    message_repo.save_message(m)
    
print("new login pw1       :", user_repo.login_user("zed", "pw1"))      # True (account created)
print("same user, pw1      :", user_repo.login_user("zed", "pw1"))      # True
print("same user, wrong pw :", user_repo.login_user("zed", "nope"))     # False
print("list_users          :", user_repo.list_users(), "(expected ali, zed)")

history = message_repo.get_history("ali")
print("ali history ids     :", [m["id"] for m in history], "(expected m1, m2, m3)")
print("since 1500          :", [m["id"] for m in message_repo.get_history("ali", 1500)], "(expected m2, m3)")
print("group history       :", [m["id"] for m in message_repo.get_group_history("General")], "(expected m3)")
