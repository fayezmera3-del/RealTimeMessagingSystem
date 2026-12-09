"""Protocol B: a compact custom text format (our own design, not JSON).

One WebSocket text frame = one message. The first field is a one-letter code,
fields are separated by "|". Inside a field we escape: \\ -> \\\\, | -> \\|, newline -> \\n.

    L|username|password          login
    M|id|from|to|text|timestamp  chat message
    G|group                      join_group
    A|id                         ack
    D|id                         delivered
    U|online,names|all,names     user_list (online users | all registered users)
    E|reason[|id]                error (id is optional)
    H                            history: first line, then one M|... line per message

Compared with JSON (Protocol A) there are no field names on the wire, so frames are smaller.
Same dict in, same dict out as Protocol A: see docs/INTERFACES.md.
"""

# type -> (one-letter code, field names in wire order)
_FIELDS = {
    "login": ("L", ["username", "password"]),
    "message": ("M", ["id", "from", "to", "text", "timestamp"]),
    "join_group": ("G", ["group"]),
    "ack": ("A", ["id"]),
    "delivered": ("D", ["id"]),
}
_CODES = {code: (kind, names) for kind, (code, names) in _FIELDS.items()}


def _esc(value) -> str:
    return (str(value).replace("\\", "\\\\").replace("|", "\\|")
            .replace("\n", "\\n").replace("\r", "\\r"))


def _unesc(text: str) -> str:
    out, i = [], 0
    while i < len(text):
        if text[i] == "\\" and i + 1 < len(text):
            out.append({"n": "\n", "r": "\r"}.get(text[i + 1], text[i + 1]))
            i += 2
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def _split(line: str) -> list:
    """Split on | that is not escaped, then unescape each field."""
    if "\\" not in line:          # fast path: nothing is escaped, a plain split is enough
        return line.split("|")
    parts, cur, i = [], [], 0
    while i < len(line):
        if line[i] == "\\" and i + 1 < len(line):
            cur.append(line[i:i + 2])
            i += 2
        elif line[i] == "|":
            parts.append("".join(cur))
            cur = []
            i += 1
        else:
            cur.append(line[i])
            i += 1
    parts.append("".join(cur))
    return [_unesc(p) for p in parts]


def _need(msg: dict, key: str):
    if key not in msg:
        raise ValueError(f"Missing {key}")
    return msg[key]


def _line(msg: dict) -> str:
    kind = msg.get("type")
    if kind in _FIELDS:
        code, names = _FIELDS[kind]
        return "|".join([code] + [_esc(_need(msg, n)) for n in names])
    if kind == "user_list":
        users = ",".join(_need(msg, "users"))
        everyone = ",".join(msg.get("registered", _need(msg, "users")))
        return f"U|{_esc(users)}|{_esc(everyone)}"
    if kind == "error":
        extra = f"|{_esc(msg['id'])}" if msg.get("id") else ""
        return f"E|{_esc(_need(msg, 'reason'))}{extra}"
    raise ValueError(f"Unknown message type {kind!r}")


def encode(msg: dict) -> str:
    """Turn a message dict into the text that goes on the wire."""
    if not isinstance(msg, dict):
        raise ValueError("A message must be a dict")
    if msg.get("type") == "history":
        return "\n".join(["H"] + [_line(dict(m, type="message")) for m in _need(msg, "messages")])
    return _line(msg)


def _decode_line(line: str) -> dict:
    parts = _split(line)
    code, values = parts[0], parts[1:]
    if code in _CODES:
        kind, names = _CODES[code]
        if len(values) != len(names):
            raise ValueError(f"{kind} needs {len(names)} fields")
        msg = dict(zip(names, values), type=kind)
        if kind == "message":
            msg["timestamp"] = int(msg["timestamp"])  # bad number -> ValueError
        return msg
    if code == "U" and len(values) == 2:
        split = lambda s: s.split(",") if s else []
        return {"type": "user_list", "users": split(values[0]), "registered": split(values[1])}
    if code == "E" and len(values) in (1, 2):
        msg = {"type": "error", "reason": values[0]}
        if len(values) == 2:
            msg["id"] = values[1]
        return msg
    raise ValueError("Unknown or malformed Protocol B message")


def decode(raw) -> dict:
    """Turn text from the wire back into a message dict. Raises ValueError if invalid."""
    if isinstance(raw, bytes):
        raw = raw.decode("utf-8")
    lines = raw.split("\n")
    if lines[0] == "H":
        return {"type": "history", "messages": [_decode_line(l) for l in lines[1:] if l]}
    if len(lines) != 1:
        raise ValueError("Unexpected newline in Protocol B message")
    return _decode_line(lines[0])
