# Real-Time Client-Server Messaging System

A real-time messaging system. One laptop runs the server, and phones open the chat website through their browsers while connected to the same Wi-Fi network.

Design document (PDF): [docs/Design_Document.pdf](docs/Design_Document.pdf)

Message formats and function names: [docs/INTERFACES.md](docs/INTERFACES.md)

## Features

- One-to-one messaging.
- Group messaging. The creator chooses the members and can add more later. `General` is a public group for everyone.
- Separate chat history for each person and group.
- Multi-line messages and an emoji picker.
- Protocol A (JSON over WebSocket) and Protocol B (JSON over HTTP with long-polling), chosen on the login page.
- User registration with passwords (stored as salted hashes).
- SQLite database for users and messages.
- Message acknowledgements, resend support and no duplicate messages.
- Missed messages appear by themselves when a user reconnects (for example after airplane mode).
- Live server dashboard.
- QR code for opening the chat website on a phone.

## Project folders

| Folder | Responsibility |
|---|---|
| `C2_client/` | HTML, CSS and JavaScript client |
| `S1_server/` | Python server and server metrics |
| `SC3_protocols/` | Protocol A, Protocol B, message delivery and benchmarks |
| `S4_database/` | SQLite database and repositories |
| `docs/` | Interfaces and the design document |

## Requirements

- Python 3.10 or newer.
- A laptop and phones connected to the same Wi-Fi network.
- A modern web browser.

## Installation

Open a terminal in the main project folder and run:

```bash
python -m pip install -r requirements.txt
```

## Run the server

From the main project folder, run:

```bash
python S1_server/server.py
```

The server will start:

- HTTP website server on port `8000`.
- WebSocket chat server on port `8765`.

It will print the chat website address, the dashboard address, and a QR code in the terminal.

## Open the chat

On the laptop, open:

```text
http://localhost:8000/index.html
```

On a phone connected to the same Wi-Fi, scan the QR code printed in the terminal or open the chat address printed there.

Sign in with a username and a password of 4 to 64 characters. A new username creates a new account.

## Open the dashboard

Open the dashboard address printed in the terminal. It normally looks like:

```text
http://YOUR-LAPTOP-IP:8000/metrics.html
```

The dashboard displays:

- Active connections.
- Messages per second.
- Total messages.
- A chart of recent message activity.
- The QR code and chat website address.

## Other server addresses

The server also provides:

- `/stats` — metrics data in JSON format.
- `/info` — chat and dashboard addresses.
- `/qr.svg` — QR code as an SVG image.

## Performance tests

Compare the two protocols (start the server first):

```bash
python SC3_protocols/benchmark/http_vs_ws.py
```

The benchmark creates test users. Stop the server and delete `S4_database/chat.db` afterwards to start with a clean database.

## Performance evaluation

### Metric 2: Latency and bytes per message

**Setup:** `SC3_protocols/benchmark/http_vs_ws.py`, one sender and one receiver, 100 private messages per protocol. Latency is measured from send until the receiver has the message. Bytes count the sender's send plus the receiver's receive, headers included. Measured on localhost.

| Protocol | Average (ms) | Median (ms) | p95 (ms) | Bytes per message |
|---|---|---|---|---|
| A (JSON over WebSocket) | 16.1 | 15.6 | 26.5 | 242 |
| B (JSON over HTTP long-poll) | 30.6 | 32.2 | 36.6 | 994 |

**Explanation:**
- B uses about 4x the bytes of A: every HTTP request and response carries full headers, while a WebSocket frame adds only 2 to 8 bytes.
- B is about twice as slow: each HTTP request opens a new TCP connection, and a message needs a POST, its response, and the receiver's poll response.
- Long-polling still keeps B near real-time: about 30 ms per message, instead of waiting for a fixed polling interval.
- B's advantage: it uses only plain HTTP, so it works where WebSockets are blocked.

### Metric 3: Scalability

**Setup:** `http_vs_ws.py`, N users online (B: each with a waiting poll), one group message from one of them. Time is measured until every other member has received it. Measured on localhost.

| Users (N) | A: all received (ms) | B: all received (ms) |
|---|---|---|
| 10 | 12.6 | 36.6 |
| 50 | 105.2 | 586.9 |
| 100 | 491.6 | 1057.3 |

**Explanation:**
- Every member received the message at every size.
- A pushes the message down connections that are already open.
- In B every member's poll must be answered, and every next request needs a new TCP connection and a server thread, so the cost grows faster with N.

## If a phone cannot open the page

- Check that the phone and the laptop are on the same Wi-Fi network, with mobile data turned off.
- Check that the address starts with `http://` and ends with `:8000/index.html`.
- Allow Python through Windows Firewall on private networks.
- Some hotspots and public Wi-Fi networks stop devices from reaching each other. Use another network.

## Important

Keep the terminal running while using the chat.

The laptop and phones must be connected to the same Wi-Fi network. If Windows Firewall asks whether Python can communicate on the network, allow access on your private network.

To stop the server, return to the terminal and press `Ctrl + C`.

The SQLite database is created automatically when the server starts.
