from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Option, User, Vote
from app.services.exceptions import BadRequestError, ConflictError
from app.services.poll_service import get_poll_or_404, is_poll_closed


def cast_vote(db: Session, poll_id: int, user: User, option_id: int) -> Vote:
    # Shared lock: concurrent votes are fine, but closing / editing options /
    # deleting the poll must wait until this transaction finishes.
    poll = get_poll_or_404(db, poll_id, lock="share")
    if is_poll_closed(poll):
        raise ConflictError("Voting is closed for this poll")

    option_in_poll = db.scalar(
        select(Option.id).where(Option.id == option_id, Option.poll_id == poll.id)
    )
    if option_in_poll is None:
        raise BadRequestError("Option does not belong to this poll")

    already_voted = db.scalar(select(Vote.id).where(Vote.poll_id == poll.id, Vote.user_id == user.id))
    if already_voted is not None:
        raise ConflictError("You have already voted in this poll")

    vote = Vote(user_id=user.id, poll_id=poll.id, option_id=option_id)
    db.add(vote)
    try:
        db.commit()
    except IntegrityError:
        # Two simultaneous requests from the same user can both pass the check above;
        # UNIQUE(user_id, poll_id) lets only one of them be inserted.
        db.rollback()
        raise ConflictError("You have already voted in this poll") from None
    db.refresh(vote)
    return vote
