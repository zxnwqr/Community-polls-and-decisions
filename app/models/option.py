from sqlalchemy import CheckConstraint, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class Option(Base):
    __tablename__ = "options"
    __table_args__ = (
        UniqueConstraint("poll_id", "text", name="uq_options_poll_id_text"),
        # Target of the composite foreign key from votes: guarantees in the database
        # that a vote's option belongs to the same poll as the vote.
        UniqueConstraint("id", "poll_id", name="uq_options_id_poll_id"),
        CheckConstraint("char_length(text) BETWEEN 1 AND 200", name="text_length"),
        CheckConstraint("position >= 0", name="position_non_negative"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    poll_id: Mapped[int] = mapped_column(ForeignKey("polls.id", ondelete="CASCADE"), index=True)
    text: Mapped[str] = mapped_column(String(200))
    position: Mapped[int]

    poll: Mapped["Poll"] = relationship(back_populates="options")  # noqa: F821
