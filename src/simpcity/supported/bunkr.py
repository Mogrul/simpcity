import json
import re
from json import JSONDecodeError
from pathlib import Path

from simpcity.shared.models import Creator, Post
from simpcity.shared.util import get_file_id, get_file_path
from simpcity.supported.domain import Domain

FILE_PATHS = {
    "/v/",
    "/f/",
    "/cdn"
}

class Bunkr(Domain):
    def __init__(self, **kwargs):
        super().__init__(**kwargs, name="bunkr", threads=2)
        self._sign_url = "https://glb-apisign.cdn.cr/sign"
        self._info_url = "https://dl.bunkr.cr/api/_001_v2"

    async def _add_url(
            self,
            creator: Creator,
            post: Post,
            post_path: Path,
            url: str,
    ) -> None:
        if any(x in url for x in FILE_PATHS):
            await self._tasks.execute(self._file(creator, post, post_path, url))
            return

        if "/a/" in url:
            await self._tasks.execute(self._album(creator, post, post_path, url))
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
        async with self._semaphore:
            page = await self._network.get_page(url)

            if not page:
                return

            file_tracker = page.find(id="fileTracker")

            if not file_tracker:
                return

            item_id = file_tracker.get("data-file-id")

            if not isinstance(item_id, str):
                return

            await self._get_and_download(
                item_id,
                creator,
                post,
                post_path,
                url,
                album_index,
            )

    async def _album(
            self,
            creator: Creator,
            post: Post,
            post_path: Path,
            url: str,
    ) -> None:
        async with self._semaphore:
            page = await self._network.get_page(url, params={"advanced": 1})

            if not page:
                return

            script = page.find("script", string=re.compile(r"window\.albumFiles"))

            if not script:
                return

            script_string = script.string

            if not script_string:
                return

            script_data = re.search(
                r'window\.albumFiles\s*=\s*(\[.*?]);',
                script_string,
                re.DOTALL,
            )

            if not script_data:
                return

            script_data = re.sub(r'([{,]\s*)(\w+)\s*:', r'\1"\2":', script_data.group(1))

            try:
                album_files = json.loads(script_data)

            except JSONDecodeError:
                return

            item_ids: set[str] = {
                    file.get("id")
                for file in album_files
                if file.get("id")
            }
            sorted_item_ids = sorted(item_ids)

            for album_index, item_id in enumerate(sorted_item_ids):
                await self._get_and_download(
                    str(item_id),
                    creator,
                    post,
                    post_path,
                    url,
                    album_index,
                )

    async def _get_and_download(
            self,
            item_id: str,
            creator: Creator,
            post: Post,
            post_path: Path,
            original_url: str | None = None,
            album_index: int = 0,
    ) -> None:
        response = await self._network.post_json(self._info_url, json={"id": item_id})

        if not response:
            return

        file_baseurl = response.get("mediafiles")
        file_basepath = response.get("path")

        if (
                not isinstance(file_baseurl, str)
            or not isinstance(file_basepath, str)
        ):
            return

        response = await self._network.post_json(self._sign_url, params={"path": file_basepath})

        if not response:
            return

        token = response.get("token")
        ex = response.get("ex")

        if not token or not ex:
            return

        original_filename = Path(file_basepath.split("/")[-1])

        file_url = file_baseurl + file_basepath
        file_id = get_file_id(original_filename.name, album_index)
        file_path = get_file_path(file_id, original_filename.suffix, post.posted, post_path)

        response = await self._network.download(
            url=file_url,
            destination=file_path,
            params={
                "token": token,
                "ex": ex,
            }
        )

        if not response:
            return

        time_taken, downloaded_bytes = response
        self._log_download(
            creator,
            post,
            file_path,
            time_taken,
            downloaded_bytes
        )
        await self._on_file_complete(
            file_id,
            post.id,
            file_url,
            original_url,
            downloaded_bytes,
            time_taken,
        )