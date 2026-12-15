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
      UI.addMessage(m);

      if (m.from !== me) {
        Client.send({
          type: "ack",
          id: m.id,
          from: me
        });
      }
      break;

    case "history":
      (m.messages || []).forEach(x => {
        UI.addMessage(x);

        if (x.from !== me) {
          Client.send({
            type: "ack",
            id: x.id,
            from: me
          });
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
  msgInput.style.height =
    Math.min(msgInput.scrollHeight, 120) + "px";
};

document.getElementById("back-btn").onclick = () => UI.showList();

document.getElementById("new-group-btn").onclick = () => {
  const key = Groups.create();

  if (key) {
    UI.open(key);
  }
};
document.getElementById("join-group-btn").onclick = () => {
  const name = (prompt("Enter the name of the group you want to join:") || "").trim();

  if (!name) {
    return;
  }

  if (!/^[A-Za-z0-9_ ]{2,20}$/.test(name)) {
    alert("Group name must contain 2 to 20 letters, numbers, spaces or underscores.");
    return;
  }

  if (Groups.names.includes(name)) {
    alert("You are already a member of this group.");
    return;
  }

  Client.send({
    type: "join_group",
    group: name
  });
};
UI.renderLists();

// Emoji picker.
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
