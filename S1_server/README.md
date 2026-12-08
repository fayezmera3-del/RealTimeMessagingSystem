# Student 1 — Server and network management

From the repository root, run:

    python -m pip install "websockets>=14,<17"
    python S1_server/server.py

Connect phones to the laptop's Wi-Fi and open http://<laptop-IP>:8000/index.html.
The browser uses WebSocket port 8765. Visit /stats on port 8000 for the live
socket count, accepted messages in the past second, and total accepted since startup.

A sender acknowledgement means the message was saved. Retrying the same message
ID returns the acknowledgement again without forwarding it twice. Group membership
is stored in server_memberships in the project's SQLite database so an offline
member still receives group history after restarting the server. Login identifies
the user by the username supplied by the current browser client.

Protocol A uses Student 3's codec when available and standard JSON otherwise.
