/* protocol_b.js - Protocol B (compact text) for the browser.
   Must stay identical to SC3_protocols/protocol_b.py. */

const ProtocolB = (() => {
  const FIELDS = {
    login: ["L", ["username", "password"]],
    message: ["M", ["id", "from", "to", "text", "timestamp"]],
    join_group: ["G", ["group"]],
    ack: ["A", ["id"]],
    delivered: ["D", ["id"]],
  };

  const CODES = {};

  for (const type in FIELDS) {
    CODES[FIELDS[type][0]] = [type, FIELDS[type][1]];
  }

  const esc = value =>
    String(value)
      .replace(/\\/g, "\\\\")
      .replace(/\|/g, "\\|")
      .replace(/\n/g, "\\n")
      .replace(/\r/g, "\\r");

  const unesc = value =>
    value.replace(/\\([\s\S])/g, (_, c) =>
      c === "n" ? "\n" : c === "r" ? "\r" : c
    );

  function split(line) {
    if (!line.includes("\\")) {
      return line.split("|");
    }

    const parts = [];
    let current = "";

    for (let i = 0; i < line.length; i++) {
      if (line[i] === "\\" && i + 1 < line.length) {
        current += line[i] + line[i + 1];
        i++;
      } else if (line[i] === "|") {
        parts.push(current);
        current = "";
      } else {
        current += line[i];
      }
    }

    parts.push(current);
    return parts.map(unesc);
  }

  function encode(msg) {
    // Create group: C|group name|member1,member2
    if (msg.type === "create_group") {
      if (!Array.isArray(msg.members)) {
        throw new Error("Group members must be an array");
      }

      return [
        "C",
        esc(msg.group),
        esc(msg.members.join(","))
      ].join("|");
    }

    const fields = FIELDS[msg.type];

    if (!fields) {
      throw new Error("Protocol B cannot send type " + msg.type);
    }

    return [
      fields[0],
      ...fields[1].map(name => esc(msg[name]))
    ].join("|");
  }

  function decodeLine(line) {
    const parts = split(line);
    const code = parts[0];
    const values = parts.slice(1);

    if (CODES[code]) {
      const [type, names] = CODES[code];

      if (values.length !== names.length) {
        throw new Error(type + " needs " + names.length + " fields");
      }

      const message = { type };

      names.forEach((name, index) => {
        message[name] = values[index];
      });

      if (type === "message") {
        if (!/^-?\d+$/.test(message.timestamp)) {
          throw new Error("Bad timestamp");
        }

        message.timestamp = Number(message.timestamp);
      }

      return message;
    }

    // Create group request.
    if (code === "C" && values.length === 2) {
      return {
        type: "create_group",
        group: values[0],
        members: values[1] ? values[1].split(",") : []
      };
    }

    if (code === "U" && values.length === 2) {
      const list = value => value ? value.split(",") : [];

      return {
        type: "user_list",
        users: list(values[0]),
        registered: list(values[1])
      };
    }

    if (code === "J" && values.length === 1) {
      return {
        type: "group_list",
        groups: values[0] ? values[0].split(",") : []
      };
    }

    if (code === "E" && (values.length === 1 || values.length === 2)) {
      const message = {
        type: "error",
        reason: values[0]
      };

      if (values.length === 2) {
        message.id = values[1];
      }

      return message;
    }

    throw new Error("Unknown or malformed Protocol B message");
  }

  function decode(raw) {
    const lines = raw.split("\n");

    if (lines[0] === "H") {
      return {
        type: "history",
        messages: lines.slice(1).filter(line => line).map(decodeLine)
      };
    }

    if (lines.length !== 1) {
      throw new Error("Unexpected newline");
    }

    return decodeLine(lines[0]);
  }

  return { encode, decode };
})();
