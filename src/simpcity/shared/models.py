from dataclasses import dataclass
from datetime import datetime
from pathlib import Path


@dataclass(frozen=True)
class Creator:
    id: int
    name: str
    path: Path
    url: str
    content_url: str | None = None

@dataclass(frozen=True)
class Author:
    id: int
    name: str
    url: str

@dataclass(frozen=True)
class Post:
    id: int
    author_id: int
    posted: datetime
    url: str
