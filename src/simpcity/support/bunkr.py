import json
import re
from json import JSONDecodeError
from pathlib import Path

from bs4 import BeautifulSoup

from simpcity.shared.models import Creator, Post, EventType
from simpcity.shared.util import get_file_id, get_file_path
from simpcity.support.domain import Domain


class Bunkr(Domain):
    def __init__(self):
        super().__init__(name="bunkr", threads=5)

        self._sign_url = "https://glb-apisign.cdn.cr/sign"
        self._info_url = "https://dl.bunkr.cr/api/_001_v2"

    async def add_url(
            self,
            url: str,
            creator: Creator,
            post: Post,
    ) -> None:
        if "/v/" in url or "/f/" in url or "/cdn" in url:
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
        # get the page and extract info about the file
        async with self._semaphore:
            page = await self._network.get_page(url)

        if not page:
            return

        if (
            not (file_tracker := page.find(id="fileTracker"))
            or not (item_id := file_tracker.get("data-file-id"))
        ):
            return

        if isinstance(item_id, str):
            try:
                item_id = int(item_id)

            except ValueError:
                return

        if not isinstance(item_id, int):
            return

        await self._get_and_download(url, creator, post, item_id, index)

    async def _album(
            self,
            url: str,
            creator: Creator,
            post: Post,
    ) -> None:
        # get page and extract album files
        async with self._semaphore:
            page = await self._network.get_page(url, params={"advanced": 1})

        if not page:
            return

        if (
            not (script := page.find("script", string=re.compile(r"window\.albumFiles")))
            or not (script_string := script.string)
            or not isinstance(script_string, str)
            or not (data := re.search(
                r'window\.albumFiles\s*=\s*(\[.*?]);',
                script_string,
                re.DOTALL,
            ))
        ):
            return

        data = re.sub(r'([{,]\s*)(\w+)\s*:', r'\1"\2":', data.group(1))

        try:
            album_files = json.loads(data)

        except JSONDecodeError:
            return

        item_ids: set[int] = {
            file.get("id")
            for file in album_files
            if file.get("id")
        }
        sorted_item_ids = sorted(item_ids)

        await self._tasks.run_all(
            self._get_and_download(
                url,
                creator,
                post,
                item_id,
                index
            )
            for index, item_id in enumerate(sorted_item_ids)
        )

    async def _get_and_download(
            self,
            original_url: str,
            creator: Creator,
            post: Post,
            item_id: int,
            index: int,
    ) -> None:
        # sign and get download url
        async with self._semaphore:
            data = await self._network.post_json(url=self._info_url, json={"id": str(item_id)})

            if not data:
                return

            if (
                not (base_url := data.get("mediafiles"))
                or not (url_path := data.get("path"))
            ):
                return

            # sign
            data = await self._network.post_json(self._sign_url, params={"path": url_path})

            if not data:
                return

            if (
                not (token := data.get("token"))
                or not (ex := data.get("ex"))
            ):
                return

            original_filename = Path(url_path.split("/")[-1])
            file_id = get_file_id(original_filename, index)
            file_path = get_file_path(file_id, original_filename.suffix, post.posted, post.path)
            download_url = base_url + url_path

            time_taken, downloaded_bytes = await self._network.download(
                url=download_url,
                destination=file_path,
                temp_path=creator.path / ".temp",
                params={
                    "token": token,
                    "ex": ex,
                }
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
                original_url=original_url
            ))