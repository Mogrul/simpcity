import asyncio
import base64
import logging
from datetime import datetime
from urllib.parse import parse_qs, urlparse

from bs4 import BeautifulSoup

from simpcity.core.database import Database
from simpcity.core.event_manager import EventManager
from simpcity.core.network import Network
from simpcity.core.support_manager import SupportManager
from simpcity.core.task_manager import TaskManager
from simpcity.shared.cli import Args
from simpcity.shared.globals import SIMPCITY_SLEEP_INTERVAL
from simpcity.shared.models import Creator, Author, Post


class SimpCity:
    def __init__(
            self,
            args: Args,
            network: Network,
            event_manager: EventManager,
            task_manager: TaskManager,
            database: Database,
    ):
        self._logger = logging.getLogger("simpcity")
        self._network = network
        self._args = args
        self._event_manager = event_manager
        self._task_manager = task_manager
        self._database = database
        self._support_manager = SupportManager(self._task_manager, network, database)

        self._simpcity_semaphore = asyncio.Semaphore(1)

    async def run(self) -> None:
        for creator in self._args.creators:
            await self._database.add_creator(creator)
            await self._task_manager.execute(self._get_creator_pages(creator))

    async def _get_creator_pages(self, creator: Creator) -> None:
        def get_max_page_num() -> int:
            if not page:
                return 1

            if (
                    not (main_nav := page.find("ul", class_="pageNav-main"))
                or not (page_navs := main_nav.select("li.pageNav-page"))
            ):
                return 1

            try:
                return int(page_navs[-1].text)

            except (IndexError, ValueError):
                return 1

        self._logger.info(f"Getting pages for {creator.name}: {creator.url}")

        async with self._simpcity_semaphore:
            page = await self._network.get_page(creator.url)
            self._logger.info(f"Found page 1 for {creator.name}: {creator.url}")

            if not page:
                await asyncio.sleep(SIMPCITY_SLEEP_INTERVAL)
                return

            posts = await self._parse_posts(creator, page, page_url=f"{creator.url}/page-1")
            await self._task_manager.execute(self._support_manager.add_posts(creator, posts))

            max_page_num = get_max_page_num()
            await asyncio.sleep(SIMPCITY_SLEEP_INTERVAL)

            for page_num in range(2, max_page_num + 1):
                url = creator.url + f"/page-{page_num}"
                page = await self._network.get_page(url)

                if not page:
                    await asyncio.sleep(SIMPCITY_SLEEP_INTERVAL)
                    continue

                self._logger.info(f"Found page {page_num} for {creator.name}: {creator.url}")

                posts = await self._parse_posts(creator, page, page_url=url)
                await self._task_manager.execute(self._support_manager.add_posts(creator, posts))

                await asyncio.sleep(SIMPCITY_SLEEP_INTERVAL)

    async def _parse_posts(self, creator: Creator, page: BeautifulSoup, page_url: str) -> set[Post]:
        post_items = page.select("article.message--post")
        posts = set()

        for post_item in post_items:
            avatar_item = post_item.select_one("a.avatar")
            main_item = post_item.select_one("div.message-cell--main")

            if not avatar_item or not main_item:
                self._logger.warning(f"Failed to get a.avatar ot div.message-cell--main in post")
                continue

            # get author details
            if (
                not (href := avatar_item.get("href"))
                or not isinstance(href, str)
            ):
                self._logger.warning(f"Failed to get a.avatar.href in post")
                continue

            try:
                href = href.split("/")[2].split(".")
                author_name = href[0]
                author_id = int(href[1])

            except (IndexError, ValueError):
                self._logger.warning(f"Failed to get a.avatar.href in post")
                continue

            if not author_name or not author_id:
                self._logger.warning(f"Failed to get a.avatar.href in post")
                continue

            author = Author(
                id=author_id,
                name=author_name,
            )

            await self._database.add_author(author)

            # get post details
            if (
                    not (time_item := main_item.select_one("time.u-dt"))
                or not (timestamp_str := time_item.get("data-timestamp"))
                or not isinstance(timestamp_str, str)
            ):
                self._logger.warning(f"Failed to get time.u-dt.data-timestamp in post")
                continue

            try:
                posted = datetime.fromtimestamp(int(timestamp_str))

            except (IndexError, ValueError):
                self._logger.warning(f"Failed to get time.u-dt.data-timestamp in post")
                continue

            if (
                    not (content_item := main_item.select_one("div.message-userContent"))
                or not (post_id_str := content_item.get("data-lb-id"))
                or not isinstance(post_id_str, str)
            ):
                self._logger.warning(f"Failed to get div.message-userContent.data-lb-id in post")
                continue

            try:
                post_id = int(post_id_str.split("-")[-1])

            except (IndexError, ValueError):
                self._logger.warning(f"Failed to get div.message-userContent.data-lb-id in post")
                continue

            path = creator.path / posted.strftime("%Y/%m - %B")
            url = creator.url + f"/post-{post_id}"

            # get external urls and iframes
            urls = set()

            for external_item in main_item.select("a.link--external"):
                href = external_item.get("href")

                if not isinstance(href, str):
                    continue

                if (
                        "goonbox.cr" in href
                    and (img := external_item.select_one("img"))
                    and (src := img.get("src"))
                    and isinstance(src, str)
                    and "/panda/" not in src
                ):
                    href = src.replace(".md", "")

                if "/redirect/" in href:
                    params = parse_qs(urlparse(href).query)
                    encoded = params.get("to", [None])[0]

                    if encoded:
                        encoded += "=" * (-len(encoded) % 4)
                        href = base64.b64decode(encoded).decode("utf-8")

                if not href:
                    continue

                urls.add(href)

            for iframe in main_item.select("iframe.saint-iframe"):
                if (
                        not (src := iframe.get("src"))
                    or not src
                    or not isinstance(src, str)
                ):
                    continue

                urls.add(src)

            if not urls:
                continue

            post = Post(
                id=post_id,
                url=url,
                path=path,
                author=author,
                text=str(main_item),
                posted=posted,
                urls=tuple(urls),
            )
            await self._database.add_post(post, creator.id)

            posts.add(post)

        self._logger.info(f"Found {len(posts)} posts for {creator.name}: {page_url}")

        return posts
