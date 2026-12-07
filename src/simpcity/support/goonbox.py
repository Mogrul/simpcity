from json import JSONDecodeError
from pathlib import Path
from urllib.parse import urlparse

from simpcity.shared.models import Creator, Post
from simpcity.shared.util import get_file_id, get_file_path
from simpcity.support.domain import Domain


class Goonbox(Domain):
    def __init__(self):
        super().__init__(name="goonbox", threads=10)

        self._api_url = "https://goonbox.cr/api"
        self._headers = {
            "User-Agent": "Mozilla/5.0",
            "Sec-Fetch-Site": "cross-site",
            "Referer": "https://goonbox.cr/",
        }

    async def add_url(
            self,
            url: str,
            creator: Creator,
            post: Post,
    ) -> None:
        if "cuckcapital.cr" in url:
            await self.file(url, creator, post)
            return

        if "/img/" in url:
            await self._signed_file(url, creator, post)
            return

        if "/a/" in url:
            await self.album(url, creator, post)
            return

        self._logger.warning(f"unsupported url type: {url}")

    async def file(
            self,
            url: str,
            creator: Creator,
            post: Post,
            index: int = 0,
    ) -> None:
        parsed = urlparse(url)
        original_filename = Path(parsed.path.split("/")[-1])
        file_id = get_file_id(original_filename, index)
        file_path = get_file_path(file_id, original_filename.suffix, post.posted, post.path)

        async with self._semaphore:
            time_taken, downloaded_bytes = await self._network.download(
                url,
                destination=file_path,
                temp_path=creator.path / ".temp",
                headers=self._headers,
            )

        if downloaded_bytes <= 0:
            return

        self._log_download(file_path, downloaded_bytes, time_taken)

    async def album(
            self,
            url: str,
            creator: Creator,
            post: Post,
    ) -> None:
        parsed = urlparse(url)
        url_id = parsed.path.split("/")[-1]

        async with self._semaphore:
            response = await self._network.get(
                url=self._api_url + f"/albums/{url_id}/images",
                params={"page": 1},
                headers=self._headers,
            )

        if not response:
            return

        try:
            data = response.json()

        except JSONDecodeError:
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
                response = await self._network.get(
                    url=self._api_url + f"/albums/{url_id}/images",
                    params={"page": page_num},
                    headers=self._headers,
                )

            if not response:
                continue

            try:
                data = response.json()

            except JSONDecodeError:
                continue

            image_items = data.get("images", [])
            for image in image_items:
                image_url = image.get("original_url")
                if image_url:
                    image_urls.add(image_url)

        sorted_image_urls = sorted(image_urls)
        await self._tasks.run_all([
            self.file(image_url, creator, post, index)
            for index, image_url in enumerate(sorted_image_urls)
        ])

    async def _signed_file(
            self,
            url: str,
            creator: Creator,
            post: Post,
            index: int = 0,
    ) -> None:
        parsed = urlparse(url)
        url_id = parsed.path.split("/")[-1]

        async with self._semaphore:
            response = await self._network.get(
                url=self._api_url + f"/images/{url_id}",
                headers=self._headers,
            )

        if not response:
            return

        try:
            data = response.json()

        except JSONDecodeError:
            return

        if (
            not (image := data.get("image"))
            or not (url := image.get("original_url"))
            or not (original_filename := image.get("original_filename"))
        ):
            return

        original_filename = Path(original_filename)
        file_id = get_file_id(original_filename, index)
        file_path = get_file_path(file_id, original_filename.suffix, post.posted, post.path)

        async with self._semaphore:
            time_taken, downloaded_bytes = await self._network.download(
                url,
                destination=file_path,
                temp_path=creator.path / ".temp",
                headers=self._headers,
            )

        if downloaded_bytes <= 0:
            return

        self._log_download(file_path, downloaded_bytes, time_taken)