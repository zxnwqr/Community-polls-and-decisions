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

/**
 * Show a message in a status region (the element should have aria-live).
 * type: "loading" | "error" | "success" | "info"; empty message clears it.
 */
export function setStatus(region, message, type = "info") {
  region.className = message ? `status status-${type}` : "status";
  region.setAttribute("role", type === "error" ? "alert" : "status");
  region.textContent = message || "";
}

export function formatDate(iso) {
  return new Date(iso).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
}

export function plural(count, word) {
  return `${count} ${word}${count === 1 ? "" : "s"}`;
}

export function getQueryParam(name) {
  return new URLSearchParams(window.location.search).get(name);
}

/** Header navigation: show login/register or the username + logout button. */
export async function initNav() {
  const loggedIn = isLoggedIn();
  document.querySelectorAll("[data-auth='in']").forEach((n) => (n.hidden = !loggedIn));
  document.querySelectorAll("[data-auth='out']").forEach((n) => (n.hidden = loggedIn));

  const logoutButton = document.getElementById("logout-button");
  if (logoutButton) {
    logoutButton.addEventListener("click", () => {
      logout();
      window.location.href = "login.html?loggedout=1";
    });
  }

  if (!loggedIn) return null;
  try {
    // Also validates the stored token: a 401 here logs out and redirects (see api.js)
    const user = await apiRequest("/auth/me");
    const userLabel = document.getElementById("nav-user");
    if (userLabel) userLabel.textContent = user.username;
    return user;
  } catch {
    return null;
  }
}

/** Mark form fields invalid/valid for assistive technology and styling. */
export function setFieldError(input, invalid) {
  if (invalid) input.setAttribute("aria-invalid", "true");
  else input.removeAttribute("aria-invalid");
}

/** Build one poll entry for the list pages. */
export function renderPollItem(poll, { showAuthor = true } = {}) {
  const status = poll.is_closed
    ? el("span", { className: "badge badge-closed", text: "Closed" })
    : el("span", { className: "badge", text: "Open" });

  const metaParts = [];
  if (showAuthor) metaParts.push(`by ${poll.author.username}`);
  metaParts.push(plural(poll.option_count, "option"), plural(poll.total_votes, "vote"));
  metaParts.push(`created ${formatDate(poll.created_at)}`);
  if (poll.closes_at && !poll.is_closed) metaParts.push(`closes ${formatDate(poll.closes_at)}`);

  return el(
    "li",
    { className: "poll-item" },
    el("h2", {}, el("a", { href: `poll.html?id=${poll.id}`, text: poll.title }), " ", status),
    poll.description ? el("p", { text: poll.description.length > 160 ? poll.description.slice(0, 160) + "…" : poll.description }) : null,
    el("p", { className: "meta", text: metaParts.join(" · ") }),
  );
}
