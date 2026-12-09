"""Fill the development database with demo data.

Usage (from the project root, after `alembic upgrade head`):
    python -m scripts.seed

Demo accounts (DEMO ONLY, never use these passwords anywhere real):
    alice / password123
    bob   / password123
    carol / password123

Running it again resets the demo data: all existing rows are deleted first.
"""

from datetime import datetime, timedelta, timezone

from sqlalchemy import text

from app.database import SessionLocal
from app.models import Option, Poll, User, Vote
from app.security import hash_password

DEMO_PASSWORD = "password123"


def make_poll(author: User, title: str, options: list[str], **fields) -> Poll:
    return Poll(
        author=author,
        title=title,
        options=[Option(text=text, position=i) for i, text in enumerate(options)],
        **fields,
    )


def seed() -> None:
    db = SessionLocal()
    try:
        db.execute(text("TRUNCATE votes, options, polls, users RESTART IDENTITY CASCADE"))

        password_hash = hash_password(DEMO_PASSWORD)
        alice = User(username="alice", email="alice@example.com", password_hash=password_hash)
        bob = User(username="bob", email="bob@example.com", password_hash=password_hash)
        carol = User(username="carol", email="carol@example.com", password_hash=password_hash)
        now = datetime.now(timezone.utc)

        lunch = make_poll(
            alice,
            "Where should the team have lunch on Friday?",
            ["Pizza place", "Sushi bar", "Salad bar", "Burger house"],
            description="We will book a table for 12 people. Vote by Thursday evening.",
            closes_at=now + timedelta(days=3),
        )
        meeting = make_poll(
            bob,
            "Best time for the weekly sync meeting",
            ["Monday 10:00", "Wednesday 14:00", "Friday 11:00"],
            description="The meeting takes about 30 minutes.",
        )
        library = make_poll(
            carol,
            "Should the community library open on Sundays?",
            ["Yes", "No"],
        )
        logo = make_poll(
            alice,
            "Pick a colour for the new community logo",
            ["Navy", "Dark green", "Charcoal"],
            description="This poll is already closed.",
            is_closed=True,
        )
        expired = make_poll(
            bob,
            "Theme for last month's movie night",
            ["Comedy", "Documentary", "Sci-fi"],
            closes_at=now - timedelta(days=2),  # closed automatically
        )
        draft = make_poll(
            carol,
            "Snacks for the next workshop",
            ["Fruit", "Cookies"],
            description="No votes yet: the author can still change the options or delete it.",
        )

        db.add_all([alice, bob, carol, lunch, meeting, library, logo, expired, draft])
        db.flush()

        def vote(user: User, poll: Poll, option_index: int) -> Vote:
            return Vote(user_id=user.id, poll_id=poll.id, option_id=poll.options[option_index].id)

        db.add_all(
            [
                vote(bob, lunch, 1),
                vote(carol, lunch, 1),
                vote(alice, lunch, 0),
                vote(alice, meeting, 1),
                vote(carol, meeting, 1),
                vote(alice, logo, 0),
                vote(bob, logo, 2),
                vote(carol, logo, 0),
                vote(alice, expired, 2),
                vote(carol, expired, 1),
            ]
        )
        db.commit()
        print("Seeded 3 users (password: password123), 6 polls and 10 votes.")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
