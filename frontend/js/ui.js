// Shared UI helpers. All user-provided text is inserted with textContent (never innerHTML).

import { apiRequest, isLoggedIn, logout } from "./api.js";

/** Create an element: el("a", { href: "x", className: "y" }, "text or", childNode) */
export function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (value === undefined || value === null || value === false) continue;
    if (key === "className") node.className = value;
    else if (key === "text") node.textContent = value;
    else if (key.startsWith("on")) node.addEventListener(key.slice(2).toLowerCase(), value);
    else if (key in node && typeof value !== "string") node[key] = value;
    else node.setAttribute(key, value === true ? "" : value);
  }
  for (const child of children) {
    if (child === null || child === undefined || child === false) continue;
    node.append(child instanceof Node ? child : document.createTextNode(String(child)));
  }
  return node;
}

/** Build trusted, static SVG markup (never pass user data here). */
function svg(markup) {
  const template = document.createElement("template");
  template.innerHTML = markup.trim();
  return template.content.firstChild;
}

/**
 * Show a message in a status region (the element should have aria-live).
 * type: "loading" | "error" | "success" | "info"; empty message clears it.
 */
export function setStatus(region, message, type = "info") {
  region.className = message ? `status status-${type}` : "status";
  region.setAttribute("role", type === "error" ? "alert" : "status");
  region.textContent = message || "";
}

/** Short-lived confirmation at the bottom of the screen (also announced to screen readers). */
export function showToast(message) {
  document.querySelector(".toast")?.remove();
  const toast = el("div", { className: "toast", role: "status", text: message });
  document.body.append(toast);
  setTimeout(() => toast.remove(), 3200);
}

export function formatDate(iso) {
  return new Date(iso).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
}

const UNITS = [
  ["year", 31536000],
  ["month", 2592000],
  ["week", 604800],
  ["day", 86400],
  ["hour", 3600],
  ["minute", 60],
];

/** "3 hours ago" / "in 2 days" */
export function relativeTime(iso) {
  const seconds = (new Date(iso).getTime() - Date.now()) / 1000;
  const format = new Intl.RelativeTimeFormat("en", { numeric: "auto" });
  for (const [unit, size] of UNITS) {
    if (Math.abs(seconds) >= size) return format.format(Math.round(seconds / size), unit);
  }
  return seconds < 0 ? "just now" : "in a moment";
}

export function plural(count, word) {
  return `${count} ${word}${count === 1 ? "" : "s"}`;
}

export function getQueryParam(name) {
  return new URLSearchParams(window.location.search).get(name);
}

export function avatar(username, className = "avatar") {
  return el("span", { className, "aria-hidden": "true", text: username.slice(0, 1) });
}

/** Status pill for a poll: Open / Closing soon / Closed */
export function statusPill(poll) {
  if (poll.is_closed) return el("span", { className: "pill pill-closed", text: "Closed" });
  const soon = poll.closes_at && new Date(poll.closes_at).getTime() - Date.now() < 86400000;
  return soon
    ? el("span", { className: "pill pill-soon", text: "Closing soon" })
    : el("span", { className: "pill pill-open", text: "Open" });
}

const THEME_KEY = "polls_theme"; // a display preference only, no application data

function currentTheme() {
  const saved = document.documentElement.dataset.theme;
  if (saved) return saved;
  return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

/** Day / night switch in the header. Follows the system theme until the user picks one. */
function initThemeToggle() {
  const toggle = document.getElementById("theme-toggle");
  if (!toggle) return;
  const sync = () => {
    const dark = currentTheme() === "dark";
    toggle.setAttribute("aria-checked", String(dark));
    toggle.title = dark ? "Switch to day mode" : "Switch to night mode";
  };
  toggle.addEventListener("click", () => {
    const next = currentTheme() === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = next;
    try {
      localStorage.setItem(THEME_KEY, next);
    } catch {
      // Private mode: the switch still works for this page
    }
    sync();
  });
  sync();
}

/** Header navigation: show login/sign up or the user's avatar + logout button. */
export async function initNav() {
  initThemeToggle();
  const loggedIn = isLoggedIn();
  document.querySelectorAll("[data-auth='in']").forEach((n) => (n.hidden = !loggedIn));
  document.querySelectorAll("[data-auth='out']").forEach((n) => (n.hidden = loggedIn));

  document.getElementById("logout-button")?.addEventListener("click", () => {
    logout();
    window.location.href = "login.html?loggedout=1";
  });

  if (!loggedIn) return null;
  try {
    // Also validates the stored token: a 401 here logs out and redirects (see api.js)
    const user = await apiRequest("/auth/me");
    document.getElementById("nav-user").textContent = user.username;
    document.getElementById("nav-avatar").textContent = user.username.slice(0, 1);
    return user;
  } catch {
    return null;
  }
}

/** "Show / Hide" buttons next to password fields. */
export function initPasswordToggles() {
  document.querySelectorAll("[data-toggle-password]").forEach((button) => {
    const input = document.getElementById(button.dataset.togglePassword);
    button.addEventListener("click", () => {
      const show = input.type === "password";
      input.type = show ? "text" : "password";
      button.textContent = show ? "Hide" : "Show";
      button.setAttribute("aria-pressed", String(show));
    });
  });
}

/** Mark form fields invalid/valid for assistive technology and styling. */
export function setFieldError(input, invalid) {
  if (invalid) input.setAttribute("aria-invalid", "true");
  else input.removeAttribute("aria-invalid");
}

/** Build one poll card for the list pages. */
export function renderPollItem(poll, { showAuthor = true } = {}) {
  const footer = [plural(poll.total_votes, "vote"), plural(poll.option_count, "answer")];
  if (poll.closes_at && !poll.is_closed) footer.push(`closes ${relativeTime(poll.closes_at)}`);
  else footer.push(relativeTime(poll.created_at));

  const description = poll.description
    ? el("p", { text: poll.description.length > 120 ? poll.description.slice(0, 120) + "…" : poll.description })
    : null;

  return el(
    "li",
    { className: "poll-card" },
    el(
      "div",
      { className: "card-top" },
      showAuthor
        ? el("span", { className: "card-author" }, avatar(poll.author.username), poll.author.username)
        : el("span", { className: "card-author", text: `Created ${relativeTime(poll.created_at)}` }),
      statusPill(poll),
    ),
    el("h2", {}, el("a", { href: `poll.html?id=${poll.id}`, text: poll.title })),
    description,
    el("div", { className: "card-footer" }, ...footer.map((text) => el("span", { text }))),
  );
}

/**
 * Loading state for a poll list: the first time show placeholder cards,
 * afterwards dim the current cards so switching filters does not flash.
 */
export function showListLoading(list, count = 6) {
  if (list.querySelector(".poll-card:not(.skeleton)")) list.classList.add("is-refreshing");
  else renderSkeletons(list, count);
}

/** Placeholder cards while the list is loading. */
export function renderSkeletons(list, count = 6) {
  list.replaceChildren(
    ...Array.from({ length: count }, () => el("li", { className: "poll-card skeleton", "aria-hidden": "true" })),
  );
}

const EMPTY_ART = `<svg viewBox="0 0 96 96" aria-hidden="true">
  <circle cx="48" cy="48" r="44" fill="var(--accent-soft)"/>
  <rect x="26" y="28" width="44" height="40" rx="8" fill="var(--surface)" stroke="var(--border-strong)"/>
  <rect x="33" y="38" width="22" height="5" rx="2.5" fill="var(--accent)"/>
  <rect x="33" y="48" width="30" height="5" rx="2.5" fill="var(--border-strong)"/>
  <rect x="33" y="58" width="16" height="5" rx="2.5" fill="var(--border-strong)"/>
</svg>`;

/** Friendly empty state with an optional call-to-action link. */
export function renderEmpty(list, title, text, action) {
  list.replaceChildren(
    el(
      "li",
      { className: "card empty", style: "grid-column: 1 / -1" },
      svg(EMPTY_ART),
      el("h2", { text: title }),
      el("p", { text }),
      action ? el("a", { className: "button button-primary", href: action.href, text: action.label }) : null,
    ),
  );
}
