"""Fill the development database with demo data.

Usage (from the project root, after `alembic upgrade head`):
    python -m scripts.seed

Demo accounts (DEMO ONLY, never use these passwords anywhere real), all with password "password123":
    alice, bob, carol, dave, emma, farid, gulnara, timur

Running it again resets the demo data: all existing rows are deleted first.
"""

from datetime import datetime, timedelta, timezone

from sqlalchemy import text

from app.database import SessionLocal
from app.models import Option, Poll, User, Vote
from app.security import hash_password

DEMO_PASSWORD = "password123"
USERNAMES = ["alice", "bob", "carol", "dave", "emma", "farid", "gulnara", "timur"]

# Each poll: author, title, description, options, votes per option (same order as options),
# age (how long ago it was created) and its closing state.
# "closes_in" in hours: positive = closes automatically in the future, negative = already expired.
POLLS = [
    {
        "author": "alice",
        "title": "Where should the team have lunch on Friday?",
        "description": "We will book a table for 12 people. Vote by Thursday evening.",
        "options": ["Pizza place", "Sushi bar", "Salad bar", "Burger house"],
        "votes": [2, 3, 1, 1],
        "age_hours": 5,
        "closes_in": 72,
    },
    {
        "author": "bob",
        "title": "Best time for the weekly sync meeting",
        "description": "The meeting takes about 30 minutes. Pick the slot that works best for you.",
        "options": ["Monday 10:00", "Wednesday 14:00", "Friday 11:00"],
        "votes": [1, 4, 2],
        "age_hours": 30,
    },
    {
        "author": "carol",
        "title": "Should the community library open on Sundays?",
        "description": "Opening on Sundays would mean shorter hours on Monday mornings.",
        "options": ["Yes", "No"],
        "votes": [5, 2],
        "age_hours": 50,
    },
    {
        "author": "emma",
        "title": "Which club should get a room in the new student center?",
        "options": ["Chess club", "Robotics club", "Film club", "Debate club", "Music club"],
        "votes": [1, 3, 1, 1, 2],
        "age_hours": 8,
        "closes_in": 10,  # shows the "Closing soon" badge
    },
    {
        "author": "farid",
        "title": "Theme for the spring charity fair",
        "description": "All money raised goes to the city animal shelter.",
        "options": ["Retro 80s", "Around the world", "Garden party"],
        "votes": [2, 4, 1],
        "age_hours": 72,
        "closes_in": 96,
    },
    {
        "author": "gulnara",
        "title": "Which language should our evening course offer next term?",
        "options": ["Spanish", "Japanese", "German", "Korean"],
        "votes": [2, 1, 1, 3],
        "age_hours": 20,
    },
    {
        "author": "timur",
        "title": "Do you prefer online or in-person workshops?",
        "description": "We want to plan next semester's workshop format.",
        "options": ["Online", "In person", "Hybrid"],
        "votes": [1, 2, 4],
        "age_hours": 3,
    },
    {
        "author": "dave",
        "title": "New name for the neighbourhood newsletter",
        "options": ["The Corner", "Street Talk", "Our Block Weekly"],
        "votes": [3, 1, 2],
        "age_hours": 100,
        "closes_in": 30,
    },
    {
        "author": "alice",
        "title": "Pick a colour for the new community logo",
        "description": "This poll is closed. Navy won and is used in the new logo.",
        "options": ["Navy", "Dark green", "Charcoal"],
        "votes": [4, 1, 2],
        "age_hours": 240,
        "closed": True,
    },
    {
        "author": "bob",
        "title": "Theme for last month's movie night",
        "options": ["Comedy", "Documentary", "Sci-fi"],
        "votes": [2, 1, 3],
        "age_hours": 400,
        "closes_in": -48,  # closed automatically
    },
    {
        "author": "emma",
        "title": "Which day works best for the volunteer park clean-up?",
        "description": "Gloves and bags will be provided. The clean-up takes about two hours.",
        "options": ["Saturday morning", "Saturday afternoon", "Sunday morning"],
        "votes": [3, 1, 2],
        "age_hours": 300,
        "closes_in": -24,
    },
    {
        "author": "farid",
        "title": "Should the office switch to a four-day work week trial?",
        "options": ["Yes, for three months", "Yes, for one month", "No"],
        "votes": [4, 2, 1],
        "age_hours": 500,
        "closed": True,
    },
    {
        "author": "gulnara",
        "title": "Favourite study spot on campus",
        "options": ["Main library", "Café on the 1st floor", "Courtyard", "Computer lab"],
        "votes": [3, 2, 2, 0],
        "age_hours": 12,
    },
    {
        "author": "timur",
        "title": "Which board game should we buy for the common room?",
        "description": "Budget is about 40 dollars.",
        "options": ["Catan", "Ticket to Ride", "Codenames", "Carcassonne"],
        "votes": [2, 1, 3, 1],
        "age_hours": 44,
    },
    {
        "author": "dave",
        "title": "Destination for the end-of-year class trip",
        "options": ["Mountains", "Lake resort", "City museum tour"],
        "votes": [4, 2, 1],
        "age_hours": 26,
        "closes_in": 120,
    },
    {
        "author": "carol",
        "title": "Snacks for the next workshop",
        "description": "No votes yet: the author can still change the options or delete it.",
        "options": ["Fruit", "Cookies", "Sandwiches"],
        "votes": [0, 0, 0],
        "age_hours": 1,
    },
    {
        "author": "alice",
        "title": "Should we start a book club?",
        "options": ["Yes, monthly", "Yes, every two weeks", "Not interested"],
        "votes": [0, 0, 0],
        "age_hours": 0.5,
    },
    {
        "author": "bob",
        "title": "Preferred way to receive community announcements",
        "options": ["Notice board", "Group chat", "Website news page"],
        "votes": [1, 5, 1],
        "age_hours": 150,
    },
    {
        "author": "emma",
        "title": "How often should the community garden meet?",
        "options": ["Every week", "Every two weeks", "Once a month"],
        "votes": [2, 3, 1],
        "age_hours": 60,
    },
    {
        "author": "farid",
        "title": "Music genre for the summer outdoor concert",
        "options": ["Jazz", "Pop", "Classical", "Folk"],
        "votes": [3, 2, 1, 1],
        "age_hours": 700,
        "closed": True,
    },
]


def seed() -> None:
    db = SessionLocal()
    try:
        db.execute(text("TRUNCATE votes, options, polls, users RESTART IDENTITY CASCADE"))

        password_hash = hash_password(DEMO_PASSWORD)
        users = {
            name: User(username=name, email=f"{name}@example.com", password_hash=password_hash)
            for name in USERNAMES
        }
        db.add_all(users.values())
        now = datetime.now(timezone.utc)

        vote_count = 0
        for spec in POLLS:
            created = now - timedelta(hours=spec["age_hours"])
            closes_in = spec.get("closes_in")
            poll = Poll(
                author=users[spec["author"]],
                title=spec["title"],
                description=spec.get("description"),
                is_closed=spec.get("closed", False),
                closes_at=now + timedelta(hours=closes_in) if closes_in is not None else None,
                created_at=created,
                updated_at=created,
                options=[Option(text=text, position=i) for i, text in enumerate(spec["options"])],
            )
            db.add(poll)
            db.flush()

            # Hand out the votes: each user votes at most once per poll
            voters = iter(USERNAMES)
            for option, count in zip(poll.options, spec["votes"]):
                for _ in range(count):
                    voter = users[next(voters)]
                    db.add(Vote(user_id=voter.id, poll_id=poll.id, option_id=option.id, created_at=created))
                    vote_count += 1

        db.commit()
        print(f"Seeded {len(users)} users (password: {DEMO_PASSWORD}), {len(POLLS)} polls and {vote_count} votes.")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
