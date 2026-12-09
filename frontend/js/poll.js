import { apiRequest, isLoggedIn } from "./api.js";
import { el, formatDate, getQueryParam, initNav, plural, setStatus } from "./ui.js";

const pollId = Number(getQueryParam("id"));

const status = document.getElementById("status");
const article = document.getElementById("poll");
const voteForm = document.getElementById("vote-form");
const voteOptions = document.getElementById("vote-options");
const voteStatus = document.getElementById("vote-status");
const resultsStatus = document.getElementById("results-status");
const resultsTable = document.getElementById("results-table");
const resultsBody = document.getElementById("results-body");
const resultsCaption = document.getElementById("results-caption");
const authorActions = document.getElementById("author-actions");
const authorStatus = document.getElementById("author-status");
const authorHint = document.getElementById("author-hint");
const editLink = document.getElementById("edit-link");
const closeButton = document.getElementById("close-button");
const deleteButton = document.getElementById("delete-button");

let poll = null;

function renderPoll() {
  document.title = `${poll.title} – Community Polls`;
  document.getElementById("poll-title").textContent = poll.title;

  const meta = [`by ${poll.author.username}`, `created ${formatDate(poll.created_at)}`];
  if (poll.is_closed) meta.push("closed");
  else if (poll.closes_at) meta.push(`closes ${formatDate(poll.closes_at)}`);
  else meta.push("open");
  document.getElementById("poll-meta").textContent = meta.join(" · ");

  const description = document.getElementById("poll-description");
  description.textContent = poll.description || "";
  description.hidden = !poll.description;

  renderVoteSection();
  renderAuthorActions();
  article.hidden = false;
}

function renderVoteSection() {
  voteForm.hidden = true;
  const myOption = poll.options.find((o) => o.id === poll.my_option_id);

  if (poll.has_voted) {
    setStatus(voteStatus, `You voted for "${myOption ? myOption.text : "an option"}".`, "success");
    return;
  }
  if (poll.is_closed) {
    setStatus(voteStatus, "This poll is closed. Voting is no longer possible.", "info");
    return;
  }
  if (!isLoggedIn()) {
    voteStatus.className = "status status-info";
    voteStatus.replaceChildren(
      el("a", { href: `login.html?next=${encodeURIComponent(`poll.html?id=${poll.id}`)}`, text: "Log in" }),
      " to vote in this poll.",
    );
    return;
  }

  setStatus(voteStatus, "");
  voteOptions.replaceChildren(
    ...poll.options.map((option) =>
      el(
        "label",
        { className: "vote-option" },
        el("input", { type: "radio", name: "option", value: String(option.id), required: true }),
        el("span", { text: option.text }),
      ),
    ),
  );
  voteForm.hidden = false;
}

function renderAuthorActions() {
  authorActions.hidden = !poll.is_author;
  if (!poll.is_author) return;

  editLink.href = `poll-form.html?id=${poll.id}`;
  editLink.hidden = poll.is_closed;
  closeButton.hidden = poll.is_closed;
  deleteButton.hidden = poll.total_votes > 0;

  const hints = [];
  if (poll.total_votes > 0) hints.push("Options are locked and the poll cannot be deleted because it has votes.");
  if (poll.is_closed) hints.push("Closed polls cannot be edited.");
  authorHint.textContent = hints.join(" ");
}

async function loadResults() {
  setStatus(resultsStatus, "Loading results…", "loading");
  try {
    const data = await apiRequest(`/polls/${pollId}/results`);
    setStatus(resultsStatus, data.total_votes === 0 ? "No votes yet." : "");
    resultsBody.replaceChildren(
      ...data.results.map((result) => {
        const mine = poll && result.option_id === poll.my_option_id;
        const label = el("div", { className: mine ? "my-choice" : "", text: mine ? `${result.text} (your vote)` : result.text });
        const fill = el("div", { className: "bar-fill" });
        fill.style.width = `${result.percentage}%`;
        const bar = el("div", { className: "bar", role: "presentation" }, fill);
        return el(
          "tr",
          {},
          el("td", {}, label, bar),
          el("td", { className: "num", text: String(result.count) }),
          el("td", { className: "num", text: `${result.percentage.toFixed(1)}%` }),
        );
      }),
    );
    resultsCaption.textContent = `Total: ${plural(data.total_votes, "vote")}`;
    resultsTable.hidden = false;
  } catch (error) {
    setStatus(resultsStatus, error.message, "error");
  }
}

async function loadPoll() {
  setStatus(status, "Loading poll…", "loading");
  try {
    poll = await apiRequest(`/polls/${pollId}`);
    setStatus(status, "");
    renderPoll();
    await loadResults();
  } catch (error) {
    article.hidden = true;
    setStatus(status, error.message, "error");
  }
}

voteForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const selected = voteForm.querySelector("input[name=option]:checked");
  if (!selected) {
    setStatus(voteStatus, "Please choose an option before voting.", "error");
    voteForm.querySelector("input[name=option]").focus();
    return;
  }
  const button = voteForm.querySelector("button[type=submit]");
  button.disabled = true;
  setStatus(voteStatus, "Submitting your vote…", "loading");
  try {
    await apiRequest(`/polls/${pollId}/vote`, { method: "POST", body: { option_id: Number(selected.value) } });
    poll = await apiRequest(`/polls/${pollId}`);
    renderPoll();
    setStatus(voteStatus, "Thank you! Your vote has been recorded.", "success");
    await loadResults();
  } catch (error) {
    setStatus(voteStatus, error.message, "error");
  } finally {
    button.disabled = false;
  }
});

closeButton.addEventListener("click", async () => {
  if (!confirm("Close this poll? Nobody will be able to vote anymore.")) return;
  closeButton.disabled = true;
  setStatus(authorStatus, "Closing poll…", "loading");
  try {
    poll = await apiRequest(`/polls/${pollId}/close`, { method: "POST" });
    renderPoll();
    setStatus(authorStatus, "Poll closed.", "success");
    await loadResults();
  } catch (error) {
    setStatus(authorStatus, error.message, "error");
  } finally {
    closeButton.disabled = false;
  }
});

deleteButton.addEventListener("click", async () => {
  if (!confirm("Delete this poll permanently?")) return;
  deleteButton.disabled = true;
  setStatus(authorStatus, "Deleting poll…", "loading");
  try {
    await apiRequest(`/polls/${pollId}`, { method: "DELETE" });
    window.location.href = "my-polls.html";
  } catch (error) {
    setStatus(authorStatus, error.message, "error");
    deleteButton.disabled = false;
  }
});

initNav();
if (!Number.isInteger(pollId) || pollId <= 0) {
  setStatus(status, "No poll selected. Go back to the poll list.", "error");
} else {
  loadPoll();
}
