/* ws_client.js - talks to Student 1's server over a WebSocket.
   Everything is sent as JSON. Message shapes must match docs/INTERFACES.md. */

// The server's address. Default: same laptop that served this page, port 8765.
// If Student 1 picks a different port, change it here (only place).
const WS_URL = "ws://" + (location.hostname || "localhost") + ":8765";

const Client = {
  ws: null,
  user: null,
  queue: [],               // messages waiting while we are offline
  onMessage: () => {},     // set by app.js
  onStatus: () => {},      // set by app.js

  connect(user) { this.user = user; this._open(); },

  _open() {
    this.ws = new WebSocket(WS_URL);
    this.ws.onopen = () => {
      this.onStatus(true);
      this.ws.send(JSON.stringify({ type: "login", username: this.user }));
      // Send everything that was typed while offline.
      this.queue.splice(0).forEach(m => this.ws.send(JSON.stringify(m)));
    };
    this.ws.onmessage = e => {
      try { this.onMessage(JSON.parse(e.data)); }
      catch (err) { console.error("Bad message from server", e.data); }
    };
    this.ws.onclose = () => {            // try again every 2 seconds
      this.onStatus(false);
      setTimeout(() => this._open(), 2000);
    };
  },

  send(obj) {
    if (this.ws && this.ws.readyState === WebSocket.OPEN) this.ws.send(JSON.stringify(obj));
    else this.queue.push(obj);
  },

  // Unique id so the server can drop duplicates (Student 3 may replace this).
  newId() { return this.user + "-" + Date.now() + "-" + Math.random().toString(36).slice(2, 8); }
};
