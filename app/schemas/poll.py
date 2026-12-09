from datetime import datetime, timezone

from pydantic import BaseModel, Field, field_validator

MIN_OPTIONS = 2
MAX_OPTIONS = 5


def _clean_title(value: str) -> str:
    value = value.strip()
    if len(value) < 3:
        raise ValueError("Title must be at least 3 characters")
    return value


def _clean_description(value: str | None) -> str | None:
    value = value.strip() if value else None
    return value or None


def _future_closes_at(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    # A datetime without timezone information is interpreted as UTC
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    if value <= datetime.now(timezone.utc):
        raise ValueError("Closing time must be in the future")
    return value


def _clean_options(options: list[str]) -> list[str]:
    """Trim option texts and reject empty or duplicate (case-insensitive) values."""
    cleaned = [text.strip() for text in options]
    if any(not text for text in cleaned):
        raise ValueError("Option text must not be empty")
    if any(len(text) > 200 for text in cleaned):
        raise ValueError("Option text must be at most 200 characters")
    if len({text.casefold() for text in cleaned}) != len(cleaned):
        raise ValueError("Option texts must be unique within a poll")
    return cleaned


class PollCreate(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    description: str | None = Field(default=None, max_length=1000)
    closes_at: datetime | None = None
    options: list[str] = Field(min_length=MIN_OPTIONS, max_length=MAX_OPTIONS)

    _title = field_validator("title")(_clean_title)
    _description = field_validator("description")(_clean_description)
    _closes_at = field_validator("closes_at")(_future_closes_at)
    _options = field_validator("options")(_clean_options)


class PollUpdate(BaseModel):
    """Partial update of poll metadata. Options are changed via PUT /options.

    Only fields present in the request body are changed; sending
    "closes_at": null removes the automatic closing time.
    """

    title: str | None = Field(default=None, min_length=3, max_length=200)
    description: str | None = Field(default=None, max_length=1000)
    closes_at: datetime | None = None

    _description = field_validator("description")(_clean_description)
    _closes_at = field_validator("closes_at")(_future_closes_at)

    @field_validator("title")
    @classmethod
    def _title(cls, value: str | None) -> str:
        if value is None:
            raise ValueError("Title cannot be null")
        return _clean_title(value)


class OptionsReplace(BaseModel):
    options: list[str] = Field(min_length=MIN_OPTIONS, max_length=MAX_OPTIONS)

    _options = field_validator("options")(_clean_options)


class AuthorOut(BaseModel):
    id: int
    username: str


class OptionOut(BaseModel):
    id: int
    text: str
    position: int


class PollSummary(BaseModel):
    id: int
    title: str
    description: str | None
    author: AuthorOut
    is_closed: bool
    closes_at: datetime | None
    created_at: datetime
    total_votes: int
    option_count: int


class PollDetail(BaseModel):
    id: int
    title: str
    description: str | None
    author: AuthorOut
    is_closed: bool
    closes_at: datetime | None
    created_at: datetime
    updated_at: datetime
    options: list[OptionOut]
    total_votes: int
    is_author: bool
    has_voted: bool
    my_option_id: int | None
    # False once the poll has at least one vote ("options freeze")
    options_editable: bool


class PollList(BaseModel):
    items: list[PollSummary]
    total: int


class OptionResult(BaseModel):
    option_id: int
    text: str
    count: int
    percentage: float


class PollResults(BaseModel):
    poll_id: int
    total_votes: int
    is_closed: bool
    results: list[OptionResult]
