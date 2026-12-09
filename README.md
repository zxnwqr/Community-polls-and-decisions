# Community Polls and Decisions

Final project for **CSS 225 Web Programming Fundamentals**, topic #24 "Community Polls and Decisions".

A small web application where registered users create polls with 2–5 options, vote once per poll,
close their polls and see results with vote counts and percentages. All data lives in PostgreSQL and is
served by a FastAPI backend; the frontend is plain HTML, CSS and JavaScript.

## Features

- Registration, login and logout (JWT, Argon2 password hashing)
- Poll list as cards with live search by title (as you type), sliding All / Open / Closed tabs and pagination
- "My polls" page
- Create, view, edit and delete polls; 2–5 options added and removed dynamically in the form
- Voting (one vote per user per poll) with large answer tiles; the user's own choice is highlighted
- Manual closing by the author and automatic closing at an optional `closes_at` time
- Results with counts, percentages (1 decimal), animated bars and a "Leading" / "Winner" badge
- Status badges (Open, Closing soon, Closed), relative times ("3 hours ago", "closes in 2 days"), copy-link button
- Loading (skeleton cards), empty, success (toast) and error states on every page; backend error messages are shown to the user
- Day / night mode switch (follows the system theme until the user chooses)
- About us, Privacy policy and Cookie policy pages linked from the footer
- Responsive, accessible design without frameworks or a build step

## Business rules

Every rule is enforced by the **backend** (service layer), and where possible also by the **database**.
The UI only mirrors them for a better user experience.

| Rule | Backend (service) | Database |
|---|---|---|
| One vote per user per poll | 409 `You have already voted in this poll` | `UNIQUE(user_id, poll_id)` on `votes` |
| No voting after a poll is closed (manually, or `closes_at` has passed) | 409 `Voting is closed for this poll` | – |
| Option must belong to the poll | 400 `Option does not belong to this poll` | composite FK `votes(option_id, poll_id) → options(id, poll_id)` |
| Options freeze after the first vote | `PUT /options` → 409 | – (checked under a row lock, see below) |
| A poll can be deleted only if it has no votes | `DELETE` → 409 | `votes.poll_id` FK with `ON DELETE RESTRICT` |
| Only the author can update, close or delete a poll | 403 | – |
| 2–5 options, non-empty and unique within a poll | 422 (Pydantic), unique check is case-insensitive | `UNIQUE(poll_id, text)`, `CHECK` on text length |
| Title 3–200 chars, description ≤ 1000 | 422 | `CHECK` constraints |

**Design decision: what can be edited after votes?** Once a poll has at least one vote its options are
frozen, because changing them would change the meaning of existing votes. The author **can still edit the
title, description and closing time** (e.g. to fix a typo or extend the deadline), as long as the poll is
open. A closed poll cannot be edited.

**Concurrency.** Voting runs in one transaction. The poll row is locked with `SELECT … FOR SHARE`, so votes
can run in parallel, but closing, changing options and deleting (which use `FOR UPDATE`) wait for them and
vice versa. If two requests from the same user arrive at the same moment, both may pass the "already
voted?" check, but the `UNIQUE(user_id, poll_id)` constraint lets only one insert succeed. The service
catches the `IntegrityError` and returns a clean 409. This is covered by an automated test that sends 8
parallel votes.

**The user id never comes from the frontend.** The author of a poll and the voter are always taken from the
verified JWT (`get_current_user` dependency).

## Tech stack

| Layer | Technology |
|---|---|
| Frontend | HTML5, CSS3, vanilla JavaScript (ES modules, Fetch API with async/await) |
| Backend | Python 3.11+, FastAPI, Pydantic v2, pydantic-settings |
| Database | PostgreSQL 14+, SQLAlchemy 2.x (typed `Mapped[]` models), Alembic migrations, psycopg 3 |
| Security | PyJWT (HS256 access tokens), argon2-cffi (Argon2id password hashing), CORS |
| Tests | pytest, FastAPI TestClient, separate PostgreSQL test database |

## Architecture

```mermaid
flowchart LR
    B["Browser<br/>HTML + CSS + JS<br/>(frontend/, port 5500)"]
    subgraph API["FastAPI (app/, port 8000)"]
        R["routers/<br/>HTTP, status codes"] --> S["services/<br/>business rules, ownership"]
        S --> M["models/<br/>SQLAlchemy ORM"]
        R -. validates with .-> SC["schemas/<br/>Pydantic v2"]
        D["dependencies.py<br/>JWT → current user"] --> R
    end
    DB[("PostgreSQL<br/>users, polls, options, votes")]
    B -- "fetch() JSON + Bearer token" --> R
    M -- "SQL (psycopg)" --> DB
```

Request flow example (voting): the browser sends `POST /api/polls/7/vote {"option_id": 21}` with the token →
FastAPI validates the body with `VoteCreate` and resolves the user from the JWT → `vote_service.cast_vote`
locks the poll, checks closure, option ownership and duplicates → inserts the vote and commits → the
router returns `201` → `poll.js` reloads the poll and results and updates the DOM.

## Folder structure

```
Community-polls-and-decisions/
├── app/
│   ├── main.py              # FastAPI app, CORS, error handlers, routers
│   ├── config.py            # Settings from .env (pydantic-settings)
│   ├── database.py          # Engine, session factory, get_db dependency
│   ├── security.py          # Argon2 hashing, JWT create/verify
│   ├── dependencies.py      # get_current_user / get_optional_user
│   ├── models/              # SQLAlchemy models: user, poll, option, vote
│   ├── schemas/             # Pydantic request/response models
│   ├── services/            # Business logic (auth, polls, votes) + domain errors
│   └── routers/             # Thin HTTP layer: auth.py, polls.py
├── alembic/                 # Migration environment and versions/
├── alembic.ini
├── frontend/
│   ├── index.html, login.html, register.html, poll.html, poll-form.html, my-polls.html
│   ├── about.html, privacy.html, cookies.html
│   ├── css/style.css
│   └── js/                  # api.js (fetch wrapper), ui.js (helpers), one script per page
├── scripts/seed.py          # Demo data
├── tests/                   # pytest suite (auth, polls, votes, database)
├── docs/                    # ERD, defence plan, slides outline, manual test checklist
├── requirements.txt
├── .env.example
└── README.md
```

## Database design

See [docs/erd.md](docs/erd.md) (Mermaid ERD, constraint list) and [docs/erd.svg](docs/erd.svg).

## Setup (from a clean clone)

### 1. Prerequisites

- Python **3.11 or newer**
- PostgreSQL **14 or newer** running locally (e.g. [Postgres.app](https://postgresapp.com/) on macOS,
  the official installer on Windows, or `sudo apt install postgresql` on Linux)

### 2. Create the two databases

```bash
psql -U postgres -c "CREATE DATABASE polls;"
psql -U postgres -c "CREATE DATABASE polls_test;"
```

`polls` is used by the application, `polls_test` only by the automated tests (its tables are dropped and
recreated on every test run, so never point it at real data).

### 3. Python environment

```bash
git clone https://github.com/zxnwqr/Community-polls-and-decisions.git
cd Community-polls-and-decisions
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 4. Configuration

```bash
cp .env.example .env               # Windows: copy .env.example .env
```

Edit `.env`: put your PostgreSQL user/password into `DATABASE_URL` and `TEST_DATABASE_URL`, and set
`JWT_SECRET_KEY` to a long random value:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

### 5. Create the tables and demo data

```bash
alembic upgrade head
python -m scripts.seed
```

### 6. Run the backend

```bash
uvicorn app.main:app --reload --port 8000
```

API docs (Swagger UI): http://localhost:8000/docs

### 7. Run the frontend

In a second terminal, from the project root:

```bash
python -m http.server 5500 --directory frontend
```

Open **http://localhost:5500** and log in with a demo account. The frontend calls the API at
`http://localhost:8000/api` (see `API_BASE_URL` in `frontend/js/api.js`); the origin
`http://localhost:5500` is allowed by `CORS_ORIGINS` in `.env`.

## Demo accounts

Created by `python -m scripts.seed`. **These passwords are for the local demo only.**

| Username | Password |
|---|---|
| alice, bob, carol, dave, emma, farid, gulnara, timur | password123 |

The seed creates 20 polls and 123 votes: open polls with and without votes, a poll that is "closing soon",
manually closed polls, polls closed automatically by their `closes_at` time, and polls without votes that can
still be edited or deleted. Running the seed again resets the demo data.

## Running the tests

The tests use the separate database from `TEST_DATABASE_URL` (they refuse to run if it equals
`DATABASE_URL`). The schema is rebuilt with the real Alembic migrations at the start of the run and all tables
are truncated before each test.

```bash
pytest -v
```

Covered: registration, login, 401 without/with invalid/expired token, poll creation, validation (1 and 6
options, duplicates, empty, past closing time), 403 for non-authors (edit, options, close, delete), duplicate
vote 409, voting on manually and automatically closed polls, option from another poll 400, options frozen after
votes 409, deletion with votes 409, results counts and percentages (including rounding), 8 concurrent
duplicate votes, database constraints and migration downgrade/upgrade.

## API endpoints

All endpoints are under `/api`. Errors always have the form `{"detail": "message"}`.

| Method | Path | Auth | Description | Success | Errors |
|---|---|---|---|---|---|
| POST | `/auth/register` | – | Create account `{username, email, password}` | 201 | 409 taken, 422 |
| POST | `/auth/login` | – | `{username, password}` → `{access_token, token_type, user}` | 200 | 401, 422 |
| GET | `/auth/me` | required | Current user | 200 | 401 |
| GET | `/polls` | optional | List; query `status=open\|closed`, `mine=true`, `q=<title search>`, `limit`, `offset` | 200 | 401 (`mine` without login), 422 |
| POST | `/polls` | required | Create `{title, description?, closes_at?, options: [2..5 strings]}` | 201 | 401, 422 |
| GET | `/polls/{id}` | optional | Details + options + `has_voted`, `my_option_id`, `is_author`, `options_editable` | 200 | 404 |
| PATCH | `/polls/{id}` | author | Update `title`, `description`, `closes_at` (only sent fields) | 200 | 401, 403, 404, 409 closed, 422 |
| DELETE | `/polls/{id}` | author | Delete a poll without votes | 204 | 401, 403, 404, 409 has votes |
| POST | `/polls/{id}/close` | author | Close the poll | 200 | 401, 403, 404, 409 already closed |
| PUT | `/polls/{id}/options` | author | Replace options `{options: [2..5 strings]}` | 200 | 401, 403, 404, 409 has votes / closed, 422 |
| POST | `/polls/{id}/vote` | required | Vote `{option_id}` | 201 | 400 option not in poll, 401, 404, 409 duplicate / closed, 422 |
| GET | `/polls/{id}/results` | – | `{poll_id, total_votes, is_closed, results: [{option_id, text, count, percentage}]}` | 200 | 404 |
| GET | `/health` | – | Health check | 200 | – |

## Team and contributions

| Member | Responsibility |
|---|---|
| Aidabol Karimov | Database models, relationships, migrations, ERD, database tests |
| Aslanbek Yelbossynov | Backend CRUD, business rules, ownership checks, API tests |
| Bakhtiyar Idialov | Frontend pages, forms, responsive styling, accessibility |
| Zanggar Ushkempir | Frontend API/auth integration, UI states, integration checks, README coordination |

## AI use statement

We used Claude Code (an AI coding assistant) to help generate and review parts of the code, tests and
documentation. Every team member reviewed the generated code, ran the tests and the application, and is able
to explain how their part works and why it was designed this way.

## Known limitations

- No refresh tokens: the access token expires after `ACCESS_TOKEN_EXPIRE_MINUTES` and the user logs in again.
  The token is stored in `localStorage`, which is simple but readable by any script on the page (mitigated by
  never inserting user data with `innerHTML`). Besides the token, `localStorage` only holds the day/night
  display preference; no application data is stored in the browser.
- No password reset, email verification, user profile editing or account deletion.
- A vote cannot be changed or withdrawn.
- Results are visible to everyone at any time (also before voting); there is no "hide results until closed".
- No live updates: results refresh after your own actions or a page reload.
- The 2–5 options rule is enforced in the API, not by a database constraint.
- `closes_at` is compared with the server clock; the UI shows times in the browser's local timezone.
- The frontend API URL is a constant in `frontend/js/api.js`; change it if the backend runs elsewhere.
