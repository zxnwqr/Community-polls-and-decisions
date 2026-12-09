from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, ForeignKeyConstraint, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class Vote(Base):
    __tablename__ = "votes"
    __table_args__ = (
        # Business rule "one vote per user per poll", enforced by the database itself.
        UniqueConstraint("user_id", "poll_id", name="uq_votes_user_id_poll_id"),
        # The option must belong to the voted poll (composite FK to options(id, poll_id)).
        ForeignKeyConstraint(
            ["option_id", "poll_id"],
            ["options.id", "options.poll_id"],
            name="fk_votes_option_poll_options",
            ondelete="RESTRICT",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    # RESTRICT: a poll that has votes cannot be deleted, even by a direct SQL DELETE.
    poll_id: Mapped[int] = mapped_column(ForeignKey("polls.id", ondelete="RESTRICT"), index=True)
    option_id: Mapped[int] = mapped_column(index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
