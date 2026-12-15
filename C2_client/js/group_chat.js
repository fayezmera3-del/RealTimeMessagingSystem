/* group_chat.js - group creation and membership. */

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

  // The server sends the groups that belong to the logged-in user.
  setAll(list) {
    this.names = [...new Set(list)];
  },

  create() {
    // Ask for the group name.
    const name = (prompt("Enter the group name:") || "").trim();

    if (!name) {
      return null;
    }

    if (!/^[A-Za-z0-9_ ]{2,20}$/.test(name)) {
      alert(
        "Group name must contain 2 to 20 letters, numbers, spaces or underscores."
      );
      return null;
    }

    if (this.names.includes(name)) {
      alert("You already have a group with this name.");
      return null;
    }

    // Get registered users from the server's user list.
    const registered = UI.registered.filter(user => user !== UI.me);

    if (registered.length === 0) {
      alert("There are no other registered users to add yet.");
      return null;
    }

    // Ask which users should be added.
    const answer = prompt(
      "Registered users:\n\n" +
      registered.join("\n") +
      "\n\nEnter the usernames you want to add, separated by commas.\n" +
      "Leave this empty to create a group with only yourself."
    );

    if (answer === null) {
      return null;
    }

    const selected = answer
      .split(",")
      .map(user => user.trim())
      .filter(user => user !== "");

    // Check that every selected username is registered.
    for (const user of selected) {
      if (!registered.includes(user)) {
        alert("This username is not registered: " + user);
        return null;
      }
    }

    // Remove duplicate usernames.
    const members = [...new Set(selected)];

    // The server automatically adds the creator.
    Client.send({
      type: "create_group",
      group: name,
      members: members
    });

    return this.key(name);
  }
};
