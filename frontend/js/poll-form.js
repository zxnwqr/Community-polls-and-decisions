import { apiRequest, isLoggedIn, redirectToLogin } from "./api.js";
import { el, getQueryParam, initNav, setFieldError, setStatus } from "./ui.js";

const MIN_OPTIONS = 2;
const MAX_OPTIONS = 5;

const editId = getQueryParam("id") ? Number(getQueryParam("id")) : null;

const form = document.getElementById("poll-form");
const status = document.getElementById("status");
const titleInput = document.getElementById("title");
const descriptionInput = document.getElementById("description");
const closesAtInput = document.getElementById("closes-at");
const optionsList = document.getElementById("options-list");
const addOptionButton = document.getElementById("add-option");
const optionsLocked = document.getElementById("options-locked");
const submitButton = document.getElementById("submit-button");

let optionsEditable = true;
let originalOptions = [];
let rowCounter = 0;

function optionInputs() {
  return [...optionsList.querySelectorAll("input")];
}

function updateOptionControls() {
  const count = optionInputs().length;
  addOptionButton.disabled = !optionsEditable || count >= MAX_OPTIONS;
  optionsList.querySelectorAll("button").forEach((button) => {
    button.disabled = !optionsEditable || count <= MIN_OPTIONS;
  });
  optionInputs().forEach((input, index) => {
    input.disabled = !optionsEditable;
    input.placeholder = `Answer ${index + 1}`;
    document.querySelector(`label[for="${input.id}"]`).textContent = `Answer ${index + 1}`;
    input.closest(".option-row").querySelector(".option-number").textContent = index + 1;
  });
}

function addOptionRow(value = "") {
  rowCounter += 1;
  const id = `option-${rowCounter}`;
  const label = el("label", { for: id, className: "visually-hidden" });
  const input = el("input", { type: "text", id, maxlength: "200", required: true, value });
  const removeButton = el("button", {
    type: "button",
    text: "Remove",
    onClick: () => {
      row.remove();
      updateOptionControls();
      optionInputs().at(-1)?.focus();
    },
  });
  const number = el("span", { className: "option-number", "aria-hidden": "true" });
  const row = el("div", {}, label, el("div", { className: "option-row" }, number, input, removeButton));
  optionsList.append(row);
  updateOptionControls();
  return input;
}

// datetime-local works in local time without a timezone; convert to/from ISO (UTC)
function toLocalInputValue(iso) {
  const date = new Date(iso);
  const offsetMs = date.getTimezoneOffset() * 60000;
  return new Date(date.getTime() - offsetMs).toISOString().slice(0, 16);
}

function closesAtValue() {
  return closesAtInput.value ? new Date(closesAtInput.value).toISOString() : null;
}

function validate() {
  const errors = [];
  const title = titleInput.value.trim();
  if (title.length < 3 || title.length > 200) errors.push([titleInput, "Title must be 3–200 characters."]);
  if (descriptionInput.value.trim().length > 1000) {
    errors.push([descriptionInput, "Description must be at most 1000 characters."]);
  }
  if (closesAtInput.value && new Date(closesAtInput.value) <= new Date()) {
    errors.push([closesAtInput, "Closing time must be in the future."]);
  }

  if (optionsEditable) {
    const inputs = optionInputs();
    const seen = new Set();
    if (inputs.length < MIN_OPTIONS || inputs.length > MAX_OPTIONS) {
      errors.push([addOptionButton, `A poll needs ${MIN_OPTIONS}–${MAX_OPTIONS} options.`]);
    }
    for (const input of inputs) {
      const text = input.value.trim();
      if (!text) {
        errors.push([input, "Option texts must not be empty."]);
      } else if (seen.has(text.toLowerCase())) {
        errors.push([input, `Option "${text}" is listed twice; options must be unique.`]);
      }
      seen.add(text.toLowerCase());
    }
  }
  return errors;
}

async function loadForEdit() {
  setStatus(status, "Loading poll…", "loading");
  try {
    const poll = await apiRequest(`/polls/${editId}`);
    if (!poll.is_author) {
      setStatus(status, "Only the author can edit this poll.", "error");
      return;
    }
    if (poll.is_closed) {
      setStatus(status, "This poll is closed and can no longer be edited.", "error");
      return;
    }
    document.title = "Edit poll – Community Polls";
    document.querySelector('a[href="poll-form.html"][aria-current]')?.removeAttribute("aria-current");
    document.getElementById("form-heading").textContent = "Edit poll";
    document.getElementById("form-lead").textContent = "Update your question. Changes are visible to everyone right away.";
    document.getElementById("back-link").href = `poll.html?id=${poll.id}`;
    submitButton.textContent = "Save changes";
    document.getElementById("cancel-link").href = `poll.html?id=${poll.id}`;

    titleInput.value = poll.title;
    descriptionInput.value = poll.description || "";
    closesAtInput.value = poll.closes_at ? toLocalInputValue(poll.closes_at) : "";
    optionsEditable = poll.options_editable;
    optionsLocked.hidden = optionsEditable;
    originalOptions = poll.options.map((o) => o.text);
    poll.options.forEach((option) => addOptionRow(option.text));
    updateCounters();

    setStatus(status, "");
    form.hidden = false;
  } catch (error) {
    setStatus(status, error.message, "error");
  }
}

// Live "12 / 200" character counters
const counters = [
  [titleInput, document.getElementById("title-counter"), 200],
  [descriptionInput, document.getElementById("description-counter"), 1000],
];

function updateCounters() {
  for (const [input, counter, max] of counters) {
    counter.textContent = `${input.value.length} / ${max}`;
    counter.classList.toggle("counter-over", input.value.length > max * 0.9);
  }
}

counters.forEach(([input]) => input.addEventListener("input", updateCounters));

addOptionButton.addEventListener("click", () => {
  if (optionInputs().length < MAX_OPTIONS) addOptionRow().focus();
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const errors = validate();
  [titleInput, descriptionInput, closesAtInput, ...optionInputs()].forEach((input) =>
    setFieldError(input, errors.some(([i]) => i === input)),
  );
  if (errors.length) {
    // Several fields can share one message (e.g. two empty options): show each message once
    const messages = [...new Set(errors.map(([, message]) => message))];
    setStatus(status, messages.join(" "), "error");
    errors[0][0].focus();
    return;
  }

  const fields = {
    title: titleInput.value.trim(),
    description: descriptionInput.value.trim() || null,
    closes_at: closesAtValue(),
  };
  const options = optionInputs().map((input) => input.value.trim());

  submitButton.disabled = true;
  setStatus(status, editId ? "Saving changes…" : "Creating poll…", "loading");
  try {
    let poll;
    if (editId) {
      poll = await apiRequest(`/polls/${editId}`, { method: "PATCH", body: fields });
      const optionsChanged = options.join("\n") !== originalOptions.join("\n");
      if (optionsEditable && optionsChanged) {
        poll = await apiRequest(`/polls/${editId}/options`, { method: "PUT", body: { options } });
      }
    } else {
      poll = await apiRequest("/polls", { method: "POST", body: { ...fields, options } });
    }
    setStatus(status, editId ? "Changes saved. Opening the poll…" : "Poll published. Opening it…", "success");
    window.location.href = `poll.html?id=${poll.id}`;
  } catch (error) {
    setStatus(status, error.message, "error");
    submitButton.disabled = false;
  }
});

if (!isLoggedIn()) {
  redirectToLogin();
} else {
  initNav();
  if (editId) {
    loadForEdit();
  } else {
    addOptionRow();
    addOptionRow();
    form.hidden = false;
  }
}
