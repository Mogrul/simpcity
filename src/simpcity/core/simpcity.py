import asyncio
import base64
import logging
from datetime import datetime
from urllib.parse import urlparse, parse_qs

from bs4 import BeautifulSoup
from tldextract import tldextract

from simpcity.core.duplicates import Duplicates
from simpcity.core.events import Events
from simpcity.core.metadata import Metadata
from simpcity.core.network import Network
from simpcity.core.tasks import Tasks
from simpcity.shared.config import Config
from simpcity.shared.models import Creator, Author, Post
from simpcity.support.bunkr import Bunkr
from simpcity.support.domain import Domain
from simpcity.support.filester import Filester
from simpcity.support.goonbox import Goonbox
from simpcity.support.turbo import Turbo


class Simpcity:
    def __init__(self):
        self._logger = logging.getLogger("simpcity")
        self._events = Events()
        self._tasks = Tasks()
        self._config = Config()
        self._network = Network()
        self._lock = asyncio.Lock()

        self.metadata_objs: dict[int, Metadata] = {}
        self.creators: list[tuple[Creator, Metadata | None]] = []

        self._domains: dict[type, Domain] = {}
        self._domain_map = {
            "goonbox": Goonbox,
            "cuckcapital": Goonbox,
            "turbo": Turbo,
            "bunkr": Bunkr,
            "filester": Filester,
        }

    async def run(self):
        await self._tasks.run_all([
            self._handle_creator(creator)
            for creator in self._config.creators
        ])

    async def _handle_creator(self, creator: Creator):
        async def sleep() -> None:
            await asyncio.sleep(5.0)

        def get_max_page_num() -> int:
            if not isinstance(page, BeautifulSoup):
                return 1

            page_navs = page.select("li.pageNav-page")

            try:
                return int(page_navs[-1].text)

            except (AttributeError, IndexError):
                return 1

        metadata = None

        if self._config.creator_metadata:
            metadata = Metadata(creator)
            await metadata.connect()
            self.metadata_objs[creator.id] = metadata

        async with self._lock:
            self.creators.append((creator, metadata))

        page = await self._network.get_page(creator.url)

        if not page:
            await sleep()
            return

        max_page_num = get_max_page_num()
        self._logger.info(f"getting {max_page_num} page/s for {creator.name}")
        self._logger.info(f"found page 1 for {creator.name}")
        await self._tasks.run(self._parse_page(creator, page, page_num=1, metadata=metadata))

        for page_num in range(2, max_page_num + 1):
            await sleep()
            page = await self._network.get_page(creator.url + f"/page-{page_num}")

            if not page:
                await sleep()
                continue

            self._logger.info(f"found page {page_num} for {creator.name}")
            await self._tasks.run(self._parse_page(creator, page, page_num, metadata))

    async def _parse_page(
            self,
            creator: Creator,
            page: BeautifulSoup,
            page_num: int,
            metadata: Metadata | None = None,
    ) -> None:
        def log_fail(key: str) -> None:
            self._logger.warning(f"failed to get {key} in {creator.url}/page-{page_num}")

        post_elements = page.select("article.message--post")
        posts: dict[Post, set[str]] = {}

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

            # get posted time
            timestamp_element = main_element.select_one("time.u-dt")

            if not timestamp_element:
                log_fail("time.u-dt")
                continue

            timestamp_string = timestamp_element.get("data-timestamp")

            if not isinstance(timestamp_string, str):
                log_fail("time.u-dt.data-timestamp")
                continue

            try:
                timestamp = int(timestamp_string)
            except ValueError:
                log_fail("time.u-dt.data-timestamp")
                continue

            # get post id
            content_element = main_element.select_one("div.message-userContent")

            if not content_element:
                log_fail("div.message-userContent")
                continue

            post_id_string = content_element.get("data-lb-id")

            if not isinstance(post_id_string, str):
                log_fail("div.message-userContent.data-lb-id")
                continue

            try:
                post_id = int(post_id_string.split("-")[-1])

            except ValueError:
                log_fail("div.message-userContent.data-lb-id")
                continue

            # get all urls in content
            urls = set()

            external_url_elements = main_element.select("a.link.link--external")
            for external_url_element in external_url_elements:
                href = external_url_element.get("href")

                if not isinstance(href, str):
                    continue

                if (
                    "goonbox.cr/img/" in href
                    and (img := external_url_element.find("img"))
                    and (src := img.get("src"))
                    and "/panda/" not in src
                    and isinstance(src, str)
                ):
                    href = src.replace(".md", "")

                if "/redirect/" in href:
                    parsed = urlparse(href)
                    params = parse_qs(parsed.query)
                    encoded = params["to"][0]
                    encoded += "=" * (-len(encoded) % 4)
                    decoded = base64.b64decode(encoded).decode("utf-8")

                    if decoded != "":
                        href = decoded

                if not href:
                    continue

                if (
                    metadata
                    and await metadata.is_duplicate_url(href)
                ):
                    continue

                urls.add(href)

            # add embeds to urls
            iframe_elements = main_element.select("iframe.saint-iframe")
            for iframe_element in iframe_elements:
                if (
                    not (src := iframe_element.get("src"))
                    or not isinstance(src, str)
                ):
                    continue

                if (
                    metadata
                    and await metadata.is_duplicate_url(src)
                ):
                    continue

                urls.add(src)

            if not urls:
                continue

            posted = datetime.fromtimestamp(timestamp)
            path = creator.path / posted.strftime("%Y/%m - %B")
            post_url = creator.url + post_id_string

            author = Author(
                id=author_id,
                name=author_name,
                url=author_url,
            )
            post = Post(
                id=post_id,
                url=post_url,
                posted=posted,
                author=author,
                path=path,
            )
            posts[post] = urls

            await self._handle_post(creator, post, urls)

    async def _handle_post(self, creator: Creator, post: Post, urls: set[str]) -> None:
        for url in urls:
            extracted = tldextract.extract(url)
            domain_type = self._domain_map.get(extracted.domain)

            if not domain_type:
                continue

            async with self._lock:
                if domain_type not in self._domains:
                    domain = domain_type()
                    self._domains[domain_type] = domain

                else:
                    domain = self._domains[domain_type]

            await self._tasks.run(domain.add_url(url, creator, post))