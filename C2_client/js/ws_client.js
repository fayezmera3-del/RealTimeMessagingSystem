/* ws_client.js - talks to Student 1's server over a WebSocket.
   Everything is sent as JSON (Protocol A). Message shapes must match docs/INTERFACES.md. */

// The server's address. Default: same laptop that served this page, port 8765.
// If Student 1 picks a different port, change it here (only place).
// The login page stores which protocol to use: "a" = JSON over WebSocket (this file),
// "b" = JSON over HTTP with long-polling (http_client.js replaces Client's functions).
const PROTO = sessionStorage.getItem("proto") === "b" ? "b" : "a";
const CODEC = { encode: JSON.stringify, decode: JSON.parse };   // Protocol A: JSON frames
const WS_URL = "ws://" + (location.hostname || "localhost") + ":8765/";

const Client = {
  ws: null,
  user: null,
  password: null,
  queue: [],               // joins and acks waiting while we are offline
  unacked: new Map(),      // id -> chat message the server has not acked yet
  onMessage: () => {},     // set by app.js
  onStatus: () => {},      // set by app.js

  connect(user, password) {
    this.user = user;
    this.password = password;
    // Bring back messages that were not saved by the server before a page refresh.
    this.unacked = new Map(JSON.parse(sessionStorage.getItem("unacked:" + user) || "[]"));
    this._open();
  },

  // Keep the unacked messages, so a page refresh does not lose them.
  save() {
    sessionStorage.setItem("unacked:" + this.user, JSON.stringify([...this.unacked]));
  },

  _open() {
    clearTimeout(this.timer);
    const ws = this.ws = new WebSocket(WS_URL);
    ws.onopen = () => {
      this.onStatus(true);
      ws.send(CODEC.encode({ type: "login", username: this.user, password: this.password }));
      // Send what waited while offline, then every chat message the server
      // never acked (it may have been lost when the connection dropped).
      // The server drops IDs it already has, so a resend is never a duplicate.
      this.queue.splice(0).forEach(m => ws.send(CODEC.encode(m)));
      this.unacked.forEach(m => ws.send(CODEC.encode(m)));
    };
    ws.onmessage = e => {
      try {
        const m = CODEC.decode(e.data);
        if (m.type === "ack") {                 // server saved it
          this.unacked.delete(m.id);
          this.save();
        }
        if (m.type === "error" && m.id) {       // server refused it: stop retrying
          this.unacked.delete(m.id);
          this.save();
        }
        this.onMessage(m);
      }
      catch (err) { console.error("Bad message from server", e.data); }
    };
    ws.onclose = () => {
      if (ws !== this.ws) return;        // an old socket we already replaced
      this.onStatus(false);
      this.timer = setTimeout(() => this._open(), 2000);   // try again every 2 seconds
    };
  },

  // The network came back (or the screen woke up): throw away the old, maybe frozen,
  // connection and open a new one right away, so the missed messages arrive by themselves.
  _reconnectNow() {
    const old = this.ws;
    if (old) { old.onclose = null; old.onmessage = null; try { old.close(); } catch (e) {} }
    this._open();
  },

  send(obj) {
    if (obj.type === "message") {
      this.unacked.set(obj.id, obj);  // keep until acked
      this.save();
    }
    if (this.ws && this.ws.readyState === WebSocket.OPEN) this.ws.send(CODEC.encode(obj));
    else if (obj.type !== "message") this.queue.push(obj);      // messages resend from unacked
  },

  // Unique id so the server can drop duplicates (Student 3 may replace this).
  newId() { return this.user + "-" + Date.now() + "-" + Math.random().toString(36).slice(2, 8); }
};

// Phone goes into / out of airplane mode, or the user comes back to the page.
window.addEventListener("offline", () => Client.onStatus(false));
window.addEventListener("online", () => { if (Client.user) Client._reconnectNow(); });
document.addEventListener("visibilitychange", () => {
  if (!document.hidden && Client.user && (!Client.ws || Client.ws.readyState !== WebSocket.OPEN)) Client._reconnectNow();
});
