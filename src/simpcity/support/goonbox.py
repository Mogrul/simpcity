from pathlib import Path
from urllib.parse import urlparse

from simpcity.shared.models import Creator, Post
from simpcity.shared.util import get_item_id, get_item_path
from simpcity.support.domain import Domain


class GoonBox(Domain):
    def __init__(self, **kwargs):
        super().__init__(name="goonbox", **kwargs)
        self._api_url = "https://goonbox.cr/api"
        self._headers = {
            "User-Agent": "Mozilla/5.0",
            "Sec-Fetch-Site": "cross-site",
            "Referer": "https://goonbox.cr/",
        }

    async def add_url(
            self,
            creator: Creator,
            post: Post,
            url: str,
            index: int,
    ) -> None:
        if "cuckcapital" in url:
            await self._task_manager.execute(self._item(creator, post, url, index))
            return

        if "/a/" in url:
            await self._task_manager.execute(self._items(creator, post, url, index))
            return

        if "/img/" in url:
            await self._task_manager.execute(self._signed_item(creator, post, url, index))
            return

        self._logger.warning(f"Unsupported url type: {url}")

    async def _item(
            self,
            creator: Creator,
            post: Post,
            url: str,
            index: int,
            original_url: str | None = None,
            item_index: int = 0,
    ) -> None:
        parsed = urlparse(url)
        original_path = Path(parsed.path.split("/")[-1])
        original_id = original_path.with_suffix("").name.split("_")[-1]
        item_id = get_item_id(original_id, item_index)
        item_path = get_item_path(item_id, post.posted, post.path, original_path.suffix)

        await self._task_manager.execute(self._network.download(
            original_url=original_url or url,
            download_url=url,
            destination=item_path,
            creator=creator,
            post=post,
            headers=self._headers,
        ), self._complete)

    async def _items(
            self,
            creator: Creator,
            post: Post,
            url: str,
            index: int,
    ) -> None:
        parsed = urlparse(url)
        url_id = parsed.path.split("/")[-1]

        async with self._semaphore:
            data = await self._network.get_json(
                url=self._api_url + f"/albums/{url_id}/images",
                params={"page": 1},
                headers=self._headers,
            )

        if not data:
            return

        image_urls: set[str] = set()
        image_items = data.get("images", [])

        for image in image_items:
            image_url = image.get("original_url")

            if image_url:
                image_urls.add(image_url)

        pagination = data.get("pagination", {})
        last_page = pagination.get("last_page", 1)

        for page_num in range(2, last_page + 1):
            async with self._semaphore:
                data = await self._network.get_json(
                    url=self._api_url + f"/albums/{url_id}/images",
                    params={"page": page_num},
                    headers=self._headers,
                )

            if not data:
                continue

            image_items = data.get("images", [])
            for image in image_items:
                image_url = image.get("original_url")
                if image_url:
                    image_urls.add(image_url)

        sorted_image_urls = sorted(image_urls)
        await self._task_manager.execute_all([
            self._item(
                creator=creator,
                post=post,
                url=image_url,
                index=index,
                original_url=url,
                item_index=item_index,
            )
            for item_index, image_url in enumerate(sorted_image_urls)
        ])

    async def _signed_item(
            self,
            creator: Creator,
            post: Post,
            url: str,
            index: int,
            original_url: str | None = None,
            item_index: int = 0,
    ) -> None:
        parsed = urlparse(url)
        url_id = parsed.path.split("/")[-1]

        async with self._semaphore:
            data = await self._network.get_json(
                url=self._api_url + f"/images/{url_id}",
                headers=self._headers,
            )

        if not data:
            return

        if (
                not (image := data.get("image"))
            or not isinstance(image, dict)
            or not (download_url := image.get("original_url"))
            or not isinstance(download_url, str)
            or not (original_filename := image.get("original_filename"))
            or not isinstance(original_filename, str)
        ):
            return

        original_filename = Path(original_filename)
        original_id = original_filename.with_suffix("").name.split("_")[-1]
        item_id = get_item_id(original_id, item_index)
        item_path = get_item_path(item_id, post.posted, post.path, original_filename.suffix)


        await self._task_manager.execute(self._network.download(
            original_url=original_url or url,
            download_url=download_url,
            destination=item_path,
            creator=creator,
            post=post,
            headers=self._headers,
        ), self._complete)