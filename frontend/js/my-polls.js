import { apiRequest, isLoggedIn, redirectToLogin } from "./api.js";
import { initNav, plural, renderPollItem, setStatus } from "./ui.js";

const form = document.getElementById("filters");
const statusSelect = document.getElementById("status-filter");
const status = document.getElementById("status");
const summary = document.getElementById("summary");
const list = document.getElementById("poll-list");

async function loadMyPolls() {
  const query = new URLSearchParams({ mine: "true", limit: 100 });
  if (statusSelect.value) query.set("status", statusSelect.value);

  setStatus(status, "Loading your polls…", "loading");
  summary.textContent = "";
  list.replaceChildren();
  try {
    const data = await apiRequest(`/polls?${query}`);
    setStatus(status, "");
    if (data.items.length === 0) {
      setStatus(status, statusSelect.value ? "No polls with this status." : "You have not created any polls yet.", "info");
      return;
    }
    summary.textContent = `You have ${plural(data.total, "poll")}.`;
    list.replaceChildren(...data.items.map((poll) => renderPollItem(poll, { showAuthor: false })));
  } catch (error) {
    setStatus(status, error.message, "error");
  }
}

if (!isLoggedIn()) {
  redirectToLogin();
} else {
  initNav();
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    loadMyPolls();
  });
  loadMyPolls();
}
