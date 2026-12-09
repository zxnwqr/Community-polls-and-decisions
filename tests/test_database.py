"""Database-level tests: the business rules hold even if the service layer is bypassed."""

import pytest
from alembic import command
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError

from app.database import engine
from app.models import Option, Poll, User, Vote
from tests.conftest import alembic_config


@pytest.fixture
def poll_with_vote(db):
    user = User(username="dbuser", email="dbuser@example.com", password_hash="x")
    poll = Poll(author=user, title="DB poll", options=[Option(text="A", position=0), Option(text="B", position=1)])
    other = Poll(author=user, title="Other poll", options=[Option(text="X", position=0), Option(text="Y", position=1)])
    db.add_all([poll, other])
    db.flush()
    db.add(Vote(user_id=user.id, poll_id=poll.id, option_id=poll.options[0].id))
    db.commit()
    return user, poll, other


def test_unique_vote_per_user_per_poll(db, poll_with_vote):
    user, poll, _ = poll_with_vote
    db.add(Vote(user_id=user.id, poll_id=poll.id, option_id=poll.options[1].id))
    with pytest.raises(IntegrityError, match="uq_votes_user_id_poll_id"):
        db.commit()


def test_vote_option_must_belong_to_poll(db, poll_with_vote):
    _, poll, other = poll_with_vote
    voter = User(username="voter", email="voter@example.com", password_hash="x")
    db.add(voter)
    db.flush()
    db.add(Vote(user_id=voter.id, poll_id=poll.id, option_id=other.options[0].id))
    with pytest.raises(IntegrityError, match="fk_votes_option_poll_options"):
        db.commit()


def test_poll_with_votes_cannot_be_deleted_in_db(db, poll_with_vote):
    _, poll, _ = poll_with_vote
    with pytest.raises(IntegrityError):
        db.execute(text("DELETE FROM polls WHERE id = :id"), {"id": poll.id})


def test_deleting_poll_cascades_options(db, poll_with_vote):
    _, _, other = poll_with_vote
    db.execute(text("DELETE FROM polls WHERE id = :id"), {"id": other.id})
    db.commit()
    remaining = db.scalar(text("SELECT count(*) FROM options WHERE poll_id = :id"), {"id": other.id})
    assert remaining == 0


def test_option_text_unique_within_poll(db, poll_with_vote):
    _, poll, _ = poll_with_vote
    db.add(Option(poll_id=poll.id, text="A", position=5))
    with pytest.raises(IntegrityError, match="uq_options_poll_id_text"):
        db.commit()


def test_title_length_check_constraint(db, poll_with_vote):
    user, _, _ = poll_with_vote
    db.add(Poll(author_id=user.id, title="ab"))
    with pytest.raises(IntegrityError, match="ck_polls_title_length"):
        db.commit()


def test_migrations_downgrade_and_upgrade():
    config = alembic_config()
    command.downgrade(config, "base")
    assert "polls" not in inspect(engine).get_table_names()
    command.upgrade(config, "head")
    assert {"users", "polls", "options", "votes"} <= set(inspect(engine).get_table_names())
