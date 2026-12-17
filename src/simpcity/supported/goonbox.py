from pathlib import Path
from urllib.parse import urlparse

from simpcity.shared.models import Creator, Post
from simpcity.shared.util import get_file_id, get_file_path
from simpcity.supported.domain import Domain


class GoonBox(Domain):
    def __init__(self, **kwargs):
        super().__init__(**kwargs, name="goonbox")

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
    ) -> None:
        if "cuckcapital.cr" in url:
            await self._tasks.execute(self._file(creator, post, url))
            return

        self._logger.warning(f"Unsupported url type: {url}")

    async def _file(
            self,
            creator: Creator,
            post: Post,
            url: str,
            original_url: str | None = None,
            album_index: int = 0,
    ) -> None:
        parsed = urlparse(url)
        original_filename = Path(parsed.path.split("/")[-1])

        file_id = get_file_id(original_filename.name, album_index)
        file_path = get_file_path(file_id, original_filename.suffix, creator.path, post.posted)

        async with self._semaphore:
            response = await self._network.download(
                url=url,
                destination=file_path,
                headers=self._headers,
            )

        await self._handle_download_response(
            response=response,
            creator=creator,
            post=post,
            destination=file_path,
            url=url,
            original_url=original_url or url,
        )