"""Business logic for polls, options, closure and results."""

from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import and_, delete, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Option, Poll, User, Vote
from app.schemas.poll import (
    AuthorOut,
    OptionOut,
    OptionResult,
    PollCreate,
    PollDetail,
    PollList,
    PollResults,
    PollSummary,
    PollUpdate,
)
from app.services.exceptions import ConflictError, ForbiddenError, NotFoundError


def _now() -> datetime:
    return datetime.now(timezone.utc)


def is_poll_closed(poll: Poll) -> bool:
    """A poll is closed if the author closed it or its closing time has passed."""
    return poll.is_closed or (poll.closes_at is not None and poll.closes_at <= _now())


def _closed_condition():
    """SQL version of is_poll_closed(), used for the ?status= filter."""
    return or_(Poll.is_closed.is_(True), and_(Poll.closes_at.is_not(None), Poll.closes_at <= func.now()))


def get_poll_or_404(db: Session, poll_id: int, lock: str | None = None) -> Poll:
    """Load a poll, optionally locking its row until the transaction ends.

    lock="share"  - used by voting: many votes may proceed in parallel, but they
                    wait for (and block) closing / option changes / deletion.
    lock="update" - used by author actions that must not race with votes.
    """
    query = select(Poll).where(Poll.id == poll_id)
    if lock == "share":
        query = query.with_for_update(read=True)
    elif lock == "update":
        query = query.with_for_update()
    poll = db.scalar(query)
    if poll is None:
        raise NotFoundError("Poll not found")
    return poll


def _ensure_author(poll: Poll, user: User) -> None:
    if poll.author_id != user.id:
        raise ForbiddenError("Only the poll author can perform this action")


def count_votes(db: Session, poll_id: int) -> int:
    return db.scalar(select(func.count()).select_from(Vote).where(Vote.poll_id == poll_id)) or 0


def list_polls(
    db: Session,
    user: User | None,
    status: str | None = None,
    mine: bool = False,
    search: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> PollList:
    vote_counts = (
        select(Vote.poll_id, func.count().label("total_votes")).group_by(Vote.poll_id).subquery()
    )
    option_counts = (
        select(Option.poll_id, func.count().label("option_count")).group_by(Option.poll_id).subquery()
    )

    filters = []
    if status == "open":
        filters.append(~_closed_condition())
    elif status == "closed":
        filters.append(_closed_condition())
    if mine and user is not None:
        filters.append(Poll.author_id == user.id)
    if search:
        # Escape LIKE wildcards so the search text is matched literally
        escaped = search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        filters.append(Poll.title.ilike(f"%{escaped}%", escape="\\"))

    total = db.scalar(select(func.count()).select_from(Poll).where(*filters)) or 0
    rows = db.execute(
        select(
            Poll,
            User.username,
            func.coalesce(vote_counts.c.total_votes, 0),
            func.coalesce(option_counts.c.option_count, 0),
        )
        .join(User, User.id == Poll.author_id)
        .outerjoin(vote_counts, vote_counts.c.poll_id == Poll.id)
        .outerjoin(option_counts, option_counts.c.poll_id == Poll.id)
        .where(*filters)
        .order_by(Poll.created_at.desc(), Poll.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()

    items = [
        PollSummary(
            id=poll.id,
            title=poll.title,
            description=poll.description,
            author=AuthorOut(id=poll.author_id, username=username),
            is_closed=is_poll_closed(poll),
            closes_at=poll.closes_at,
            created_at=poll.created_at,
            total_votes=total_votes,
            option_count=option_count,
        )
        for poll, username, total_votes, option_count in rows
    ]
    return PollList(items=items, total=total)


def get_poll_detail(db: Session, poll_id: int, user: User | None) -> PollDetail:
    poll = get_poll_or_404(db, poll_id)
    total_votes = count_votes(db, poll.id)
    my_option_id = None
    if user is not None:
        my_option_id = db.scalar(
            select(Vote.option_id).where(Vote.poll_id == poll.id, Vote.user_id == user.id)
        )
    return PollDetail(
        id=poll.id,
        title=poll.title,
        description=poll.description,
        author=AuthorOut(id=poll.author.id, username=poll.author.username),
        is_closed=is_poll_closed(poll),
        closes_at=poll.closes_at,
        created_at=poll.created_at,
        updated_at=poll.updated_at,
        options=[OptionOut(id=o.id, text=o.text, position=o.position) for o in poll.options],
        total_votes=total_votes,
        is_author=user is not None and poll.author_id == user.id,
        has_voted=my_option_id is not None,
        my_option_id=my_option_id,
        options_editable=total_votes == 0,
    )


def create_poll(db: Session, user: User, data: PollCreate) -> PollDetail:
    poll = Poll(
        author_id=user.id,
        title=data.title,
        description=data.description,
        closes_at=data.closes_at,
        options=[Option(text=text, position=i) for i, text in enumerate(data.options)],
    )
    db.add(poll)
    db.commit()
    return get_poll_detail(db, poll.id, user)


def update_poll(db: Session, poll_id: int, user: User, data: PollUpdate) -> PollDetail:
    """Edit title/description/closes_at. Allowed even after votes (see README, business rules)."""
    poll = get_poll_or_404(db, poll_id, lock="update")
    _ensure_author(poll, user)
    if is_poll_closed(poll):
        raise ConflictError("A closed poll cannot be edited")

    # Only fields actually sent by the client are changed
    for field in data.model_fields_set:
        setattr(poll, field, getattr(data, field))
    db.commit()
    return get_poll_detail(db, poll.id, user)


def replace_options(db: Session, poll_id: int, user: User, options: list[str]) -> PollDetail:
    poll = get_poll_or_404(db, poll_id, lock="update")
    _ensure_author(poll, user)
    # The row lock above makes this check safe: no vote can be inserted until we commit.
    if count_votes(db, poll.id) > 0:
        raise ConflictError("Options cannot be changed after the first vote")
    if is_poll_closed(poll):
        raise ConflictError("A closed poll cannot be edited")

    db.execute(delete(Option).where(Option.poll_id == poll.id))
    db.add_all(Option(poll_id=poll.id, text=text, position=i) for i, text in enumerate(options))
    db.commit()
    db.refresh(poll)
    return get_poll_detail(db, poll.id, user)


def close_poll(db: Session, poll_id: int, user: User) -> PollDetail:
    poll = get_poll_or_404(db, poll_id, lock="update")
    _ensure_author(poll, user)
    if is_poll_closed(poll):
        raise ConflictError("Poll is already closed")
    poll.is_closed = True
    db.commit()
    return get_poll_detail(db, poll.id, user)


def delete_poll(db: Session, poll_id: int, user: User) -> None:
    poll = get_poll_or_404(db, poll_id, lock="update")
    _ensure_author(poll, user)
    if count_votes(db, poll.id) > 0:
        raise ConflictError("A poll with votes cannot be deleted")
    db.delete(poll)
    try:
        db.commit()
    except IntegrityError:
        # Safety net: votes.poll_id has ON DELETE RESTRICT in the database
        db.rollback()
        raise ConflictError("A poll with votes cannot be deleted") from None


def _percentage(count: int, total: int) -> float:
    if total == 0:
        return 0.0
    # ROUND_HALF_UP so that e.g. 12.25 becomes 12.3 (Python's round() would give 12.2)
    value = Decimal(count * 100) / Decimal(total)
    return float(value.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def get_results(db: Session, poll_id: int) -> PollResults:
    poll = get_poll_or_404(db, poll_id)
    rows = db.execute(
        select(Option.id, Option.text, func.count(Vote.id))
        .outerjoin(Vote, Vote.option_id == Option.id)
        .where(Option.poll_id == poll.id)
        .group_by(Option.id)
        .order_by(Option.position)
    ).all()
    total = sum(count for _, _, count in rows)
    return PollResults(
        poll_id=poll.id,
        total_votes=total,
        is_closed=is_poll_closed(poll),
        results=[
            OptionResult(option_id=oid, text=text, count=count, percentage=_percentage(count, total))
            for oid, text, count in rows
        ],
    )
