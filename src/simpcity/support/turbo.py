from json import JSONDecodeError
from pathlib import Path
from urllib.parse import urlparse

from simpcity.shared.models import Creator, Post, EventType
from simpcity.shared.util import get_file_id, get_file_path
from simpcity.support.domain import Domain


class Turbo(Domain):
    def __init__(self):
        super().__init__(name="turbo", threads=5)

        self._api_url = "https://turbo.cr/api"

    async def add_url(
            self,
            url: str,
            creator: Creator,
            post: Post,
    ) -> None:
        if "/embed/" in url:
            await self._file(url, creator, post)
            return

        self._logger.warning(F"unsupported url type: {url}")

    async def _file(
            self,
            url: str,
            creator: Creator,
            post: Post,
            original_url: str | None = None,
            index: int = 0,
    ) -> None:
        parsed = urlparse(url)
        url_id = parsed.path.split("/")[-1]

        async with self._semaphore:
            response = await self._network.get(
                url=self._api_url + "/sign",
                params={
                    "v": url_id,
                    "dl": 1,
                }
            )

        if not response:
            return

        try:
            data = response.json()

        except JSONDecodeError:
            return

        if (
            not (original_filename := data.get("filename"))
            or not (download_url := data.get("url"))
        ):
            return

        original_filename = Path(original_filename)
        file_id = get_file_id(original_filename, index)
        file_path = get_file_path(file_id, original_filename.suffix, post.posted, post.path)

        async with self._semaphore:
            time_taken, downloaded_bytes = await self._network.download(
                url=download_url,
                destination=file_path,
                temp_path=creator.path / ".temp",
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