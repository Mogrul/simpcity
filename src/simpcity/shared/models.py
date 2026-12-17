from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path


@dataclass(frozen=True)
class Creator:
    id: int
    name: str
    path: Path
    url: str

@dataclass(frozen=True)
class Author:
    id: int
    name: str

@dataclass(frozen=True)
class Post:
    id: int
    url: str
    path: Path
    author: Author
    posted: datetime
    urls: tuple[str, ...]
    text: str = field(repr=False)

class Events:
    @dataclass(frozen=True)
    class DownloadEvent:
        creator: Creator
        post: Post
        original_url: str
        download_url: str
        destination: Path
        time_taken: float | int
        downloaded_bytes: int