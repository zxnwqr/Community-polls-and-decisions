"""Initial schema: users, polls, options, votes

Revision ID: 0001
Revises:
Create Date: 2026-12-09
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("username", sa.String(50), nullable=False),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_users"),
        sa.UniqueConstraint("username", name="uq_users_username"),
        sa.UniqueConstraint("email", name="uq_users_email"),
    )

    op.create_table(
        "polls",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("author_id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("description", sa.String(1000), nullable=True),
        sa.Column("is_closed", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("closes_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_polls"),
        sa.ForeignKeyConstraint(
            ["author_id"], ["users.id"], name="fk_polls_author_id_users", ondelete="RESTRICT"
        ),
        sa.CheckConstraint("char_length(title) BETWEEN 3 AND 200", name="ck_polls_title_length"),
        sa.CheckConstraint(
            "description IS NULL OR char_length(description) <= 1000",
            name="ck_polls_description_length",
        ),
    )
    op.create_index("ix_polls_author_id", "polls", ["author_id"])
    op.create_index("ix_polls_created_at", "polls", ["created_at"])

    op.create_table(
        "options",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("poll_id", sa.Integer(), nullable=False),
        sa.Column("text", sa.String(200), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_options"),
        sa.ForeignKeyConstraint(
            ["poll_id"], ["polls.id"], name="fk_options_poll_id_polls", ondelete="CASCADE"
        ),
        sa.UniqueConstraint("poll_id", "text", name="uq_options_poll_id_text"),
        sa.UniqueConstraint("id", "poll_id", name="uq_options_id_poll_id"),
        sa.CheckConstraint("char_length(text) BETWEEN 1 AND 200", name="ck_options_text_length"),
        sa.CheckConstraint("position >= 0", name="ck_options_position_non_negative"),
    )
    op.create_index("ix_options_poll_id", "options", ["poll_id"])

    op.create_table(
        "votes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("poll_id", sa.Integer(), nullable=False),
        sa.Column("option_id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_votes"),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_votes_user_id_users", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["poll_id"], ["polls.id"], name="fk_votes_poll_id_polls", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["option_id", "poll_id"],
            ["options.id", "options.poll_id"],
            name="fk_votes_option_poll_options",
            ondelete="RESTRICT",
        ),
        sa.UniqueConstraint("user_id", "poll_id", name="uq_votes_user_id_poll_id"),
    )
    op.create_index("ix_votes_poll_id", "votes", ["poll_id"])
    op.create_index("ix_votes_option_id", "votes", ["option_id"])


def downgrade() -> None:
    op.drop_table("votes")
    op.drop_table("options")
    op.drop_table("polls")
    op.drop_table("users")
