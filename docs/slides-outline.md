# Slides outline (PowerPoint)

Style: light gray background, white cards, one indigo accent (same as the website). About 13 slides.

1. **Title**
   - Community Polls and Decisions
   - CSS 225 Web Programming Fundamentals, final project, topic #24
   - Team: Aidabol Karimov, Aslanbek Yelbossynov, Bakhtiyar Idialov, Zanggar Ushkempir

2. **Problem and goal**
   - Communities need a quick, fair way to decide: one person, one vote
   - Goal: create polls, vote once, close, see transparent results

3. **Features**
   - Register / log in / log out
   - Poll CRUD with 2–5 options, search and filters, "My polls"
   - Voting, manual and automatic closing, results with counts and percentages

4. **Business rules**
   - One vote per user per poll
   - No voting after closing
   - Options freeze after the first vote (title/description stay editable)
   - Delete only without votes; only the author manages the poll
   - Enforced in backend AND database

5. **Tech stack**
   - Frontend: HTML, CSS, vanilla JS (Fetch, async/await)
   - Backend: FastAPI, Pydantic v2, SQLAlchemy 2, Alembic
   - Database: PostgreSQL; Security: JWT (PyJWT), Argon2

6. **Architecture**
   - Diagram: Browser → FastAPI (routers → services → models) → PostgreSQL
   - Why services: business logic separated from HTTP, easy to test

7. **Database (ERD)**
   - Image `docs/erd.svg`
   - UNIQUE(user_id, poll_id), composite FK for option ↔ poll, CASCADE vs RESTRICT

8. **API**
   - Table of main endpoints and status codes (201, 204, 401, 403, 404, 409, 422)
   - Uniform `{"detail": "..."}` errors

9. **Security**
   - Argon2 password hashes, JWT verified by a FastAPI dependency
   - User id only from the token, ownership checks → 403
   - Secrets in `.env` (not in Git), CORS, XSS-safe rendering with `textContent`

10. **Frontend and accessibility**
    - Screenshots: poll list, poll page with results, form with locked options (mobile and desktop)
    - Labels, keyboard navigation, focus outline, aria-live messages, contrast

11. **Testing**
    - pytest + TestClient on a separate PostgreSQL database
    - Number of tests and the main scenarios; screenshot of `pytest -v` output
    - Concurrency test: 8 parallel votes → exactly one 201

12. **Bug we fixed and lessons learned**
    - Vote form bug: native `required` validation hid our aria-live message → fixed with `novalidate`
    - Double-vote race handled by UNIQUE constraint → 409; rounding with ROUND_HALF_UP
    - Lessons: enforce rules in the database, test edge cases, keep logic out of routers

13. **Demo and questions**
    - Live demo checklist; thank you
