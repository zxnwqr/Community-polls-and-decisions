import { apiRequest, isLoggedIn, setToken } from "./api.js";
import { getQueryParam, initNav, initPasswordToggles, setFieldError, setStatus } from "./ui.js";

// Only allow redirects to our own pages (prevents open redirects via ?next=)
function safeNext() {
  const next = getQueryParam("next");
  return next && /^[a-z-]+\.html(\?[\w=&%-]*)?$/.test(next) ? next : "index.html";
}

const form = document.getElementById("login-form");
const status = document.getElementById("status");
const username = document.getElementById("username");
const password = document.getElementById("password");

initNav();
initPasswordToggles();

if (getQueryParam("loggedout")) setStatus(status, "You have been logged out.", "success");
else if (getQueryParam("registered")) setStatus(status, "Account created. You can log in now.", "success");
else if (getQueryParam("next")) setStatus(status, "Please log in to continue.", "info");

if (isLoggedIn() && !getQueryParam("next")) {
  setStatus(status, "You are already logged in.", "info");
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const missing = [username, password].filter((input) => !input.value.trim());
  [username, password].forEach((input) => setFieldError(input, missing.includes(input)));
  if (missing.length) {
    setStatus(status, "Please enter your username and password.", "error");
    missing[0].focus();
    return;
  }

  const button = form.querySelector("button[type=submit]");
  button.disabled = true;
  setStatus(status, "Logging in…", "loading");
  try {
    const data = await apiRequest("/auth/login", {
      method: "POST",
      body: { username: username.value.trim(), password: password.value },
    });
    setToken(data.access_token);
    setStatus(status, `Welcome, ${data.user.username}! Redirecting…`, "success");
    window.location.href = safeNext();
  } catch (error) {
    setStatus(status, error.message, "error");
    password.value = "";
    password.focus();
  } finally {
    button.disabled = false;
  }
});
