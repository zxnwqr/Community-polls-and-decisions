"""Authentication dependencies. The current user always comes from the JWT, never from the request body."""

from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.services.auth_service import get_user_from_token
from app.services.exceptions import UnauthorizedError

# auto_error=False so we can return our own clean 401 message
bearer_scheme = HTTPBearer(auto_error=False)

DbSession = Annotated[Session, Depends(get_db)]
Credentials = Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)]


def get_current_user(db: DbSession, credentials: Credentials) -> User:
    if credentials is None:
        raise UnauthorizedError("Not authenticated")
    return get_user_from_token(db, credentials.credentials)


def get_optional_user(db: DbSession, credentials: Credentials) -> User | None:
    """For public endpoints that show extra data (has_voted, is_author) to logged-in users.

    No token -> anonymous. A token that is present but invalid still gives 401,
    so the frontend notices an expired session.
    """
    if credentials is None:
        return None
    return get_user_from_token(db, credentials.credentials)


CurrentUser = Annotated[User, Depends(get_current_user)]
OptionalUser = Annotated[User | None, Depends(get_optional_user)]
