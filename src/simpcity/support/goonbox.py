from json import JSONDecodeError
from pathlib import Path
from urllib.parse import urlparse

from simpcity.shared.models import Creator, Post, EventType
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
        if "cuckcapital.cr" in url or "/img/" in url:
            await self._file(url, creator, post)
            return

        if "/a/" in url:
            await self._album(url, creator, post)
            return

        self._logger.warning(f"unsupported url type: {url}")

    async def _file(
            self,
            url: str,
            creator: Creator,
            post: Post,
            original_url: str | None = None,
            index: int = 0,
    ) -> None:
        parsed = urlparse(url)

        if "/img/" in url:
            # signed URL - JSON request required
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
                    or not (download_url := image.get("original_url"))
                    or not (original_filename := image.get("original_filename"))
            ):
                return

            original_filename = Path(original_filename)

        else:
            original_filename = Path(parsed.path.split("/")[-1])
            download_url = url

        file_id = get_file_id(original_filename, index)
        file_path = get_file_path(file_id, original_filename.suffix, post.posted, post.path)

        async with self._semaphore:
            time_taken, downloaded_bytes = await self._network.download(
                url=download_url,
                destination=file_path,
                temp_path=creator.path / ".temp",
                headers=self._headers,
            )

        if downloaded_bytes <= 0:
            return

        self._log_download(file_path, downloaded_bytes, time_taken)
        await self._events.publish(EventType.DownloadSuccess(
            file_id=file_id,
            file_path=file_path,
            creator=creator,
            post=post,
            downloaded_bytes=downloaded_bytes,
            time_taken=time_taken,
            download_url=download_url,
            original_url=(
                url if original_url is None
                else original_url
            )
        ))

    async def _album(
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
            self._file(
                url=image_url,
                creator=creator,
                post=post,
                original_url=url,
                index=index
            )
            for index, image_url in enumerate(sorted_image_urls)
        ])