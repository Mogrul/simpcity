from dataclasses import dataclass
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
    url: str

@dataclass(frozen=True)
class Post:
    id: int
    url: str
    posted: datetime
    author: Author
    path: Path

class EventType:
    @dataclass(frozen=True)
    class DownloadSuccess:
        file_id: str
        file_path: Path
        creator: Creator
        post: Post
        downloaded_bytes: int
        time_taken: float | int
        download_url: str
        original_url: str