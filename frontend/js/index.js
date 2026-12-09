import { apiRequest } from "./api.js";
import { initNav, plural, renderPollItem, setStatus } from "./ui.js";

const PAGE_SIZE = 20;

const form = document.getElementById("filters");
const searchInput = document.getElementById("search");
const statusSelect = document.getElementById("status-filter");
const status = document.getElementById("status");
const summary = document.getElementById("summary");
const list = document.getElementById("poll-list");
const pagination = document.getElementById("pagination");
const prevButton = document.getElementById("prev-page");
const nextButton = document.getElementById("next-page");
const pageInfo = document.getElementById("page-info");

let offset = 0;

// Keep filters in the URL so reload / back button keep them
const params = new URLSearchParams(window.location.search);
searchInput.value = params.get("q") || "";
statusSelect.value = params.get("status") || "";

async function loadPolls() {
  const query = new URLSearchParams({ limit: PAGE_SIZE, offset });
  if (searchInput.value.trim()) query.set("q", searchInput.value.trim());
  if (statusSelect.value) query.set("status", statusSelect.value);

  setStatus(status, "Loading polls…", "loading");
  summary.textContent = "";
  list.replaceChildren();
  pagination.hidden = true;

  try {
    const data = await apiRequest(`/polls?${query}`);
    setStatus(status, "");
    if (data.items.length === 0) {
      const filtered = searchInput.value.trim() || statusSelect.value;
      setStatus(status, filtered ? "No polls match your filters." : "No polls yet. Be the first to create one!", "info");
      return;
    }
    list.replaceChildren(...data.items.map((poll) => renderPollItem(poll)));
    summary.textContent = `${plural(data.total, "poll")} found.`;

    if (data.total > PAGE_SIZE) {
      pagination.hidden = false;
      const page = Math.floor(offset / PAGE_SIZE) + 1;
      pageInfo.textContent = `Page ${page} of ${Math.ceil(data.total / PAGE_SIZE)}`;
      prevButton.disabled = offset === 0;
      nextButton.disabled = offset + PAGE_SIZE >= data.total;
    }
  } catch (error) {
    setStatus(status, error.message, "error");
  }
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  offset = 0;
  const query = new URLSearchParams();
  if (searchInput.value.trim()) query.set("q", searchInput.value.trim());
  if (statusSelect.value) query.set("status", statusSelect.value);
  history.replaceState(null, "", query.toString() ? `?${query}` : "index.html");
  loadPolls();
});

prevButton.addEventListener("click", () => {
  offset = Math.max(0, offset - PAGE_SIZE);
  loadPolls();
});

nextButton.addEventListener("click", () => {
  offset += PAGE_SIZE;
  loadPolls();
});

initNav();
loadPolls();
