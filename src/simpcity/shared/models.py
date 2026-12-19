from dataclasses import dataclass
from datetime import datetime
from pathlib import Path


@dataclass(frozen=True)
class Creator:
    """
    The creator a thread was made for.
    """
    id: int
    name: str
    path: Path
    url: str
    content_url: str | None = None

@dataclass(frozen=True)
class Author:
    """
    The author of a post inside a creator page.
    """
    id: int
    name: str
    url: str

@dataclass(frozen=True)
class Post:
    """
    A post retrieved from a page in a thread.
    """
    id: int
    author: Author
    posted: datetime
    url: str

@dataclass(frozen=True)
class Download:
    """
    A complete download from a post URL.
    """
    id: str
    post_id: int
    download_url: str
    original_url: str | None
    downloaded_bytes: int
    time_taken: float | int
