/* group_chat.js - group chat interface (needs Student 1's server to forward group messages). */

const Groups = {
  names: ["General"],                        // groups shown in the sidebar
  key(name) { return "group:" + name; },     // chat key, also used as the "to" field
  isGroup(key) { return key.startsWith("group:"); },
  label(key) { return key.replace("group:", ""); },

  join(name) {
    if (!this.names.includes(name)) this.names.push(name);
    Client.send({ type: "join_group", group: name });
  },

  // The server tells us every group we belong to (after login): show them all.
  setAll(list) { list.forEach(n => { if (!this.names.includes(n)) this.names.push(n); }); },

  // Asks for a name, joins the group, returns its chat key (or null).
  create() {
    const name = (prompt("Group name") || "").trim();
    if (!/^[A-Za-z0-9_ ]{2,20}$/.test(name)) return null;
    this.join(name);
    return this.key(name);
  }
};
