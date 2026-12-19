import asyncio
import base64
import logging
from datetime import datetime
from pathlib import Path
from random import randint
from urllib.parse import parse_qs, urlparse

from bs4 import BeautifulSoup
from tldextract import tldextract

from simpcity.core.database import Database
from simpcity.core.network import Network
from simpcity.core.tasks import Tasks
from simpcity.shared.models import Creator, Author, Post
from simpcity.supported.bunkr import Bunkr
from simpcity.supported.goonbox import GoonBox
from simpcity.supported.turbo import Turbo


class SimpCity:
    def __init__(
            self,
            tasks: Tasks,
            network: Network,
            download_folder: Path,
            database: Database,
            creators: set[Creator]
    ):
        self._logger = logging.getLogger("simpcity")
        self._tasks = tasks
        self._network = network
        self._download_folder = download_folder
        self._database = database
        self._creators = creators
        self._lock = asyncio.Lock()
        self._semaphore = asyncio.Semaphore(1)

        self._trusted_name_domains: set[str] = {
            "onlyfans.com",
            "fansly.com",
            "patreon.com"
        }
        self._supported_domains = {
            "goonbox": GoonBox,
            "cuckcapital": GoonBox,
            "turbo": Turbo,
            "bunkr": Bunkr,
        }
        self._running_domains = {}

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
        async def sleep() -> None:
            await asyncio.sleep(randint(5, 10))

        await self._database.add_creator(creator)

        async with self._semaphore:
            page = await self._network.get_page(creator.url)

            if page is None:
                await sleep()
                return

            # get max page num
            if (
                    not (main_nav := page.select_one("ul.pageNav-main"))
                or not (navs := main_nav.select("li.pageNav-page"))
            ):
                self._logger.error(f"Failed to get pageNav-main or pageNav-page from {creator.url}/page-1")
                max_page_num = 1

            else:
                try:
                    max_page_num = int(navs[-1].text)

                except (AttributeError, IndexError):
                    self._logger.error(f"Failed to parse pageNav-page content to int from {creator.url}/page-1")
                    max_page_num = 1

            posts = await self._parse_page(creator, page)

            if not posts:
                await sleep()
                return

            # check if you can extract a better username from a trusted content website
            # onlyfans, fansly, ect
            changed = False
            for post, urls in posts.items():
                for url in urls:
                    parsed = urlparse(url)

                    if parsed.netloc in self._trusted_name_domains:
                        parsed = urlparse(url)
                        slug = parsed.path.split("/")[1]

                        self._logger.debug(f"Changed creator username from {creator.name} to {slug.title()}")

                        creator = Creator(
                            id=creator.id,
                            name=slug.title(),
                            path=creator.path.parent / slug.title(),
                            url=creator.url,
                            content_url=url
                        )

                        changed = True
                        break

                if changed:
                    break

            self._logger.info(f"Found {len(posts)} posts for {creator.name}: {creator.url}/page-1")

            await self._tasks.execute(self._add_posts(creator, posts))

            await sleep()

            if max_page_num == 1:
                return

            for page_num in range(2, max_page_num + 1):
                page_url = creator.url + f"/page-{page_num}"

                if (
                        not (page := await self._network.get_page(page_url))
                    or not (posts := await self._parse_page(creator, page))
                ):
                    await sleep()
                    continue

                self._logger.info(f"Found {len(posts)} posts for {creator.name}: {page_url}")

                await self._tasks.execute(self._add_posts(creator, posts))
                await sleep()

    async def _parse_page(
            self,
            creator: Creator,
            page: BeautifulSoup
    ) -> dict[Post, tuple[str, ...]] | None:
        """
        Retrieves all posts within a page.

        :param page: The page to retrieve posts from.
        :return:
        """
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

            await self._database.add_author(author)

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

            post = Post(
                id=post_id,
                author=author,
                posted=posted,
                url=f"https://simpcity.cr/posts/{post_id}",
            )

            await self._database.add_post(post, creator.id)

            # get external urls
            urls = set()

            for external_item in post_item.select("a.link--external"):
                href = external_item.get("href")

                if not href or not isinstance(href, str):
                    continue

                if "/redirect/" in href:
                    params = parse_qs(urlparse(href).query)
                    encoded = params.get("to", [None])[0]

                    if encoded:
                        encoded += "=" * (-len(encoded) % 4)
                        href = base64.urlsafe_b64decode(encoded).decode("utf-8")

                if (
                        "https://goonbox.cr/" in href
                    and (img := external_item.select_one("img"))
                    and (src := img.get("src"))
                    and isinstance(src, str)
                    and not "/panda/" in src
                ):
                    href = src.replace(".md", "")

                if not await self._database.is_downloaded_url(href):
                    urls.add(href)

            for iframe in post_item.select("iframe.saint-iframe"):
                if (src := iframe.get("src")) and isinstance(src, str):
                    if not await self._database.is_downloaded_url(src):
                        urls.add(src)

            if not urls:
                continue

            # finalise
            posts[post] = tuple(urls)

        if not posts:
            return None

        else:
            return posts

    async def _add_posts(self, creator: Creator, posts: dict[Post, tuple[str, ...]]) -> None:
        """
        Gets all the URLs in all posts and attempts to pass them to a supported domain.

        :param creator: The creator the thread was made for.
        :param posts: The posts in the retrieved page of the creator.
        :return:
        """
        for post, urls in posts.items():
            post_path = creator.path / post.posted.strftime("%Y/%m - %B")

            for url in urls:
                extracted = tldextract.extract(url)
                cls = self._supported_domains.get(extracted.domain)

                if not cls:
                    continue

                async with self._lock:
                    domain = self._running_domains.get(cls)

                    if not domain:
                        domain = cls(
                            network=self._network,
                            tasks=self._tasks,
                            database=self._database,
                        )
                        self._running_domains[cls] = domain

                    await domain.add_url(creator, post, post_path, url)