/* app.js - starts everything and connects the buttons to the code. */

const me = sessionStorage.getItem("username");
const password = sessionStorage.getItem("password");
if (!me || !password) location.href = "index.html";   // not signed in -> back to login

UI.me = me;
document.getElementById("me").textContent = me;
Groups.join("General");

// What to do with each message type that arrives from the server.
let loginRefused = false;
Client.onMessage = m => {
  if (loginRefused) return;                 // we are leaving this page, ignore anything else
  switch (m.type) {
    case "user_list":                       // who is online
      UI.users = m.users; UI.registered = m.registered || m.users; UI.renderLists(); break;
    case "group_list":                      // every group we belong to (saved on the server)
      Groups.setAll(m.groups || []); UI.renderLists(); break;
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
      if (m.reason === "Wrong password") {  // login refused: go back to the login page
        loginRefused = true;
        Client.ws.onclose = null; Client.ws.close();   // do not reconnect with the wrong password
        sessionStorage.clear();
        alert("Wrong password for this username.");
        location.href = "index.html";
        break;
      }
      if (m.id) UI.markStatus(m.id, "failed");   // the server refused that message
      alert(m.reason || "Something went wrong."); break;
  }
};
Client.onStatus = online => UI.setStatus(online);
Client.connect(me, password);

function sendMessage() {
  const input = document.getElementById("msg-input");
  const text = input.value;                 // sent exactly as typed (spaces and new lines kept)
  if (!text.trim() || !UI.current) return;
  const msg = { type: "message", id: Client.newId(), from: me, to: UI.current, text, timestamp: Date.now() };
  UI.addMessage(msg);                       // show it right away
  Client.send(msg);
  input.value = ""; input.style.height = "auto";
}

document.getElementById("send-btn").onclick = sendMessage;
const msgInput = document.getElementById("msg-input");
const touchScreen = window.matchMedia("(pointer: coarse)").matches;
// Computer: Enter sends, Shift+Enter adds a new line. Phone: Enter adds a new line, use the Send button.
msgInput.onkeydown = e => { if (e.key === "Enter" && !e.shiftKey && !touchScreen) { e.preventDefault(); sendMessage(); } };
msgInput.oninput = () => { msgInput.style.height = "auto"; msgInput.style.height = Math.min(msgInput.scrollHeight, 120) + "px"; };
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
