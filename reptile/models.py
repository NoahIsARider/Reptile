"""Row models.

Each model is a flat record: ``to_row()`` returns the dict that goes into
JSONL/CSV, so the two output formats can never drift apart.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, fields
from datetime import datetime, timezone


def from_timestamp(value: int | float | None) -> str:
    """Unix seconds → ISO-8601 UTC, or "" when the value is missing."""
    if not value:
        return ""
    return datetime.fromtimestamp(float(value), tz=timezone.utc).isoformat(timespec="seconds")


class Row:
    """Mixin: dict conversion with a stable field order."""

    def to_row(self) -> dict:
        return asdict(self)

    @classmethod
    def fieldnames(cls) -> list[str]:
        return [field.name for field in fields(cls)]


@dataclass
class Comment(Row):
    rpid: int
    oid: int
    user: str
    mid: int
    sex: str
    sign: str
    location: str
    message: str
    like: int
    created_at: str


@dataclass
class Video(Row):
    bvid: str
    title: str
    author: str
    play: int
    danmaku: int
    pubdate: str
    description: str
    url: str


@dataclass
class Danmaku(Row):
    dmid: str
    time: float
    mode: int
    size: int
    color: str
    created_at: str
    text: str


@dataclass
class Movie(Row):
    rank: int
    title: str
    year: str
    country: str
    genres: str
    director: str
    score: float
    votes: int
    quote: str
    url: str
