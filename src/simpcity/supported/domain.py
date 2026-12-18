import asyncio
import logging
from pathlib import Path

from simpcity.core.network import Network
from simpcity.core.tasks import Tasks
from simpcity.shared.models import Creator, Post
from simpcity.shared.util import format_bytes, format_duration


class Domain:
    def __init__(
            self,
            name: str,
            network: Network,
            tasks: Tasks,
            threads: int = 5,
    ):
        self._logger = logging.getLogger(name)
        self._semaphore = asyncio.Semaphore(threads)
        self._network = network
        self._tasks = tasks

    async def add_url(
            self,
            creator: Creator,
            post: Post,
            post_path: Path,
            url: str,
    ) -> None:
        pass

    async def _file(
            self,
            creator: Creator,
            post: Post,
            post_path: Path,
            url: str,
            original_url: str | None = None,
            album_index: int = 0,
    ) -> None:
        pass

    async def _album(
            self,
            creator: Creator,
            post: Post,
            post_path: Path,
            url: str,
    ) -> None:
        pass

    def _log_download(
            self,
            creator: Creator,
            post: Post,
            destination: Path,
            time_taken: float | int,
            downloaded_bytes: int,
    ) -> None:
        self._logger.info(
            f"{creator.name} | "
            f"{format_bytes(downloaded_bytes)} | "
            f"{format_duration(time_taken)} | "
            f"{destination.name} | "
            f"{post.url}"
        )