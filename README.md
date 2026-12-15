
# Real-Time Client-Server Messaging System

A real-time messaging system. One laptop runs the server, and phones open the chat website through their browsers while connected to the same Wi-Fi network.

## Features

- One-to-one messaging.
- Group messaging.
- Separate chat history for each person and group.
- Protocol A (JSON) and Protocol B (compact text).
- User registration with passwords.
- SQLite database for users and messages.
- Message acknowledgements and resend support.
- Message history when a user reconnects.
- Live server dashboard.
- QR code for opening the chat website on a phone.

## Project folders

| Folder | Responsibility |
|---|---|
| `C2_client/` | HTML, CSS and JavaScript client |
| `S1_server/` | Python server and server metrics |
| `SC3_protocols/` | Protocol A, Protocol B and message delivery |
| `S4_database/` | SQLite database and repositories |
| `docs/` | Project interfaces and documentation |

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

It will print the chat website address, dashboard address, and a QR code in the terminal.

## Open the chat

On the laptop, open:

```text
http://localhost:8000/index.html
```

On a phone connected to the same Wi-Fi, scan the QR code printed in the terminal or open the chat address printed there.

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

## Important

Keep the terminal running while using the chat.

The laptop and phones must be connected to the same Wi-Fi network. If Windows Firewall asks whether Python can communicate on the network, allow access on your private network.

To stop the server, return to the terminal and press `Ctrl + C`.

The SQLite database is created automatically when the server starts.

