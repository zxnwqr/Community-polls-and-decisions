import { apiRequest, isLoggedIn } from "./api.js";
import { el, formatDate, getQueryParam, initNav, plural, relativeTime, setStatus, showToast, statusPill } from "./ui.js";

const pollId = Number(getQueryParam("id"));

const status = document.getElementById("status");
const article = document.getElementById("poll");
const voteForm = document.getElementById("vote-form");
const voteOptions = document.getElementById("vote-options");
const voteStatus = document.getElementById("vote-status");
const resultsStatus = document.getElementById("results-status");
const resultsList = document.getElementById("results-list");
const resultsTotal = document.getElementById("results-total");
const authorActions = document.getElementById("author-actions");
const authorStatus = document.getElementById("author-status");
const authorHint = document.getElementById("author-hint");
const editLink = document.getElementById("edit-link");
const closeButton = document.getElementById("close-button");
const deleteButton = document.getElementById("delete-button");
const copyLinkButton = document.getElementById("copy-link");

let poll = null;

function renderPoll() {
  document.title = `${poll.title} – Community Polls`;
  document.getElementById("poll-title").textContent = poll.title;
  document.getElementById("poll-pill").replaceWith(Object.assign(statusPill(poll), { id: "poll-pill" }));
  document.getElementById("poll-author").textContent = poll.author.username;
  document.getElementById("poll-avatar").textContent = poll.author.username.slice(0, 1);

  const created = document.getElementById("poll-created");
  created.textContent = `asked ${relativeTime(poll.created_at)}`;
  created.title = formatDate(poll.created_at);

  const countdown = document.getElementById("poll-countdown");
  if (poll.is_closed) countdown.textContent = "Voting has ended";
  else if (poll.closes_at) countdown.textContent = `Closes ${relativeTime(poll.closes_at)} · ${formatDate(poll.closes_at)}`;
  else countdown.textContent = "Open until the author closes it";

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
    setStatus(voteStatus, `You voted for "${myOption ? myOption.text : "an option"}". Thanks for taking part!`, "success");
    return;
  }
  if (poll.is_closed) {
    setStatus(voteStatus, "This poll is closed, so voting is no longer possible.", "info");
    return;
  }
  if (!isLoggedIn()) {
    voteStatus.className = "status status-info";
    voteStatus.replaceChildren(
      el("a", { href: `login.html?next=${encodeURIComponent(`poll.html?id=${poll.id}`)}`, text: "Log in" }),
      " or ",
      el("a", { href: "register.html", text: "create an account" }),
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
        el("input", { type: "radio", name: "option", value: String(option.id) }),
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
  if (poll.total_votes > 0) hints.push("Answers are locked and the poll cannot be deleted because people have voted.");
  if (poll.is_closed) hints.push("Closed polls cannot be edited.");
  authorHint.textContent = hints.join(" ");
}

async function loadResults() {
  if (!resultsList.childElementCount) setStatus(resultsStatus, "Loading results…", "loading");
  try {
    const data = await apiRequest(`/polls/${pollId}/results`);
    setStatus(resultsStatus, data.total_votes === 0 ? "No votes yet. Results will appear here." : "");
    const top = Math.max(...data.results.map((r) => r.count));

    const fills = [];
    resultsList.replaceChildren(
      ...data.results.map((result) => {
        const mine = poll && result.option_id === poll.my_option_id;
        const leader = data.total_votes > 0 && result.count === top;
        const fill = el("div", { className: "bar-fill" });
        fill.style.width = "0%";
        fills.push([fill, result.percentage]);
        return el(
          "div",
          { className: leader ? "result result-leader" : "result", role: "listitem" },
          el(
            "div",
            { className: "result-row" },
            el(
              "span",
              { className: "result-label" },
              result.text,
              leader ? el("span", { className: "result-tag", text: data.is_closed ? "Winner" : "Leading" }) : null,
              mine ? el("span", { className: "result-tag", text: "Your vote" }) : null,
            ),
            el(
              "span",
              { className: "result-numbers" },
              plural(result.count, "vote"),
              el("strong", { text: `${result.percentage.toFixed(1)}%` }),
            ),
          ),
          el("div", { className: "bar", "aria-hidden": "true" }, fill),
        );
      }),
    );
    // Grow the bars after they are on screen
    requestAnimationFrame(() => requestAnimationFrame(() => fills.forEach(([f, p]) => (f.style.width = `${p}%`))));
    resultsTotal.textContent = `${plural(data.total_votes, "vote")} in total`;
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
    setStatus(voteStatus, "Please choose an answer before voting.", "error");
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
    showToast("Your vote has been recorded");
    await loadResults();
  } catch (error) {
    setStatus(voteStatus, error.message, "error");
  } finally {
    button.disabled = false;
  }
});

copyLinkButton.addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(window.location.href);
    showToast("Link copied. Share it with your group!");
  } catch {
    showToast("Could not copy the link automatically");
  }
});

closeButton.addEventListener("click", async () => {
  if (!confirm("Close this poll? Nobody will be able to vote anymore.")) return;
  closeButton.disabled = true;
  setStatus(authorStatus, "Closing poll…", "loading");
  try {
    poll = await apiRequest(`/polls/${pollId}/close`, { method: "POST" });
    setStatus(authorStatus, "");
    renderPoll();
    showToast("Poll closed");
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
