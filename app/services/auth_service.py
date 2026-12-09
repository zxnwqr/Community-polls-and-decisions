from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import User
from app.schemas.auth import LoginRequest, RegisterRequest
from app.security import create_access_token, decode_access_token, hash_password, verify_password
from app.services.exceptions import ConflictError, UnauthorizedError


def register_user(db: Session, data: RegisterRequest) -> User:
    existing = db.scalar(
        select(User).where(
            or_(func.lower(User.username) == data.username.lower(), User.email == data.email)
        )
    )
    if existing is not None:
        field = "Username" if existing.username.lower() == data.username.lower() else "Email"
        raise ConflictError(f"{field} is already registered")

    user = User(
        username=data.username,
        email=data.email,
        password_hash=hash_password(data.password),
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        # Two registrations with the same username/email at the same moment
        db.rollback()
        raise ConflictError("Username or email is already registered") from None
    db.refresh(user)
    return user


def login_user(db: Session, data: LoginRequest) -> tuple[User, str]:
    user = db.scalar(select(User).where(func.lower(User.username) == data.username.lower()))
    # Same message for unknown user and wrong password, so usernames cannot be probed
    if user is None or not verify_password(data.password, user.password_hash):
        raise UnauthorizedError("Incorrect username or password")
    return user, create_access_token(user.id)


def get_user_from_token(db: Session, token: str) -> User:
    user_id = decode_access_token(token)
    user = db.get(User, user_id) if user_id is not None else None
    if user is None:
        raise UnauthorizedError("Invalid or expired token")
    return user
