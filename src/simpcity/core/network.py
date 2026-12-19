import asyncio
import logging
import time
from http.cookiejar import MozillaCookieJar
from json import JSONDecodeError
from pathlib import Path
from tempfile import NamedTemporaryFile

import httpx
from bs4 import BeautifulSoup


class Network:
    def __init__(self, cookies_file: Path):
        self._logger = logging.getLogger("network")
        self._cookies_file = cookies_file
        self._client = httpx.AsyncClient(
            follow_redirects=True,
            cookies=self._get_cookies(),
            headers={
                "User-Agent": "Mozilla/5.0"
            }
        )

    def _get_cookies(self) -> MozillaCookieJar:
        """
        Adds all the cookies in the cookies file to the network client.
        :return:
        """
        jar = MozillaCookieJar()
        jar.load(self._cookies_file.as_posix(), ignore_discard=True, ignore_expires=True)
        return jar

    async def close(self) -> None:
        """
        Closes the network.
        :return:
        """
        await self._client.aclose()

    async def get(self, url: str, **kwargs) -> httpx.Response | None:
        """
        A generic GET request.

        :param url: The URL to GET.
        :param kwargs: Args to pass to the httpx GET request.
        :return:
        """
        try:
            response = await self._client.get(url, **kwargs)

            self._logger.debug(f"GET ({response.status_code}): {response.request.url}")

            response.raise_for_status()

            return response

        except Exception as e:
            self._logger.error(f"Exception in GET request: {e}")
            return None

    async def post(self, url: str, **kwargs) -> httpx.Response | None:
        """
        A generic POST request.

        :param url: The URL to POST.
        :param kwargs: Args to pass to the httpx POST request.
        :return:
        """
        try:
            response = await self._client.post(url, **kwargs)

            self._logger.debug(f"POST ({response.status_code}): {response.request.url}")

            response.raise_for_status()

            return response

        except Exception as e:
            self._logger.error(f"Exception in POST request: {e}")
            return None

    async def get_page(self, url: str, **kwargs) -> BeautifulSoup | None:
        """
        A GET request to retrieve a BeautifulSoup page object.

        :param url: The URL to GET.
        :param kwargs: Args to pass to the httpx GET request.
        :return:
        """
        response = await self.get(url, **kwargs)

        if not response:
            return None

        return BeautifulSoup(response.text, "html.parser")

    async def get_json(self, url: str, **kwargs) -> dict | None:
        """
        A GET request to retrieve a JSON object.

        :param url: The URL to GET.
        :param kwargs: Args to pass to the httpx GET request.
        :return:
        """
        response = await self.get(url, **kwargs)

        if not response:
            return None

        try:
            return response.json()

        except JSONDecodeError as e:
            self._logger.error(f"Exception in GET request: {e}")
            return None

    async def post_json(self, url: str, **kwargs) -> dict | None:
        """
        A POST request to retrieve a JSON object.

        :param url: The URL to POST.
        :param kwargs: Args to pass to the httpx POST request.
        :return:
        """
        response = await self.post(url, **kwargs)

        if not response:
            return None

        try:
            return response.json()

        except JSONDecodeError as e:
            self._logger.error(f"Exception in POST request: {e}")

    async def download(
            self,
            url: str,
            destination: Path,
            retry: int = 5,
            retry_interval: int = 1,
            **kwargs,
    ) -> tuple[float | int, int] | None:
        """
        Downloads a file from a direct URL.

        :param url: URL to download.
        :param destination: Where the complete file will be saved.
        :param retry: How many times to retry download.
        :param retry_interval: How many seconds between retry download.
        :param kwargs: Args to pass to the httpx GET request.
        :return:
        """
        if destination.exists():
            return None

        start_time = time.monotonic()

        async def try_download() -> tuple[float | int, int] | None:
            temp_filepath = None
            downloaded_bytes = 0

            try:
                with NamedTemporaryFile(delete=False, mode="wb") as temp_file:
                    temp_filepath = Path(temp_file.name)

                    async with self._client.stream("GET", url, **kwargs) as response:
                        response.raise_for_status()

                        async for chunk in response.aiter_bytes(64 * 1024):
                            temp_file.write(chunk)
                            downloaded_bytes += len(chunk)

                destination.parent.mkdir(parents=True, exist_ok=True)
                temp_filepath.replace(destination)
                finish_time = time.monotonic() - start_time

                return finish_time, downloaded_bytes

            except Exception as e:
                self._logger.error(f"Exception downloading file: {e}")
                return None

            finally:
                if temp_filepath:
                    temp_filepath.unlink(missing_ok=True)

        for try_count in range(retry):
            group = await try_download()

            if not group:
                self._logger.warning(f"Retrying download {try_count+1}/{retry}: {url}")
                await asyncio.sleep(retry_interval)
                continue

            return group

        return None