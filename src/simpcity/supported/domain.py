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
        """
        Adds a URL to the domain and attempts to download it.

        :param creator: The creator the thread was made for.
        :param post: The post belonging to the URL.
        :param post_path: The path belonging to the post.
        :param url: The URL from the post.
        :return:
        """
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
        """
        Handles individual files from the domain.

        :param creator: The creator the thread was made for.
        :param post: The post belonging to the URL.
        :param post_path: The path belonging to the post.
        :param url: The URL to download the file from.
        :param original_url: The original URL from the post.
        :param album_index: If in an album, the index of the file within it.
        :return:
        """
        pass

    async def _album(
            self,
            creator: Creator,
            post: Post,
            post_path: Path,
            url: str,
    ) -> None:
        """
        Handles albums from the domain.

        :param creator: The creator the thread was made for.
        :param post: The post belonging to the URL.
        :param post_path: The path belonging to the post.
        :param url: The URL to download the album from.
        :return:
        """
        pass

    def _log_download(
            self,
            creator: Creator,
            post: Post,
            destination: Path,
            time_taken: float | int,
            downloaded_bytes: int,
    ) -> None:
        """
        When a download completes successfully, logs a message to terminal.

        :param creator: The creator the thread was made for.
        :param post: The post belonging to the URL.
        :param destination: The path belonging to the downloaded file.
        :param time_taken: The time taken to download the file.
        :param downloaded_bytes: The number of bytes downloaded.
        :return:
        """
        self._logger.info(
            f"{creator.name} | "
            f"{format_bytes(downloaded_bytes)} | "
            f"{format_duration(time_taken)} | "
            f"{destination.name} | "
            f"{post.url}"
        )