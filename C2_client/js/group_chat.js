/* group_chat.js - group chat interface. */

const Groups = {
  names: ["General"],

  key(name) {
    return "group:" + name;
  },

  isGroup(key) {
    return key.startsWith("group:");
  },

  label(key) {
    return key.replace("group:", "");
  },

  join(name) {
    if (!this.names.includes(name)) {
      this.names.push(name);
    }

    Client.send({
      type: "join_group",
      group: name
    });
  },

  // Restore the groups saved by the server.
  setAll(list) {
    list.forEach(name => {
      if (!this.names.includes(name)) {
        this.names.push(name);
      }
    });
  },

  create() {
    const name = (prompt("Group name") || "").trim();

    if (!/^[A-Za-z0-9_ ]{2,20}$/.test(name)) {
      alert("Group name must contain 2 to 20 letters, numbers, spaces or underscores.");
      return null;
    }

    this.join(name);
    return this.key(name);
  }
};
