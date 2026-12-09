# Defence plan (15 minutes)

Before the defence: PostgreSQL running, `alembic upgrade head` and `python -m scripts.seed` done,
backend (`uvicorn app.main:app --port 8000`) and frontend (`python -m http.server 5500 --directory frontend`)
running, two browser windows open (normal + private) so that two users can be logged in at the same time,
`psql` open on the `polls` database, editor open on the project.

## 0–2 min: Topic and architecture (Zanggar)

- Topic #24 "Community Polls and Decisions": users create polls with 2–5 options, vote once, the author closes
  the poll, everyone sees counts and percentages.
- Architecture diagram from the README: Browser (HTML/CSS/JS) → `fetch` + JWT → FastAPI
  (routers → services → models) → PostgreSQL. Alembic for the schema, pytest against a separate test database.
- Key point: business rules live in the backend and the database, not only in the UI.

## 2–7 min: Live demo (Bakhtiyar drives, Zanggar narrates)

1. **Login**: log in as `alice` / `password123`. Show the token in DevTools → Application → Local Storage
   (only the token is stored there).
2. **Real PostgreSQL data**: the poll list on `index.html`. In `psql`: `SELECT id, title FROM polls;` and
   show that the same rows appear. Use the search box and the Open/Closed filter.
3. **CRUD**: create a poll with 3 options (show client validation by trying 1 option, then a duplicate
   option). Edit its title. Delete a poll without votes.
4. **Persistence**: stop uvicorn (Ctrl+C), start it again, reload the page: the new poll is still there.
5. **Voting workflow**: in the private window log in as `bob`, vote in Alice's new poll, see the results
   bar and percentages update.
6. **Rejected actions**:
   - Bob tries to vote again: run in DevTools console
     `fetch("http://localhost:8000/api/polls/<id>/vote", {method:"POST", headers:{"Content-Type":"application/json", Authorization:"Bearer " + localStorage.polls_token}, body: JSON.stringify({option_id: <option id>})}).then(r => r.json()).then(console.log)`
     → `409 You have already voted in this poll`.
   - Bob opens `poll-form.html?id=<alice poll id>` → "Only the author can edit this poll"; the same PATCH via
     Swagger UI returns **403**.
   - Alice opens the edit form: options are disabled with an explanation (poll has votes). Delete button is
     hidden; the API returns **409** if called directly.
   - Alice closes the poll; Bob's vote form disappears; a direct POST returns **409 Voting is closed**.

## 7–13 min: Each member explains their part (about 1.5 min each)

### Aidabol Karimov: database
- Four tables and their relations (`docs/erd.md`), why `options` has `ON DELETE CASCADE` but `votes.poll_id`
  has `ON DELETE RESTRICT`.
- `UNIQUE(user_id, poll_id)` = one vote per user per poll, enforced by PostgreSQL.
- Composite foreign key `votes(option_id, poll_id) → options(id, poll_id)` guarantees the option belongs to
  the poll.
- Alembic migration `alembic/versions/0001_initial_schema.py`; `tests/test_database.py` proves the
  constraints work even without the API and that the migration can be downgraded and re-applied.

### Aslanbek Yelbossynov: backend and business rules
- Layering: `routers/polls.py` only maps HTTP to service calls; rules live in `services/poll_service.py`
  and `services/vote_service.py`; services raise `ConflictError`/`ForbiddenError`, which `main.py` turns into
  409/403 with `{"detail": ...}`.
- Ownership: `_ensure_author()`, user always from the JWT (`dependencies.py`).
- Concurrency: `FOR SHARE` lock in voting, `FOR UPDATE` in close/options/delete, `IntegrityError` → 409.
- Show `tests/test_votes.py::test_concurrent_duplicate_votes_only_one_succeeds`.

### Bakhtiyar Idialov: frontend pages and accessibility
- Nine pages (including About, Privacy and Cookie policy), semantic HTML (`header`, `nav`, `main`, `fieldset/legend`, `label for`), skip link,
  visible focus outline, `aria-live` status regions, `aria-invalid` on wrong fields.
- `poll-form.js`: dynamic 2–5 option inputs, options disabled with an explanation when the poll has votes.
- CSS design tokens with light and dark themes (day/night switch), cards, sliding status tabs,
  responsive breakpoints at 44rem and 30rem (show DevTools mobile view); animations are turned off for users
  who enable "reduce motion".

### Zanggar Ushkempir: API/auth integration and UI states
- `js/api.js`: one wrapper for all requests: adds `Authorization: Bearer`, checks `response.ok`, shows
  backend `detail`, on 401 logs out and redirects to `login.html?next=…`.
- Logout clears the token. Safe rendering with `textContent` (XSS): create a poll titled
  `<img src=x onerror=alert(1)>` and show it is displayed as text.
- Loading / empty / success / error states on every page; README coordination and manual checklist.

## Tracing one browser action end-to-end ("Submit vote")

1. **DOM event**: `poll.js` `voteForm` submit handler reads the checked radio, validates that one is
   selected, disables the button and shows "Submitting your vote…".
2. **HTTP request**: `apiRequest("/polls/7/vote", {method: "POST", body: {option_id: 21}})` sends
   `POST http://localhost:8000/api/polls/7/vote` with `Authorization: Bearer <jwt>` and a JSON body
   (DevTools → Network tab).
3. **FastAPI**: CORS middleware allows the origin; the router `polls.vote` is matched; `VoteCreate`
   (Pydantic) validates `option_id > 0` (otherwise 422); the `CurrentUser` dependency decodes the JWT with
   PyJWT and loads the user (otherwise 401).
4. **Service logic**: `vote_service.cast_vote` → `SELECT … FROM polls WHERE id = 7 FOR SHARE` (404 if
   missing) → closed? (409) → option belongs to the poll? (400) → already voted? (409).
5. **Database**: `INSERT INTO votes …; COMMIT`. PostgreSQL checks the unique constraint and the composite
   foreign key; a violation raises `IntegrityError`, which becomes 409.
6. **Response**: `201 {"id": …, "poll_id": 7, "option_id": 21, "created_at": …}`.
7. **DOM update**: `poll.js` fetches `/polls/7` and `/polls/7/results`, hides the vote form, shows
   "Thank you! Your vote has been recorded." (aria-live) and redraws the results table and bars.

## A real bug we investigated and fixed

**"Submit vote" without choosing an option did nothing.** During the browser integration check we clicked
"Submit vote" without selecting a radio button. The expected message "Please choose an option before voting."
never appeared, and screen-reader users got no feedback at all.

- *Investigation*: we put a breakpoint in the `submit` handler in `poll.js`; it was never reached. The radio
  inputs are created with `required`, so the browser's built-in validation cancelled the submit event before our
  code ran and showed only a small native tooltip (not announced by our `aria-live` region and styled
  differently on every browser).
- *Fix*: added `novalidate` to `<form id="vote-form">` in `poll.html`, so our own validation runs and writes the
  message into the `aria-live` status region (the same approach the other forms already used).
- *Check*: repeated the browser flow; the message now appears and the first option gets focus.

Smaller bugs from the same session that can be mentioned if there is time:
- `alembic upgrade head` failed with `ModuleNotFoundError: No module named 'app'` because the `alembic`
  command does not put the project folder on `sys.path`. Fixed with `prepend_sys_path = .` in `alembic.ini`.
- With two empty option fields the form showed "Option texts must not be empty." twice; messages are now
  de-duplicated with a `Set` in `poll-form.js`.
- Rounding: Python's `round(6.25, 1)` gives `6.2` (banker's rounding). `_percentage()` uses
  `Decimal.quantize(..., ROUND_HALF_UP)` so the API returns `6.3`; `test_percentage_rounds_half_up` covers it.

## 13–15 min: Questions

Likely questions and where to look:
- "Where is the user id taken from?" → `app/dependencies.py`, never from the request body
  (`test_author_id_from_body_is_ignored`).
- "Why can the title be edited after votes but not the options?" → README, Business rules.
- "How do tests avoid touching the real database?" → `tests/conftest.py` (`TEST_DATABASE_URL`, guard against
  using the same URL, Alembic upgrade, `TRUNCATE` per test).
- "What happens when the token expires?" → backend 401, `api.js` logs out and redirects to login.
