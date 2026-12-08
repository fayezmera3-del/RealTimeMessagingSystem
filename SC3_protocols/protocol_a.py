"""Protocol A: chat messages as JSON text over a WebSocket.

One WebSocket text frame carries exactly one message: a JSON object with a
"type" field. The fields for each type are listed in docs/INTERFACES.md.
"""
import json


def encode(msg: dict) -> str:
    """Turn a message dict into the text that goes on the wire."""
    if not isinstance(msg, dict) or not isinstance(msg.get("type"), str):
        raise ValueError("A message must be a dict with a 'type'")
    # ensure_ascii=False keeps Arabic as real UTF-8 characters instead of
    # \uXXXX escapes, so frames are smaller. JSON still escapes the
    # characters that would break it: " \ and control characters like newline.
    # separators=(",", ":") drops the spaces json adds by default.
    return json.dumps(msg, ensure_ascii=False, separators=(",", ":"))


def decode(raw: str) -> dict:
    """Turn text received from the wire back into a message dict.

    Raises ValueError for anything that is not a valid Protocol A message,
    so the server can answer with an "error" message instead of crashing.
    """
    if isinstance(raw, bytes):
        raw = raw.decode("utf-8")  # a bad byte raises UnicodeDecodeError, a ValueError
    msg = json.loads(raw)  # bad JSON raises JSONDecodeError, also a ValueError
    if not isinstance(msg, dict):
        raise ValueError("Expected a message object")
    if not isinstance(msg.get("type"), str):
        raise ValueError("Missing message type")
    return msg
