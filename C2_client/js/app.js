/* app.js - starts everything and connects the buttons to the code. */

const me = sessionStorage.getItem("username");
const password = sessionStorage.getItem("password");

if (!me || !password) {
  location.href = "index.html";
}

UI.me = me;
document.getElementById("me").textContent = me;

Groups.join("General");

let loginRefused = false;

Client.onMessage = m => {
  if (loginRefused) return;

  switch (m.type) {
    case "user_list":
      UI.users = m.users;
      UI.registered = m.registered || m.users;
      UI.renderLists();
      break;

    case "group_list":
      Groups.setAll(m.groups || []);
      UI.renderLists();
      break;

    case "message":
      if (m.from === me) m.status = "sent";   // already saved by the server
      UI.addMessage(m);

      if (m.from !== me) {
        Client.send({ type: "ack", id: m.id, from: me });
      }
      break;

    case "history":
      (m.messages || []).forEach(x => {
        if (x.from === me) x.status = "sent";   // already saved by the server
        UI.addMessage(x);

        if (x.from !== me) {
          Client.send({ type: "ack", id: x.id, from: me });
        }
      });
      break;

    case "ack":
      UI.markStatus(m.id, "sent");
      break;

    case "delivered":
      UI.markStatus(m.id, "delivered");
      break;

    case "error":
      if (m.reason === "Wrong password") {
        loginRefused = true;

        if (Client.ws) {
          Client.ws.onclose = null;
          Client.ws.close();
        }

        sessionStorage.clear();
        alert("Wrong password for this username.");
        location.href = "index.html";
        break;
      }

      if (m.id) {
        UI.markStatus(m.id, "failed");
      }

      alert(m.reason || "Something went wrong.");
      break;
  }
};

Client.onStatus = online => UI.setStatus(online);

Client.connect(me, password);

// Show messages that were still waiting when the page was refreshed.
Client.unacked.forEach(m => UI.addMessage({ ...m }));

// ---------------- SEND MESSAGE ----------------

function sendMessage() {
  const input = document.getElementById("msg-input");
  const text = input.value;

  if (!text.trim() || !UI.current) {
    return;
  }

  const msg = {
    type: "message",
    id: Client.newId(),
    from: me,
    to: UI.current,
    text,
    timestamp: Date.now()
  };

  UI.addMessage(msg);
  Client.send(msg);

  input.value = "";
  input.style.height = "auto";
}

document.getElementById("send-btn").onclick = sendMessage;

const msgInput = document.getElementById("msg-input");
const touchScreen = window.matchMedia("(pointer: coarse)").matches;

// On a computer: Enter sends; Shift+Enter adds a new line.
// On a phone: use the Send button.
msgInput.onkeydown = e => {
  if (e.key === "Enter" && !e.shiftKey && !touchScreen) {
    e.preventDefault();
    sendMessage();
  }
};

msgInput.oninput = () => {
  msgInput.style.height = "auto";
  msgInput.style.height = Math.min(msgInput.scrollHeight, 120) + "px";
};

// ---------------- NAVIGATION ----------------

document.getElementById("back-btn").onclick = () => UI.showList();

document.getElementById("new-group-btn").onclick = () => {
  const key = Groups.create();

  if (key) {
    UI.open(key);
  }
};

// ---------------- ADD MEMBER ----------------

const addMemberButton = document.getElementById("add-member-btn");

if (addMemberButton) {
  addMemberButton.onclick = () => {
    // The user must open a group first.
    if (!UI.current || !Groups.isGroup(UI.current)) {
      alert("Please open a group first.");
      return;
    }

    const groupName = Groups.label(UI.current);

    // Get registered users except the current user.
    const registered = UI.registered.filter(user => user !== me);

    if (registered.length === 0) {
      alert("No other registered users are available.");
      return;
    }

    // Ask the creator which registered user to add.
    const answer = prompt(
      "Group: " + groupName +
      "\n\nRegistered users:\n\n" +
      registered.join("\n") +
      "\n\nEnter the username you want to add:"
    );

    if (answer === null) {
      return;
    }

    const newMember = answer.trim();

    if (!newMember) {
      alert("Please enter a username.");
      return;
    }

    if (!registered.includes(newMember)) {
      alert("This username is not registered: " + newMember);
      return;
    }

    // Ask the server to add the selected member.
    Client.send({ type: "add_member", group: groupName, username: newMember });
  };
} else {
  console.error("Add Member button was not found in chat.html");
}

UI.renderLists();

// ---------------- EMOJI PICKER ----------------

const EMOJIS = [
  "😀", "😂", "🤣", "😊", "😍", "😘", "😎", "🤩",
  "🥳", "😉", "🙂", "😅", "😢", "😭", "😡", "😴",
  "🤔", "🙄", "😱", "🤗", "👍", "👎", "👏", "🙌",
  "🙏", "💪", "👋", "🤝", "❤️", "💔", "🔥", "✨",
  "🎉", "🎂", "🎁", "⭐", "💯", "✅", "❌", "⚡",
  "☕", "🍕", "🎵", "📚", "💻", "📱", "🚀", "🌟"
];

const emojiPanel = document.getElementById("emoji-panel");

EMOJIS.forEach(emoji => {
  const button = document.createElement("button");

  button.type = "button";
  button.textContent = emoji;

  button.onclick = () => {
    const input = document.getElementById("msg-input");
    input.value += emoji;
    input.focus();
  };

  emojiPanel.append(button);
});

document.getElementById("emoji-btn").onclick = () => {
  emojiPanel.hidden = !emojiPanel.hidden;
};
