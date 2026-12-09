import { apiRequest, isLoggedIn, redirectToLogin } from "./api.js";
import { initNav, plural, renderEmpty, renderPollItem, setStatus, showListLoading } from "./ui.js";

const form = document.getElementById("filters");
const status = document.getElementById("status");
const summary = document.getElementById("summary");
const list = document.getElementById("poll-list");

function selectedStatus() {
  return form.querySelector("input[name=status]:checked").value;
}

async function loadMyPolls() {
  const query = new URLSearchParams({ mine: "true", limit: 100 });
  if (selectedStatus()) query.set("status", selectedStatus());

  setStatus(status, "");
  list.setAttribute("aria-busy", "true");
  showListLoading(list, 3);
  try {
    const data = await apiRequest(`/polls?${query}`);
    if (data.items.length === 0) {
      if (selectedStatus()) {
        renderEmpty(list, "Nothing here", `You have no ${selectedStatus()} polls.`);
      } else {
        renderEmpty(list, "You have no polls yet", "Ask your first question. It takes less than a minute.", {
          href: "poll-form.html",
          label: "Create a poll",
        });
      }
      return;
    }
    summary.textContent = `You have created ${plural(data.total, "poll")}${selectedStatus() ? ` (${selectedStatus()})` : ""}.`;
    list.replaceChildren(...data.items.map((poll) => renderPollItem(poll, { showAuthor: false })));
  } catch (error) {
    list.replaceChildren();
    setStatus(status, error.message, "error");
  } finally {
    list.removeAttribute("aria-busy");
    list.classList.remove("is-refreshing");
  }
}

if (!isLoggedIn()) {
  redirectToLogin();
} else {
  initNav();
  form.addEventListener("submit", (event) => event.preventDefault());
  form.querySelectorAll("input[name=status]").forEach((radio) => radio.addEventListener("change", loadMyPolls));
  loadMyPolls();
}
