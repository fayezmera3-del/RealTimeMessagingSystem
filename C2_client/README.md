# C2 - Client Interface (Student 2)

Mobile-friendly web client (HTML/CSS/JavaScript) that talks to the server over a WebSocket.

## Files
- index.html: login screen
- chat.html: chat page (people, groups, conversation)
- css/style.css: mobile-first layout
- js/ws_client.js: WebSocket connection, reconnect, offline queue
- js/group_chat.js: group chat interface
- js/ui.js: draws the screen, keeps one chat log per person or group, ignores duplicate message IDs
- Emoji picker: smiley button next to the message box (code in js/app.js)
- js/app.js: starts the app and handles each message type from the server

## How it works
- Messages are JSON: login, message, join_group, ack (sent); user_list, message, history, ack, error (received)
- Server address is set in js/ws_client.js (WS_URL)
- See docs/INTERFACES.md for the exact message format
