
r"""Protocol B: compact pipe-separated text messages.

Each WebSocket text frame contains one message.

Escaping:
    \\  -> backslash
    \|  -> pipe
    \n  -> newline
    \r  -> carriage return
"""

_FIELDS = {
    "login": ("L", ["username", "password"]),
    "message": ("M", ["id", "from", "to", "text", "timestamp"]),
    "join_group": ("G", ["group"]),
    "add_member": ("N", ["group", "username"]),
    "ack": ("A", ["id"]),
    "delivered": ("D", ["id"]),
}

_CODES = {
    code: (kind, fields)
    for kind, (code, fields) in _FIELDS.items()
}


def _escape(value):
    return (
        str(value)
        .replace("\\", "\\\\")
        .replace("|", "\\|")
        .replace("\n", "\\n")
        .replace("\r", "\\r")
    )


def _unescape(value):
    result = []
    index = 0

    while index < len(value):
        if value[index] == "\\" and index + 1 < len(value):
            next_char = value[index + 1]

            result.append(
                {"n": "\n", "r": "\r"}.get(next_char, next_char)
            )

            index += 2
        else:
            result.append(value[index])
            index += 1

    return "".join(result)


def _split(line):
    """Split at unescaped pipes."""
    if "\\" not in line:
        return line.split("|")

    parts = []
    current = []
    index = 0
    while index < len(line):
        char = line[index]

        if char == "\\" and index + 1 < len(line):
            current.append(line[index:index + 2])
            index += 2

        elif char == "|":
            parts.append("".join(current))
            current = []
            index += 1

        else:
            current.append(char)
            index += 1

    parts.append("".join(current))

    return [_unescape(part) for part in parts]


def _required(message, key):
    if key not in message:
        raise ValueError(f"Missing {key}")

    return message[key]


def _encode_line(message):
    kind = message.get("type")

    if kind == "create_group":
        group = _required(message, "group")
        members = _required(message, "members")

        if not isinstance(members, list):
            raise ValueError("Group members must be a list")

        return (
            "C|"
            + _escape(group)
            + "|"
            + _escape(",".join(members))
        )

    if kind in _FIELDS:
        code, names = _FIELDS[kind]

        return "|".join(
            [code] + [
                _escape(_required(message, name))
                for name in names
            ]
        )

    if kind == "user_list":
        users = _required(message, "users")
        registered = message.get("registered", users)

        if not isinstance(users, list) or not isinstance(registered, list):
            raise ValueError("User lists must be arrays")

        return (
            "U|"
            + _escape(",".join(users))
            + "|"
            + _escape(",".join(registered))
        )

    if kind == "group_list":
        groups = _required(message, "groups")

        if not isinstance(groups, list):
            raise ValueError("Groups must be an array")

        return "J|" + _escape(",".join(groups))

    if kind == "error":
        reason = _escape(_required(message, "reason"))

        extra_id = (
            "|" + _escape(message["id"])
            if message.get("id")
            else ""
        )

        return "E|" + reason + extra_id

    raise ValueError(f"Unknown message type {kind!r}")


def encode(message):
    """Encode a dictionary into Protocol B text."""
    if not isinstance(message, dict):
        raise ValueError("A message must be a dictionary")

    if message.get("type") == "history":
        messages = _required(message, "messages")

        if not isinstance(messages, list):
            raise ValueError("History messages must be a list")

        lines = ["H"]

        for item in messages:
            if not isinstance(item, dict):
                raise ValueError("Each history item must be a message")

            item = dict(item)
            item["type"] = "message"

            lines.append(_encode_line(item))

        return "\n".join(lines)

    return _encode_line(message)


def _decode_line(line):
    parts = _split(line)

    code = parts[0]
    values = parts[1:]

    if code in _CODES:
        kind, names = _CODES[code]

        if len(values) != len(names):
            raise ValueError(f"{kind} needs {len(names)} fields")

        message = dict(zip(names, values))
        message["type"] = kind

        if kind == "message":
            try:
                message["timestamp"] = int(message["timestamp"])
            except (TypeError, ValueError) as exc:
                raise ValueError("Invalid message timestamp") from exc

        return message

    if code == "C" and len(values) == 2:
        return {
            "type": "create_group",
            "group": values[0],
            "members": values[1].split(",") if values[1] else [],
        }

    if code == "U" and len(values) == 2:
        return {
            "type": "user_list",
            "users": values[0].split(",") if values[0] else [],
            "registered": values[1].split(",") if values[1] else [],
        }

    if code == "J" and len(values) == 1:
        return {
            "type": "group_list",
            "groups": values[0].split(",") if values[0] else [],
        }

    if code == "E" and len(values) in (1, 2):
        message = {
            "type": "error",
            "reason": values[0],
        }

        if len(values) == 2:
            message["id"] = values[1]

        return message

    raise ValueError("Unknown or malformed Protocol B message")


def decode(raw):
    """Decode Protocol B text into a dictionary."""
    if isinstance(raw, bytes):
        try:
            raw = raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValueError("Protocol B data must be UTF-8") from exc

    if not isinstance(raw, str) or not raw:
        raise ValueError("Protocol B message must be non-empty text")

    lines = raw.split("\n")

    if lines[0] == "H":
        messages = []

        for line in lines[1:]:
            if line:
                item = _decode_line(line)

                if item.get("type") != "message":
                    raise ValueError("History can contain only messages")

                messages.append(item)

        return {
            "type": "history",
            "messages": messages,
        }

    if len(lines) != 1:
        raise ValueError("Unexpected newline in Protocol B message")

    return _decode_line(lines[0])
