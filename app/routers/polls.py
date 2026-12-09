from typing import Literal

from fastapi import APIRouter, Query, Response, status

from app.dependencies import CurrentUser, DbSession, OptionalUser
from app.schemas.poll import OptionsReplace, PollCreate, PollDetail, PollList, PollResults, PollUpdate
from app.schemas.vote import VoteCreate, VoteOut
from app.services import poll_service, vote_service
from app.services.exceptions import UnauthorizedError

router = APIRouter(prefix="/api/polls", tags=["polls"])


@router.get("", response_model=PollList)
def list_polls(
    db: DbSession,
    user: OptionalUser,
    status_filter: Literal["open", "closed"] | None = Query(default=None, alias="status"),
    mine: bool = False,
    q: str | None = Query(default=None, max_length=200, description="Search in poll titles"),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    if mine and user is None:
        raise UnauthorizedError("Log in to see your polls")
    return poll_service.list_polls(db, user, status_filter, mine, q.strip() if q else None, limit, offset)


@router.post("", response_model=PollDetail, status_code=status.HTTP_201_CREATED)
def create_poll(data: PollCreate, db: DbSession, user: CurrentUser):
    return poll_service.create_poll(db, user, data)


@router.get("/{poll_id}", response_model=PollDetail)
def get_poll(poll_id: int, db: DbSession, user: OptionalUser):
    return poll_service.get_poll_detail(db, poll_id, user)


@router.patch("/{poll_id}", response_model=PollDetail)
def update_poll(poll_id: int, data: PollUpdate, db: DbSession, user: CurrentUser):
    return poll_service.update_poll(db, poll_id, user, data)


@router.delete("/{poll_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_poll(poll_id: int, db: DbSession, user: CurrentUser):
    poll_service.delete_poll(db, poll_id, user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{poll_id}/close", response_model=PollDetail)
def close_poll(poll_id: int, db: DbSession, user: CurrentUser):
    return poll_service.close_poll(db, poll_id, user)


@router.put("/{poll_id}/options", response_model=PollDetail)
def replace_options(poll_id: int, data: OptionsReplace, db: DbSession, user: CurrentUser):
    return poll_service.replace_options(db, poll_id, user, data.options)


@router.post("/{poll_id}/vote", response_model=VoteOut, status_code=status.HTTP_201_CREATED)
def vote(poll_id: int, data: VoteCreate, db: DbSession, user: CurrentUser):
    return vote_service.cast_vote(db, poll_id, user, data.option_id)


@router.get("/{poll_id}/results", response_model=PollResults)
def results(poll_id: int, db: DbSession):
    return poll_service.get_results(db, poll_id)
