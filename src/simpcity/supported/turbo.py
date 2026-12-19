from pathlib import Path
from urllib.parse import urlparse

from simpcity.shared.models import Creator, Post
from simpcity.shared.util import get_file_id, get_file_path
from simpcity.supported.domain import Domain


class Turbo(Domain):
    def __init__(self, **kwargs):
        super().__init__(**kwargs, name="turbo", threads=2)

    async def _add_url(
            self,
            creator: Creator,
            post: Post,
            post_path: Path,
            url: str,
    ) -> None:
        if "/embed/" in url:
            await self._tasks.execute(self._file(creator, post, post_path, url))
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
        original_fileid = parsed.path.split("/")[-1]

        async with self._semaphore:
            response = await self._network.get_json(
                url="https://turbo.cr/api/sign",
                params={
                    "v": original_fileid,
                    "dl": 1,
                }
            )

            if not response:
                return

            original_filename = response.get("filename")
            file_url = response.get("url")

            if not isinstance(original_filename, str) or not isinstance(file_url, str):
                return

            original_filename = Path(original_filename)

            file_id = get_file_id(original_filename.name, album_index)
            file_path = get_file_path(file_id, original_filename.suffix, post.posted, post_path)

            response = await self._network.download(file_url, file_path)

            if not response:
                return

            time_taken, downloaded_bytes = response

            self._log_download(
                creator,
                post,
                file_path,
                time_taken,
                downloaded_bytes,
            )
            await self._on_file_complete(
                file_id,
                post.id,
                download_url=url,
                original_url=original_url,
                downloaded_bytes=downloaded_bytes,
                time_taken=time_taken,
            )