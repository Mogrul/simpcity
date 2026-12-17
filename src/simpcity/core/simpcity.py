import asyncio
import logging
from datetime import datetime
from pathlib import Path

from bs4 import BeautifulSoup

from simpcity.core.network import Network
from simpcity.core.tasks import Tasks
from simpcity.shared.models import Creator, Author, Post


class SimpCity:
    def __init__(
            self,
            tasks: Tasks,
            network: Network,
            download_folder: Path,
            creators: set[Creator]
    ):
        self._logger = logging.getLogger("simpcity")
        self._tasks = tasks
        self._network = network
        self._download_folder = download_folder
        self._creators = creators
        self._lock = asyncio.Lock()

        self._authors: dict[int, Author] = {}

    async def run(self) -> None:
        """
        Creates a task for every creator to be downloaded.
        :return:
        """
        await self._tasks.execute_all([
            self._handle_creator(creator)
            for creator in self._creators
        ])

    async def _handle_creator(self, creator: Creator) -> None:
        """
        The task executed for every creator, gets all pages and submits them for download.

        :param creator: The creator to download.
        :return:
        """
        page = await self._network.get_page(creator.url)

        if page is None:
            return

        # get max page num
        if (
                not (main_nav := page.select_one("ul.pageNav-main"))
            or not (navs := main_nav.select("li.pageNav-page"))
        ):
            self._logger.error("OH NO 1")
            max_page_num = 1

        else:
            try:
                max_page_num = int(navs[-1].text)

            except (AttributeError, IndexError):
                self._logger.error("OH NO")
                max_page_num = 1

        posts = await self._parse_page(creator, page)

    async def _parse_page(self, creator: Creator, page: BeautifulSoup) -> dict[Post, tuple[str, ...]] | None:
        post_items = page.select("article.message--post")

        if not post_items:
            return None

        posts = {}
        for post_item in post_items:
            # get author details
            if (
                    not (username_item := post_item.select_one("a.username"))
                or not (author_name := username_item.get_text())
                or not isinstance(author_name, str)
                or not (author_id_str := username_item.get("data-user-id"))
                or not isinstance(author_id_str, str)
            ):
                continue

            try:
                author_id = int(author_id_str)

            except AttributeError:
                continue

            author_url = f"https://simpcity.cr/members/{author_name.lower()}.{author_id}"

            author = Author(
                id=author_id,
                name=author_name,
                url=author_url,
            )

            async with self._lock:
                if author_id not in self._authors:
                    self._authors[author_id] = author

            # Get post details
            if (
                    not (time_item := post_item.select_one("time.u-dt"))
                or not (timestamp_str := time_item.get("data-timestamp"))
                or not isinstance(timestamp_str, str)
            ):
                continue

            try:
                posted = datetime.fromtimestamp(int(timestamp_str))

            except (AttributeError, ValueError):
                continue

            if (
                    not (post_id_str := post_item.get("data-content"))
                or not isinstance(post_id_str, str)
            ):
                continue

            try:
                post_id = int(post_id_str.split("-")[-1])

            except (AttributeError, ValueError):
                continue

            post_path = creator.path / posted.strftime("%Y/%m - %B")
            post_url = f"https://simpcity.cr/posts/{post_id}"

            post = Post(
                id=post_id,
                author_id=author_id,
                posted=posted,
                path=post_path,
                url=post_url,
            )

            # get external urls
            urls = set()

            for external_item in post_item.select("a.link--external"):
                href = external_item.get("href")

                if not href or not isinstance(href, str):
                    continue

                if (
                        "https://goonbox.cr/" in href
                    and (img := external_item.select_one("img"))
                    and (src := img.get("src"))
                    and isinstance(src, str)
                    and not "/panda/" in src
                ):
                    href = src.replace(".md", "")

                urls.add(href)

            if not urls:
                continue

            # finalise
            posts[post] = tuple(urls)

        if not posts:
            return None

        else:
            self._logger.info(posts)
            return posts
