/* ws_client.js - talks to Student 1's server over a WebSocket.
   Everything is sent as JSON. Message shapes must match docs/INTERFACES.md. */

// The server's address. Default: same laptop that served this page, port 8765.
// If Student 1 picks a different port, change it here (only place).
const WS_URL = "ws://" + (location.hostname || "localhost") + ":8765";

const Client = {
  ws: null,
  user: null,
  queue: [],               // joins and acks waiting while we are offline
  unacked: new Map(),      // id -> chat message the server has not acked yet
  onMessage: () => {},     // set by app.js
  onStatus: () => {},      // set by app.js

  connect(user) { this.user = user; this._open(); },

  _open() {
    this.ws = new WebSocket(WS_URL);
    this.ws.onopen = () => {
      this.onStatus(true);
      this.ws.send(JSON.stringify({ type: "login", username: this.user }));
      // Send what waited while offline, then every chat message the server
      // never acked (it may have been lost when the connection dropped).
      // The server drops IDs it already has, so a resend is never a duplicate.
      this.queue.splice(0).forEach(m => this.ws.send(JSON.stringify(m)));
      this.unacked.forEach(m => this.ws.send(JSON.stringify(m)));
    };
    this.ws.onmessage = e => {
      try {
        const m = JSON.parse(e.data);
        if (m.type === "ack") this.unacked.delete(m.id);   // server saved it
        this.onMessage(m);
      }
      catch (err) { console.error("Bad message from server", e.data); }
    };
    this.ws.onclose = () => {            // try again every 2 seconds
      this.onStatus(false);
      setTimeout(() => this._open(), 2000);
    };
  },

  send(obj) {
    if (obj.type === "message") this.unacked.set(obj.id, obj);  // keep until acked
    if (this.ws && this.ws.readyState === WebSocket.OPEN) this.ws.send(JSON.stringify(obj));
    else if (obj.type !== "message") this.queue.push(obj);      // messages resend from unacked
  },

  // Unique id so the server can drop duplicates (Student 3 may replace this).
  newId() { return this.user + "-" + Date.now() + "-" + Math.random().toString(36).slice(2, 8); }
};
