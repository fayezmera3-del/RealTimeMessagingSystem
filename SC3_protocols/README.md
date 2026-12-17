# SC3 - Communication Protocols (Student 3)

- `protocol_a.py` - Protocol A: JSON text, one object per WebSocket frame (port 8765).
- Protocol B: the same JSON messages over plain HTTP (port 8000), with long-polling. The routes are in `S1_server/server.py` (class `ClientFiles`), the browser side is `C2_client/js/http_client.js`:
  - `POST /api/login` `{"username","password"}` -> `{"token": "..."}` (401 if the login fails)
  - every other request sends `Authorization: Bearer <token>` (401 if missing or unknown)
  - `POST /api/send` - one chat message -> `{"type":"ack","id"}` (400 with a reason if rejected)
  - `GET /api/poll` - waits up to 25 s for new messages -> `{"type":"batch","messages":[...]}`
  - `POST /api/ack` `{"id"}` - "I received it", so the sender gets `delivered`
  - `POST /api/group` - `join_group`, `create_group` or `add_member`
  - Each HTTP user gets a mailbox (`HttpClient`) that Protocol A's code treats like a WebSocket, so both protocols share the same chat logic.
- `delivery.py` - reliable delivery: receivers ack, the server re-sends un-acked messages every 5 s, the sender gets `delivered`.
- `test_protocol_a.py` - round-trip tests (`python SC3_protocols/test_protocol_a.py`).
- `benchmark/http_vs_ws.py [ip]` - latency and bytes per message, Protocol A vs Protocol B, against a running server.

The login page chooses the protocol: Protocol A uses the WebSocket, Protocol B uses HTTP.
