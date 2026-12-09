import { apiRequest, setToken } from "./api.js";
import { initNav, initPasswordToggles, setFieldError, setStatus } from "./ui.js";

const form = document.getElementById("register-form");
const status = document.getElementById("status");
const fields = {
  username: document.getElementById("username"),
  email: document.getElementById("email"),
  password: document.getElementById("password"),
  confirm: document.getElementById("password-confirm"),
};

initNav();
initPasswordToggles();

function validate() {
  const errors = [];
  const username = fields.username.value.trim();
  if (!/^[A-Za-z0-9_]{3,50}$/.test(username)) {
    errors.push([fields.username, "Username must be 3–50 characters: letters, digits or underscore."]);
  }
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(fields.email.value.trim())) {
    errors.push([fields.email, "Enter a valid email address."]);
  }
  if (fields.password.value.length < 8 || fields.password.value.length > 128) {
    errors.push([fields.password, "Password must be 8–128 characters."]);
  }
  if (fields.confirm.value !== fields.password.value) {
    errors.push([fields.confirm, "Passwords do not match."]);
  }
  return errors;
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const errors = validate();
  Object.values(fields).forEach((input) => setFieldError(input, errors.some(([i]) => i === input)));
  if (errors.length) {
    setStatus(status, errors.map(([, message]) => message).join(" "), "error");
    errors[0][0].focus();
    return;
  }

  const button = form.querySelector("button[type=submit]");
  button.disabled = true;
  setStatus(status, "Creating account…", "loading");
  const credentials = { username: fields.username.value.trim(), password: fields.password.value };
  try {
    await apiRequest("/auth/register", {
      method: "POST",
      body: { ...credentials, email: fields.email.value.trim() },
    });
    // Log in straight away for convenience
    const data = await apiRequest("/auth/login", { method: "POST", body: credentials });
    setToken(data.access_token);
    setStatus(status, "Account created. Redirecting…", "success");
    window.location.href = "index.html";
  } catch (error) {
    setStatus(status, error.message, "error");
  } finally {
    button.disabled = false;
  }
});
