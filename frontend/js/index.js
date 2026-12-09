import { apiRequest, isLoggedIn } from "./api.js";
import { initNav, renderEmpty, renderPollItem, setStatus, showListLoading } from "./ui.js";

const PAGE_SIZE = 12;

const form = document.getElementById("filters");
const searchInput = document.getElementById("search");
const status = document.getElementById("status");
const list = document.getElementById("poll-list");
const pagination = document.getElementById("pagination");
const prevButton = document.getElementById("prev-page");
const nextButton = document.getElementById("next-page");
const pageInfo = document.getElementById("page-info");

let offset = 0;
let requestNumber = 0;
let searchTimer;

function selectedStatus() {
  return form.querySelector("input[name=status]:checked").value;
}

// Keep filters in the URL so reload / back button keep them
const params = new URLSearchParams(window.location.search);
searchInput.value = params.get("q") || "";
const initialStatus = form.querySelector(`input[name=status][value="${params.get("status") || ""}"]`);
if (initialStatus) initialStatus.checked = true;

function syncUrl() {
  const query = new URLSearchParams();
  if (searchInput.value.trim()) query.set("q", searchInput.value.trim());
  if (selectedStatus()) query.set("status", selectedStatus());
  history.replaceState(null, "", query.toString() ? `?${query}` : "index.html");
}

async function loadPolls() {
  const thisRequest = ++requestNumber;
  const query = new URLSearchParams({ limit: PAGE_SIZE, offset });
  if (searchInput.value.trim()) query.set("q", searchInput.value.trim());
  if (selectedStatus()) query.set("status", selectedStatus());

  setStatus(status, "");
  list.setAttribute("aria-busy", "true");
  showListLoading(list);

  try {
    const data = await apiRequest(`/polls?${query}`);
    // Ignore answers to older requests that arrive after a newer one (fast typing)
    if (thisRequest !== requestNumber) return;
    pagination.hidden = true;

    if (data.items.length === 0) {
      const filtered = searchInput.value.trim() || selectedStatus();
      if (filtered) {
        renderEmpty(list, "Nothing found", "No polls match your search. Try another word or filter.");
      } else {
        renderEmpty(
          list,
          "No polls yet",
          "Be the first to ask the community a question.",
          { href: isLoggedIn() ? "poll-form.html" : "register.html", label: "Create the first poll" },
        );
      }
      return;
    }
    list.replaceChildren(...data.items.map((poll) => renderPollItem(poll)));

    if (data.total > PAGE_SIZE) {
      pagination.hidden = false;
      const page = Math.floor(offset / PAGE_SIZE) + 1;
      pageInfo.textContent = `Page ${page} of ${Math.ceil(data.total / PAGE_SIZE)}`;
      prevButton.disabled = offset === 0;
      nextButton.disabled = offset + PAGE_SIZE >= data.total;
    }
  } catch (error) {
    if (thisRequest !== requestNumber) return;
    list.replaceChildren();
    setStatus(status, error.message, "error");
  } finally {
    if (thisRequest === requestNumber) {
      list.removeAttribute("aria-busy");
      list.classList.remove("is-refreshing");
    }
  }
}

function applyFilters() {
  offset = 0;
  syncUrl();
  loadPolls();
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  clearTimeout(searchTimer);
  applyFilters();
});

// Live search: wait until the user pauses typing
searchInput.addEventListener("input", () => {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(applyFilters, 300);
});

form.querySelectorAll("input[name=status]").forEach((radio) => radio.addEventListener("change", applyFilters));

prevButton.addEventListener("click", () => {
  offset = Math.max(0, offset - PAGE_SIZE);
  loadPolls();
});

nextButton.addEventListener("click", () => {
  offset += PAGE_SIZE;
  loadPolls();
});

initNav().then((user) => {
  if (user) document.getElementById("greeting").textContent = `Hi ${user.username}, here is what the community is deciding.`;
});
loadPolls();
