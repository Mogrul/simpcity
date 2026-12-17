import logging
import time
from http.cookiejar import MozillaCookieJar
from json import JSONDecodeError
from pathlib import Path
from tempfile import NamedTemporaryFile

import httpx
from bs4 import BeautifulSoup

from simpcity.core.event_manager import EventManager
from simpcity.shared.cli import Args
from simpcity.shared.models import Creator, Post, Events


class Network:
    def __init__(self, args: Args, event_manager: EventManager):
        self._logger = logging.getLogger("network")
        self._args = args
        self._event_manager = event_manager
        self._client = httpx.AsyncClient(
            follow_redirects=True,
            cookies=self._load_cookies(),
        )

    def _load_cookies(self) -> MozillaCookieJar:
        jar = MozillaCookieJar()
        jar.load(self._args.cookies_file.as_posix(), ignore_discard=True, ignore_expires=True)

        return jar

    async def get(self, url: str, **kwargs) -> httpx.Response | None:
        try:
            response = await self._client.get(url, **kwargs)
            response.raise_for_status()
            self._logger.debug(f"GET {response.status_code}: {response.request.url}")

            return response

        except Exception as e:
            self._logger.error(e)
            return None

    async def post(self, url: str, **kwargs) -> httpx.Response | None:
        try:
            response = await self._client.post(url, **kwargs)
            response.raise_for_status()
            self._logger.debug(f"POST {response.status_code}: {response.request.url}")

            return response

        except Exception as e:
            self._logger.error(e)
            return None

    async def get_json(self, url: str, **kwargs) -> dict | None:
        response = await self.get(url, **kwargs)

        if response is None:
            return None

        try:
            return response.json()

        except JSONDecodeError as e:
            self._logger.error(f"Failed to decode JSON: {e}")
            return None

    async def post_json(self, url: str, **kwargs) -> dict | None:
        response = await self.post(url, **kwargs)

        if response is None:
            return None

        try:
            return response.json()

        except JSONDecodeError as e:
            self._logger.error(f"Failed to decode JSON: {e}")
            return None

    async def get_page(self, url: str, **kwargs) -> BeautifulSoup | None:
        response = await self.get(url, **kwargs)

        if not response:
            return None

        return BeautifulSoup(response.text, "html.parser")

    async def download(
            self,
            original_url: str,
            download_url: str,
            destination: Path,
            creator: Creator,
            post: Post,
            **kwargs,
    ) -> Events.DownloadEvent | None:
        if destination.exists():
            return None

        downloaded_bytes = 0
        temp_filepath = None
        start_time = time.time()
        temp_path = creator.path / ".temp"

        temp_path.mkdir(parents=True, exist_ok=True)

        try:
            with NamedTemporaryFile(
                delete=False,
                dir=temp_path,
                suffix=temp_path.suffix,
            ) as temp_file:
                temp_filepath = Path(temp_file.name)

                async with self._client.stream("GET", download_url, **kwargs) as response:
                    response.raise_for_status()

                    async for chunk in response.aiter_bytes(1024):
                        if chunk:
                            temp_file.write(chunk)
                            downloaded_bytes += len(chunk)

            if (
                    temp_filepath
                and temp_filepath.is_file()
                and not destination.exists()
            ):
                time_taken = time.time() - start_time
                destination.parent.mkdir(parents=True, exist_ok=True)
                temp_filepath.replace(destination)

                return Events.DownloadEvent(
                    creator=creator,
                    post=post,
                    original_url=original_url,
                    download_url=download_url,
                    destination=destination,
                    time_taken=time_taken,
                    downloaded_bytes=downloaded_bytes,
                )

        except Exception as e:
            self._logger.error(f"Failed to download file: {e}")

        finally:
            if temp_filepath:
                temp_filepath.unlink(missing_ok=True)

        return None