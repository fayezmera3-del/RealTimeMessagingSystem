	# SC3 - Communication Protocols (Student 3)

- `protocol_a.py` - Protocol A: JSON text, one object per WebSocket frame.
- `protocol_b.py` - Protocol B: our own compact text format (`M|id|from|to|text|timestamp`). Format and escaping rules are in the file header. The browser version is `C2_client/js/protocol_b.js` and must stay identical.
- `delivery.py` - reliable delivery: receivers ack, the server re-sends un-acked messages every 5 s, the sender gets `delivered`.
- `test_protocol_a.py`, `test_protocol_b.py` - round-trip tests (`python SC3_protocols/test_protocol_b.py`).
- `benchmark/compare.py` - frame size and encode/decode speed of A vs B (no server needed).
- `benchmark/load_test.py <ip>` - latency and scalability against a running server, for both protocols.

The server picks the protocol per connection from the URL: `ws://<ip>:8765/?proto=b` (anything else = A).
