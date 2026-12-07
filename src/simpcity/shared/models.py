from dataclasses import dataclass
from pathlib import Path

from bs4 import BeautifulSoup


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

class EventType:
    pass