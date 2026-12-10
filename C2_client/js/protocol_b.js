/* protocol_b.js - Protocol B (compact text) for the browser.
   Must stay identical to SC3_protocols/protocol_b.py (same format, same escaping).
   Example:  M|alice-1|alice|bob|hello|1700000000000   (instead of a JSON object) */

const ProtocolB = (() => {
  // type -> [one-letter code, field names in wire order]
  const FIELDS = {
    login: ["L", ["username", "password"]],
    message: ["M", ["id", "from", "to", "text", "timestamp"]],
    join_group: ["G", ["group"]],
    ack: ["A", ["id"]],
    delivered: ["D", ["id"]],
  };
  const CODES = {};
  for (const type in FIELDS) CODES[FIELDS[type][0]] = [type, FIELDS[type][1]];

  // \ -> \\   | -> \|   newline -> \n
  const esc = v => String(v).replace(/\\/g, "\\\\").replace(/\|/g, "\\|").replace(/\n/g, "\\n").replace(/\r/g, "\\r");
  const unesc = s => s.replace(/\\([\s\S])/g, (_, c) => (c === "n" ? "\n" : c === "r" ? "\r" : c));

  // Split on | that is not escaped.
  function split(line) {
    if (!line.includes("\\")) return line.split("|");     // fast path: nothing escaped
    const parts = [];
    let cur = "";
    for (let i = 0; i < line.length; i++) {
      if (line[i] === "\\" && i + 1 < line.length) { cur += line[i] + line[i + 1]; i++; }
      else if (line[i] === "|") { parts.push(cur); cur = ""; }
      else cur += line[i];
    }
    parts.push(cur);
    return parts.map(unesc);
  }

  function encode(msg) {
    const f = FIELDS[msg.type];
    if (!f) throw new Error("Protocol B cannot send type " + msg.type);
    return [f[0], ...f[1].map(n => esc(msg[n]))].join("|");
  }

  function decodeLine(line) {
    const p = split(line), code = p[0], v = p.slice(1);
    if (CODES[code]) {
      const [type, names] = CODES[code];
      if (v.length !== names.length) throw new Error(type + " needs " + names.length + " fields");
      const m = { type };
      names.forEach((n, i) => { m[n] = v[i]; });
      if (type === "message") {
        if (!/^-?\d+$/.test(m.timestamp)) throw new Error("Bad timestamp");
        m.timestamp = Number(m.timestamp);
      }
      return m;
    }
    if (code === "U" && v.length === 2) {
      const list = s => (s ? s.split(",") : []);
      return { type: "user_list", users: list(v[0]), registered: list(v[1]) };
    }
       if (code === "J" && v.length === 1)                    // saved group list from the server
      return { type: "group_list", groups: v[0] ? v[0].split(",") : [] };
    if (code === "E" && (v.length === 1 || v.length === 2)) {
      const m = { type: "error", reason: v[0] };
      if (v.length === 2) m.id = v[1];
      return m;
    }
    throw new Error("Unknown or malformed Protocol B message");
  }

  function decode(raw) {
    const lines = raw.split("\n");
    if (lines[0] === "H")                                  // history: one message per line
      return { type: "history", messages: lines.slice(1).filter(l => l).map(decodeLine) };
    if (lines.length !== 1) throw new Error("Unexpected newline");
    return decodeLine(lines[0]);
  }

  return { encode, decode };
})();
