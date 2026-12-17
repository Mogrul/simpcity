import asyncio
import logging

from simpcity.core.database import Database
from simpcity.core.network import Network
from simpcity.core.task_manager import TaskManager
from simpcity.shared.models import Creator, Post, Events
from simpcity.shared.util import format_bytes, format_duration


class Domain:
    def __init__(
            self,
            name: str,
            task_manager: TaskManager,
            network: Network,
            database: Database,
            threads: int = 5,
    ):
        self._logger = logging.getLogger(name)
        self._task_manager = task_manager
        self._network = network
        self._database = database
        self._semaphore = asyncio.Semaphore(threads)

    async def add_url(
            self,
            creator: Creator,
            post: Post,
            url: str,
            index: int,
    ) -> None:
        pass

    async def _item(
            self,
            creator: Creator,
            post: Post,
            url: str,
            index: int,
            original_url: str | None = None,
            item_index: int = 0,
    ) -> None:
        pass

    async def _items(
            self,
            creator: Creator,
            post: Post,
            url: str,
            index: int,
    ) -> None:
        pass

    async def _complete(self, event: Events.DownloadEvent) -> None:
        self._logger.info(
            f"{format_bytes(event.downloaded_bytes)} | "
            f"{format_duration(event.time_taken)} | "
            f"{event.destination.name} | "
            f"{event.original_url}"
        )
        download_id = event.destination.with_suffix("").name.split(" ")[-1]

        await self._database.add_download(
            download_id=download_id,
            destination=event.destination,
            original_url=event.original_url,
            download_url=event.download_url,
            time_taken=event.time_taken,
            downloaded_bytes=event.downloaded_bytes,
            post_id=event.post.id,
        )