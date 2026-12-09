/* ui.js - draws the screen. Keeps one chat log per person/group. */

const UI = {
  chats: {},        // chat key -> array of messages (the separate chat logs)
  seen: new Set(),  // message ids already shown (no duplicates)
  unread: {},       // chat key -> number of unread messages
  users: [],        // usernames online now
  registered: [],   // every registered username (online or not)
  current: null,    // chat key that is open
  me: null,

  chatKeyFor(m) {   // which log does this message belong to?
    if (Groups.isGroup(m.to)) return m.to;
    return m.from === this.me ? m.to : m.from;
  },

  addMessage(m) {
    if (m.id && this.seen.has(m.id)) return;     // already have it
    if (m.id) this.seen.add(m.id);
    const key = this.chatKeyFor(m);
    (this.chats[key] = this.chats[key] || []).push(m);
    if (key !== this.current && m.from !== this.me) this.unread[key] = (this.unread[key] || 0) + 1;
    this.renderLists();
    if (key === this.current) this.renderMessages();
  },

  markStatus(id, status) {  // "sent" = server saved it, "delivered" = recipients have it
    for (const key in this.chats)
      this.chats[key].forEach(m => {
        if (m.id === id && m.status !== "delivered") m.status = status;
      });
    this.renderMessages();
  },

  _item(key, text, ul, offline) {
    const li = document.createElement("li");
    if (key === this.current) li.className = "active";
    if (offline) li.classList.add("offline");
    const av = document.createElement("span");       // round avatar with the first letter
    av.className = "avatar"; av.textContent = Groups.isGroup(key) ? "👥" : text.charAt(0).toUpperCase();
    const nm = document.createElement("span");
    nm.className = "name"; nm.textContent = text;
    li.append(av, nm);
    if (this.unread[key]) {
      const b = document.createElement("span");
      b.className = "badge"; b.textContent = this.unread[key];
      li.append(b);
    }
    li.onclick = () => this.open(key);
    ul.append(li);
  },

  renderLists() {
    const g = document.getElementById("group-list");
    const u = document.getElementById("user-list");
    g.innerHTML = ""; u.innerHTML = "";
    Groups.names.forEach(n => this._item(Groups.key(n), n, g));
    // Everyone who ever registered, online people first. Offline people can still be messaged:
    // they get the message from their history when they log in.
    const people = (this.registered.length ? this.registered : this.users).filter(n => n !== this.me)
      .sort((a, b) => this.users.includes(b) - this.users.includes(a) || a.localeCompare(b));
    people.forEach(n => this._item(n, n, u, !this.users.includes(n)));
  },

  renderMessages() {
    const box = document.getElementById("messages");
    box.innerHTML = "";
    const log = this.chats[this.current] || [];
    if (!log.length) box.innerHTML = '<p class="empty">👋 No messages yet. Say hello.</p>';
    log.forEach(m => {
      const d = document.createElement("div");
      d.className = "msg" + (m.from === this.me ? " mine" : "");
      if (Groups.isGroup(this.current) && m.from !== this.me) {
        const w = document.createElement("span"); w.className = "who"; w.textContent = m.from; d.append(w);
      }
      d.append(document.createTextNode(m.text));   // text only, so nothing can inject HTML
      const meta = document.createElement("span"); meta.className = "meta";
      const t = new Date(m.timestamp).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
      meta.textContent = t + (m.from === this.me ? ({ sent: " Sent", delivered: " Delivered", failed: " Failed" }[m.status] || " Sending") : "");
      d.append(meta);
      box.append(d);
    });
    box.scrollTop = box.scrollHeight;
  },

  open(key) {
    this.current = key;
    this.unread[key] = 0;
    document.getElementById("chat-title").textContent = Groups.isGroup(key) ? Groups.label(key) : key;
    document.getElementById("msg-input").disabled = false;
    document.getElementById("send-btn").disabled = false;
    document.getElementById("emoji-btn").disabled = false;
    document.getElementById("app").className = "show-chat";
    if (Groups.isGroup(key)) Groups.join(Groups.label(key));
    this.renderLists(); this.renderMessages();
  },

  showList() { document.getElementById("app").className = "show-list"; },

  setStatus(online) {
    const s = document.getElementById("status");
    s.textContent = online ? "Online" : "Reconnecting";
    s.className = "status " + (online ? "on" : "off");
  }
};
