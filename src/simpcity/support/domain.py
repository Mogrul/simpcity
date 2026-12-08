import asyncio
import logging
from pathlib import Path

from simpcity.core.events import Events
from simpcity.core.network import Network
from simpcity.core.tasks import Tasks
from simpcity.shared.metaclasses import SingletonMeta
from simpcity.shared.models import Post, Creator
from simpcity.shared.util import format_bytes, format_duration


class Domain(metaclass=SingletonMeta):
    def __init__(self, name: str, threads: int = 5):
        self._logger = logging.getLogger(name)
        self._semaphore = asyncio.Semaphore(threads)
        self._network = Network()
        self._tasks = Tasks()
        self._events = Events()

    async def add_url(
            self,
            url: str,
            creator: Creator,
            post: Post,
    ) -> None:
        pass

    async def _file(
            self,
            url: str,
            creator: Creator,
            post: Post,
            original_url: str | None = None,
            index: int = 0,
    ) -> None:
        pass

    async def _album(
            self,
            url: str,
            creator: Creator,
            post: Post,
    ) -> None:
        pass

    def _log_download(
            self,
            file_path: Path,
            downloaded_bytes: int,
            time_taken: float | int,
    ) -> None:
        file_path_string = (
            file_path.parent.parent.parent.name + "/" +
            file_path.parent.parent.name + "/" +
            file_path.parent.name + "/" +
            file_path.name
        )

        self._logger.info(
            f"{format_bytes(downloaded_bytes):<9} ┃ "
            f"{format_duration(time_taken):<7} ┃ "
            f"{file_path_string}"
        )