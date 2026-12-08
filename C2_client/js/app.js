/* app.js - starts everything and connects the buttons to the code. */

const me = sessionStorage.getItem("username");
if (!me) location.href = "index.html";          // not signed in -> back to login

UI.me = me;
document.getElementById("me").textContent = me;
Groups.join("General");

// What to do with each message type that arrives from the server.
Client.onMessage = m => {
  switch (m.type) {
    case "user_list":                       // who is online
      UI.users = m.users; UI.renderLists(); break;
    case "message":                         // a chat message
      UI.addMessage(m);
      if (m.from !== me) Client.send({ type: "ack", id: m.id, from: me });
      break;
    case "history":                         // old messages after reconnecting (Student 4)
      (m.messages || []).forEach(x => {
        UI.addMessage(x);
        if (x.from !== me) Client.send({ type: "ack", id: x.id, from: me });  // we have it now
      });
      break;
    case "ack":                             // server saved our message
      UI.markStatus(m.id, "sent"); break;
    case "delivered":                       // every recipient's phone has it
      UI.markStatus(m.id, "delivered"); break;
    case "error":
      alert(m.reason || "Something went wrong."); break;
  }
};
Client.onStatus = online => UI.setStatus(online);
Client.connect(me);

function sendMessage() {
  const input = document.getElementById("msg-input");
  const text = input.value.trim();
  if (!text || !UI.current) return;
  const msg = { type: "message", id: Client.newId(), from: me, to: UI.current, text, timestamp: Date.now() };
  UI.addMessage(msg);                       // show it right away
  Client.send(msg);
  input.value = "";
}

document.getElementById("send-btn").onclick = sendMessage;
document.getElementById("msg-input").onkeydown = e => { if (e.key === "Enter") sendMessage(); };
document.getElementById("back-btn").onclick = () => UI.showList();
document.getElementById("new-group-btn").onclick = () => { const k = Groups.create(); if (k) UI.open(k); };
UI.renderLists();

// ---- Emoji picker: the smiley button opens a panel, tapping an emoji adds it to the message ----
const EMOJIS = ["😀","😂","🤣","😊","😍","😘","😎","🤩","🥳","😉","🙂","😅","😢","😭","😡","😴",
                "🤔","🙄","😱","🤗","👍","👎","👏","🙌","🙏","💪","👋","🤝","❤️","💔","🔥","✨",
                "🎉","🎂","🎁","⭐","💯","✅","❌","⚡","☕","🍕","🎵","📚","💻","📱","🚀","🌟"];
const emojiPanel = document.getElementById("emoji-panel");
EMOJIS.forEach(e => {
  const b = document.createElement("button");
  b.type = "button"; b.textContent = e;
  b.onclick = () => {
    const input = document.getElementById("msg-input");
    input.value += e;
    input.focus();
  };
  emojiPanel.append(b);
});
document.getElementById("emoji-btn").onclick = () => { emojiPanel.hidden = !emojiPanel.hidden; };
