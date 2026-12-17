import asyncio
import logging
from pathlib import Path

from simpcity.core.hashing import Hashing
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
            hashing: Hashing,
            threads: int = 5,
    ):
        self._logger = logging.getLogger(name)
        self._network = network
        self._tasks = tasks
        self._hashing = hashing
        self._semaphore = asyncio.Semaphore(threads)

    async def add_url(
            self,
            creator: Creator,
            post: Post,
            url: str,
    ) -> None:
        pass

    async def _file(
            self,
            creator: Creator,
            post: Post,
            url: str,
            original_url: str | None = None,
            album_index: int = 0,
    ) -> None:
        pass

    async def _album(
            self,
            creator: Creator,
            post: Post,
            url: str,
    ) -> None:
        pass

    async def _handle_download_response(
            self,
            response: tuple | None,
            creator: Creator,
            post: Post,
            destination: Path,
            url: str,
            original_url: str,
    ) -> None:
        if response is None:
            return

        time_taken, downloaded_bytes = response
        self._logger.info(
            f"{creator.name} | "
            f"{format_bytes(downloaded_bytes)} | "
            f"{format_duration(time_taken)} | "
            f"{destination.name} | "
            f"{post.url}"
        )

        await self._hashing.check_for_duplicates(creator, destination)