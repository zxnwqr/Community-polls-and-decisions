# Manual test checklist

Setup: PostgreSQL running, `.env` configured, `alembic upgrade head`, `python -m scripts.seed`,
backend on port 8000, frontend on port 5500. Use a normal and a private browser window for two users.

Mark each line with ✅ when verified.

## Authentication
- [ ] Register a new user on `register.html` → redirected to the poll list, username shown in the header
- [ ] Registering the same username again shows "Username is already registered"
- [ ] Client validation: short username, invalid email, short password, mismatching passwords show errors
- [ ] Log out → token removed from Local Storage, header shows "Log in / Register"
- [ ] Log in with `alice` / `password123` works; wrong password shows "Incorrect username or password"
- [ ] Opening `my-polls.html` or `poll-form.html` while logged out redirects to the login page
- [ ] Changing the token in Local Storage to garbage and reloading → logged out and sent to login (401)
- [ ] `curl -i http://localhost:8000/api/auth/me` (no token) → 401 `{"detail":"Not authenticated"}`

## Real data from PostgreSQL
- [ ] The poll list shows the seeded polls; `SELECT title FROM polls;` in psql shows the same rows
- [ ] Search "lunch" and the Open / Closed filter change the list (filters survive a reload)
- [ ] An empty search result shows "No polls match your filters."
- [ ] On an empty database the list shows "No polls yet."

## Poll CRUD
- [ ] Create a poll with 3 options → redirected to its page
- [ ] The form does not allow fewer than 2 or more than 5 options (buttons disabled)
- [ ] Empty or duplicate option texts are rejected with a message
- [ ] A closing time in the past is rejected
- [ ] Edit the title and options of a poll without votes → changes are shown
- [ ] Delete a poll without votes → it disappears from "My polls"
- [ ] Reload the page → changes are still there
- [ ] Restart the backend (Ctrl+C, start again) → data is still there

## Ownership
- [ ] Bob does not see Edit / Close / Delete buttons on Alice's poll
- [ ] Bob opening `poll-form.html?id=<alice poll>` sees "Only the author can edit this poll"
- [ ] PATCH / DELETE / close of Alice's poll with Bob's token (Swagger UI or curl) → 403

## Voting workflow
- [ ] Bob votes in an open poll → success message, his choice is highlighted, results update
- [ ] Results show counts and percentages with one decimal; bars match the percentages
- [ ] A second vote by Bob (via console or curl) → 409 "You have already voted in this poll"
- [ ] Alice closes her poll → status "closed", vote form disappears for Bob
- [ ] Voting on a closed poll via curl → 409 "Voting is closed for this poll"
- [ ] The seeded "movie night" poll (closes_at in the past) is shown as closed
- [ ] Editing a poll that has votes: options are disabled with an explanation; title/description can be saved
- [ ] PUT `/options` on a poll with votes → 409 "Options cannot be changed after the first vote"
- [ ] The Delete button is hidden on a poll with votes; DELETE via curl → 409

## UI states and accessibility
- [ ] "Loading…" messages appear (throttle the network in DevTools to see them)
- [ ] Stopping the backend shows "Cannot reach the server. Is the backend running?"
- [ ] Success and error messages are announced (aria-live) and use backend `detail` texts
- [ ] Everything can be done with the keyboard only (Tab, Enter, Space); focus outline is visible
- [ ] Every input has a visible label
- [ ] A poll titled `<img src=x onerror=alert(1)>` is shown as plain text (no alert)
- [ ] Layout works at 375px width (DevTools device mode) and on desktop

## Design, theme and information pages
- [ ] The day / night switch in the header changes the theme; the choice is kept after reload and on other pages
- [ ] Switching All / Open / Closed slides the highlight and the cards fade in without flashing
- [ ] Footer links open About us, Privacy policy and Cookie policy; the footer stays at the bottom on short pages
- [ ] Copy link on a poll page shows "Link copied"

## Automated tests and repository
- [ ] `pytest -v` passes against the separate `polls_test` database
- [ ] `.env` is not in the repository; `.env.example` contains placeholders only
- [ ] Fresh clone + README steps start the project
