from pathlib import Path
from urllib.parse import urlparse

from simpcity.shared.models import Creator, Post
from simpcity.shared.util import get_file_id, get_file_path
from simpcity.supported.domain import Domain


class GoonBox(Domain):
    def __init__(self, **kwargs):
        super().__init__(**kwargs, name="goonbox", threads=10)

        self._api_url = "https://goonbox.cr/api"
        self._headers = {
            "Sec-Fetch-Site": "cross-site",
            "Referer": "https://goonbox.cr/",
        }

    async def _add_url(
            self,
            creator: Creator,
            post: Post,
            post_path: Path,
            url: str,
    ) -> None:
        if "cuckcapital.cr" in url:
            await self._tasks.execute(self._file(creator, post, post_path, url))
            return

        if "/a/" in url:
            await self._tasks.execute(self._album(creator, post, post_path, url))
            return

        if "/img/" in url:
            await self._tasks.execute(self._signed_file(creator, post, post_path, url))
            return

        self._logger.warning(f"Unsupported url type: {url}")

    async def _file(
            self,
            creator: Creator,
            post: Post,
            post_path: Path,
            url: str,
            original_url: str | None = None,
            album_index: int = 0,
    ) -> None:
        parsed = urlparse(url)
        original_filename = Path(parsed.path.split("/")[-1])

        file_id = get_file_id(original_filename.name, album_index)
        file_path = get_file_path(
            file_id,
            original_filename.suffix,
            post.posted,
            post_path,
        )

        async with self._semaphore:
            response = await self._network.download(
                url,
                file_path,
                headers=self._headers,
            )

        if response is None:
            return

        time_taken, downloaded_bytes = response
        self._log_download(
            creator,
            post,
            destination=file_path,
            time_taken=time_taken,
            downloaded_bytes=downloaded_bytes,
        )
        await self._on_file_complete(
            file_id,
            post.id,
            download_url=url,
            original_url=original_url,
            downloaded_bytes=downloaded_bytes,
            time_taken=time_taken,
        )

    async def _album(
            self,
            creator: Creator,
            post: Post,
            post_path: Path,
            url: str,
    ) -> None:
        parsed = urlparse(url)
        album_id = parsed.path.split("/")[-1].split(".")[-1]

        async with self._semaphore:
            response = await self._network.get_json(
                url=self._api_url + f"/albums/{album_id}",
                headers=self._headers,
            )

            if not isinstance(response, dict):
                return

            pagination = response.get("pagination", {})
            last_page = pagination.get("last_page", 1)
            images = response.get("images", [])

            if not isinstance(images, list):
                return

            for page_num in range(2, last_page + 1):
                response = await self._network.get_json(
                    url=self._api_url + f"/albums/{album_id}",
                    params={
                        "page": page_num,
                    },
                    headers=self._headers,
                )

                if not isinstance(response, dict):
                    return

                images.extend(response.get("images", []))

            for album_index, image in enumerate(images):
                if (
                        not (image_url := image.get("original_url"))
                    or not isinstance(image_url, str)
                ):
                    continue

                await self._tasks.execute(self._file(
                    creator,
                    post,
                    post_path,
                    url=image_url,
                    original_url=url,
                    album_index=album_index,
                ))

    async def _signed_file(
            self,
            creator: Creator,
            post: Post,
            post_path: Path,
            url: str,
            original_url: str | None = None,
    ) -> None:
        parsed = urlparse(url)
        original_fileid = parsed.path.split("/")[-1]

        async with self._semaphore:
            response = await self._network.get_json(
                url=self._api_url + f"/images/{original_fileid}",
                headers=self._headers,
            )

            if not response:
                return

            image = response.get("image", {})
            image_url = image.get("original_url")

            if not isinstance(image_url, str):
                return

            await self._tasks.execute(self._file(
                creator,
                post,
                post_path,
                url=image_url,
                original_url=original_url,
            ))