
# C2 — Client Interface (Student 2)

Mobile-friendly web client built with HTML, CSS and JavaScript.

## Files

- `index.html` — login screen.
- `chat.html` — chat page.
- `css/style.css` — page styling.
- `js/ws_client.js` — WebSocket connection and reconnection.
- `js/group_chat.js` — group chat functions.
- `js/http_client.js` — Protocol B: the same chat over HTTP (login, send, long-poll, ack).
- `js/ui.js` — displays users, groups and messages.
- `js/app.js` — starts the application and handles server messages.
- `metrics.html` — server dashboard with metrics and QR code.

## How it works

- The user chooses Protocol A or Protocol B on the login page.
- Protocol A: the browser connects to the Python server using WebSocket.
- Protocol B: the browser uses HTTP requests and long-polling instead.
- The client sends login, message, group and acknowledgement messages.
- The client receives messages, history, user lists, group lists and errors.
- The client reconnects when the connection is interrupted.

See `../docs/INTERFACES.md` for the message formats.
