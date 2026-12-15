# Real-Time Client-Server Messaging System

A real-time messaging system. One laptop runs the server, and phones open the chat website through their browsers while connected to the same Wi-Fi network.

Design document (PDF): [docs/Design_Document.pdf](docs/Design_Document.pdf)

Message formats and function names: [docs/INTERFACES.md](docs/INTERFACES.md)

## Features

- One-to-one messaging.
- Group messaging. The creator chooses the members and can add more later. `General` is a public group for everyone.
- Separate chat history for each person and group.
- Multi-line messages and an emoji picker.
- Protocol A (JSON) and Protocol B (compact text), chosen on the login page.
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

Compare the two protocols (no server needed):

```bash
python SC3_protocols/benchmark/compare.py
```

Measure latency and the number of clients (start the server first):

```bash
python SC3_protocols/benchmark/load_test.py localhost
```

The load test creates many test users and groups. Stop the server and delete `S4_database/chat.db` afterwards to start with a clean database.

## Performance evaluation

### Metric 2: Latency

**Setup:** `SC3_protocols/benchmark/load_test.py`, one sender and one receiver, 200 private messages per protocol. Time is measured from send until the receiver gets the message. Measured on localhost.

| Protocol | Average (ms) | Median (ms) | p95 (ms) | Max (ms) |
|---|---|---|---|---|
| A (JSON) | 13.63 | 13.72 | 16.06 | 18.36 |
| B (compact) | 14.26 | 14.85 | 16.26 | 17.45 |

**Explanation:**
- Both protocols deliver a message in about 14 ms, with almost the same spread.
- With one sender and one receiver, B's extra parsing cost is too small to notice, so the protocol choice does not affect latency here.

### Metric 3: Scalability

**Setup:** `load_test.py`, N clients online, one group message sent by one of them. Time is measured until every other client has received it. Measured on localhost.

| Clients (N) | A: all received (ms) | B: all received (ms) | Delivered |
|---|---|---|---|
| 10 | 9.3 | 13.4 | 9/9 |
| 50 | 38.1 | 677.4 | 49/49 |
| 100 | 251.2 | 7328.8 | 99/99 |

**Explanation:**
- Every message reached every client at every size, so no messages were lost.
- With 10 clients the two protocols perform the same.
- B slows down sharply as clients grow: 7.3 s vs 0.25 s at 100 clients.
- The reason is B's parser. It is hand-written Python that reads one character at a time, while A uses Python's C-based `json` module.
- In this test, that parsing cost is repeated for every client in the group, so it adds up quickly.
  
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
