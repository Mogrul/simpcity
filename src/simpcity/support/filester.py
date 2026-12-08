from pathlib import Path
from urllib.parse import urlparse

from simpcity.shared.models import Creator, Post, EventType
from simpcity.shared.util import get_file_id, get_file_path
from simpcity.support.domain import Domain


class Filester(Domain):
    def __init__(self):
        super().__init__(name="filester", threads=5)

        self._api_url = "https://filester.me/v2/api"

    async def add_url(
            self,
            url: str,
            creator: Creator,
            post: Post,
    ) -> None:
        if "/d/" in url:
            await self._file(url, creator, post)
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
        url_id = parsed.path.split("/")[-1]

        # get file data and signed download url
        async with self._semaphore:
            data = await self._network.post_json(
                url=self._api_url + "/public/download",
                json={"file_slug": url_id},
            )

        if not data:
            return

        if (
            not (file := data.get("file"))
            or not (token := data.get("token"))
            or not (base_url := data.get("server"))
        ):
            return

        original_filename = Path(file.replace("-", ""))
        file_id = get_file_id(original_filename, index)
        file_path = get_file_path(file_id, original_filename.suffix, post.posted, post.path)
        download_url = base_url + "/v2/" + file

        async with self._semaphore:
            time_taken, downloaded_bytes = await self._network.download(
                url=download_url,
                destination=file_path,
                temp_path=creator.path / ".temp",
                params={"token": token},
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
            original_url=url,
        ))