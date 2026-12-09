"""Import every model here so Alembic and SQLAlchemy see all tables."""

from app.models.base import Base
from app.models.option import Option
from app.models.poll import Poll
from app.models.user import User
from app.models.vote import Vote

__all__ = ["Base", "Option", "Poll", "User", "Vote"]
