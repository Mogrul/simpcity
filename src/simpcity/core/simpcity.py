import asyncio
import logging

from bs4 import BeautifulSoup

from simpcity.core.events import Events
from simpcity.core.metadata import Metadata
from simpcity.core.network import Network
from simpcity.core.tasks import Tasks
from simpcity.shared.config import Config
from simpcity.shared.models import Creator, EventType


class Simpcity:
    def __init__(self):
        self._logger = logging.getLogger("simpcity")
        self._events = Events()
        self._tasks = Tasks()
        self._config = Config()
        self._network = Network()

        self.metadata_objs: dict[int, Metadata] = {}

    async def run(self):
        await self._tasks.run_all([
            self._handle_creator(creator)
            for creator in self._config.creators
        ])

    async def _handle_creator(self, creator: Creator):
        async def sleep() -> None:
            await asyncio.sleep(5.0)

        def get_max_page_num() -> int:
            if not page: return 1

            return 1

        if self._config.creator_metadata:
            metadata = Metadata(creator)
            await metadata.connect()
            self.metadata_objs[creator.id] = metadata

        page = await self._network.get(creator.url)

        if not page:
            await sleep()
            return

        page = BeautifulSoup(page.content, "html.parser")
        await self._tasks.run(self._parse_page(creator, page, page_num=1))
        max_page_num = get_max_page_num()

        for page_num in range(2, max_page_num + 1):
            await sleep()
            page = await self._network.get(creator.url + f"/page-{page_num}")

            if not page:
                await sleep()
                continue

            page = BeautifulSoup(page.content, "html.parser")
            await self._tasks.run(self._parse_page(creator, page, page_num))

    async def _parse_page(self, creator: Creator, page: BeautifulSoup, page_num: int) -> None:
        def log_fail(key: str) -> None:
            self._logger.warning(f"failed to get {key} in {creator.url}/page-{page_num}")

        post_elements = page.select("article.message--post")

        for post_element in post_elements:
            user_element = post_element.select_one("div.message-cell--user")
            main_element = post_element.select_one("div.message-cell--main")

            if not user_element:
                log_fail("div.message-cell--user")
                continue

            if not main_element:
                log_fail("div.message-cell--main")
                continue

            # author details
            username_element = user_element.select_one("a.username")

            if not username_element:
                log_fail("a.username")
                continue

            author_name = username_element.get_text(strip=True).lower()
            author_id = username_element.get("data-user-id")
            author_href = username_element.get("href")

            if not author_name:
                log_fail("a.username.text")
                continue

            if not isinstance(author_id, str):
                log_fail("a.username.data-user-id")
                continue

            if not isinstance(author_href, str):
                log_fail("a.username.href")
                continue

            author_url = f"https://simpcity.cr{author_href}"

            try:
                author_id = int(author_id)

            except ValueError:
                log_fail("a.username.data-user-id")
                continue

            print(author_name, author_id, author_url)
