
# Student 1 — Server and Network Management

## Start the server

From the main project folder, install the requirements:

```bash
python -m pip install -r requirements.txt
```

Then start the server:

```bash
python S1_server/server.py
```

The server starts:

- HTTP server on port 8000.
- WebSocket server on port 8765.

## QR code and links

When the server starts, it prints:

- The chat website link.
- The dashboard link.
- A QR code that opens the chat website.

The QR code is also available at:

```text
/qr.svg
```

Other endpoints:

- `/stats` — server metrics.
- `/info` — network addresses.

## Phone connection

Connect the laptop and phones to the same Wi-Fi network.

Scan the QR code using a phone camera or open the chat website address printed in the terminal.

## Stop the server

Press `Ctrl + C` in the terminal.
