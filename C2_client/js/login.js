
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

    sessionStorage.setItem("username", username);
    sessionStorage.setItem("password", password);
    sessionStorage.setItem("proto", protocol);

    window.location.href = "chat.html";
});
