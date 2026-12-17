/* http_client.js - Protocol B: talks to the server over plain HTTP.
   Same functions as Client in ws_client.js, so app.js works unchanged. */

const HttpChat = {
  user: null,            
  token: null,           // the session token the server gives at login
  onMessage: () => {},   // app.js replaces this
  onStatus: () => {},    // app.js replaces this: "call me with true (online) / false (offline)"

  async connect(user, password) {
    this.user = user;
    const response = await fetch("/api/login", {           // HTTP POST to our server
      method: "POST",
      headers: { "Content-Type": "application/json" },     // tell the server the body is JSON
      body: JSON.stringify({ username: user, password: password })  // object -> JSON text
    });
    if (!response.ok) {                                    // 400 / 401: login failed
      this.onStatus(false);
      return;
    }
    const data = await response.json();                    // JSON text -> object: {token: "..."}
    this.token = data.token;                               // keep it for every later request
    this.onStatus(true);

    this.pollLoop();// start listening for messages
  },
  // Called by app.js for every message or ack it wants to send.
  async send(obj) {
    let url;
    if (obj.type === "message") url = "/api/send";       // a chat message
    else if (obj.type === "ack") url = "/api/ack";
    else if (["join_group", "create_group", "add_member"].includes(obj.type)) url = "/api/group";    //group actions
    else {
      console.warn("Protocol B does not support", obj.type);  // e.g. join_group: no URL yet
      return;
    }
    const response = await fetch(url, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "Authorization": "Bearer " + this.token            // proves who I am (your get_mailbox reads this)
      },
      body: JSON.stringify(obj)
    });
    const data = await response.json();                    // {type:"ack"...}, {type:"ok"} or {type:"error"...}
    if (obj.type === "message") {
      if (!response.ok) data.id = obj.id;                  // so the page knows WHICH message failed
      this.onMessage(data);                                // the page marks it Sent, or shows the error
    }
  },

  // Unique id for each message, same recipe as ws_client.js.
  newId() { return this.user + "-" + Date.now() + "-" + Math.random().toString(36).slice(2, 8); }, 
  
  
  // The heart of Protocol B in the browser: ask, wait, receive, ask again.
  async pollLoop() {
    while (this.token) {                                   // keep going while we are logged in
      try {
        const response = await fetch("/api/poll", {        // GET is the default, no method needed
          headers: { "Authorization": "Bearer " + this.token }
        });
        if (response.status === 401) {                     // token unknown (e.g. the server restarted)
          this.token = null;                               // stops the loop
          this.onStatus(false);
          return;
        }
        const data = await response.json();                // {type:"batch", messages:[...]}
        this.onStatus(true);
        for (const m of data.messages) this.onMessage(m);  // hand each one to the page
      } catch (err) {                                      // network down / server not reachable
        this.onStatus(false);
        await new Promise(r => setTimeout(r, 2000));       // wait 2 s before trying again
      }
    }
  },
};
// If "Protocol B" was chosen on the login page, replace the WebSocket functions of Client
// with our HTTP ones. app.js keeps calling Client.connect / Client.send and never knows.
if (PROTO === "b") {
  Object.assign(Client, HttpChat);
  Client._reconnectNow = () => {}; 
   //ws_client.js calls this when the network comes back:
   // it would open a WebSocket, which Protocol B doesn't use.
   // Our poll loop already retries by itself.(so recconect now does nothing)
}

