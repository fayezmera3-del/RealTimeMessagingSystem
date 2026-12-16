/* login.js - handles the login page */

document.getElementById("login-form").addEventListener("submit", function (e) {
    e.preventDefault();

    const username = document.getElementById("username").value.trim();
    const password = document.getElementById("password").value;
    const protocol = document.getElementById("protocol").value;
    const error = document.getElementById("error");

    if (!username || !password) {
        error.textContent = "Please enter your username and password.";
        return;
    }

    // Same rules as the server, so a bad login never reaches the chat page.
    if (!/^[A-Za-z0-9_]{2,20}$/.test(username) || password.length < 4 || password.length > 64) {
        error.textContent = "Username: 2-20 letters, numbers or _. Password: 4-64 characters.";
        return;
    }

    sessionStorage.setItem("username", username);
    sessionStorage.setItem("password", password);
    sessionStorage.setItem("proto", protocol);

    window.location.href = "chat.html";
});
