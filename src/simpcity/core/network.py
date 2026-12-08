import asyncio
import logging
import time
from http.cookiejar import MozillaCookieJar
from json import JSONDecodeError
from pathlib import Path
from tempfile import NamedTemporaryFile

import httpx
from bs4 import BeautifulSoup

from simpcity.core.events import Events
from simpcity.core.tasks import Tasks
from simpcity.shared.config import Config
from simpcity.shared.metaclasses import SingletonMeta


class Network(metaclass=SingletonMeta):
    def __init__(self):
        self._logger = logging.getLogger("network")
        self._config = Config()
        self._tasks = Tasks()
        self._events = Events()
        self._client = httpx.AsyncClient(
            follow_redirects=True,
            cookies=self._get_cookies()
        )

    def _get_cookies(self) -> MozillaCookieJar:
        jar = MozillaCookieJar()
        jar.load(self._config.cookies_file.as_posix(), ignore_discard=True, ignore_expires=True)
        return jar

    async def close(self):
        self._logger.debug("closing connection")
        await self._client.aclose()

    async def get(self, url: str, **kwargs) -> httpx.Response | None:
        try:
            response = await self._client.get(url, **kwargs)
            self._logger.debug(f"GET ({response.status_code}): {response.request.url}")
            response.raise_for_status()
            return response

        except RuntimeError:
            return None

        except Exception as e:
            self._logger.exception(e)
            return None

    async def get_json(self, url: str, **kwargs) -> dict | None:
        response = await self.get(url, **kwargs)

        if not response:
            return None

        try:
            return response.json()

        except JSONDecodeError:
            return None

    async def get_page(self, url: str, **kwargs) -> BeautifulSoup | None:
        response = await self.get(url, **kwargs)

        if not response:
            return None

        return BeautifulSoup(response.content, "html.parser")

    async def post(self, url: str, **kwargs) -> httpx.Response | None:
        try:
            response = await self._client.post(url, **kwargs)
            self._logger.debug(f"POST ({response.status_code}): {response.request.url}")
            response.raise_for_status()
            return response

        except RuntimeError:
            return None

        except Exception as e:
            self._logger.exception(e)
            return None

    async def post_json(self, url: str, **kwargs) -> dict | None:
        response = await self.post(url, **kwargs)

        if not response:
            return None

        try:
            return response.json()

        except JSONDecodeError:
            return None

    async def download(
            self,
            url: str,
            destination: Path,
            temp_path: Path,
            **kwargs
    ) -> tuple[float | int, int]:
        if destination.exists():
            return 0, 0

        downloaded_bytes = 0
        temp_file_path = None
        time_started = time.time()

        temp_path.mkdir(parents=True, exist_ok=True)

        for attempt in range(5):
            try:
                with NamedTemporaryFile(
                    delete=False,
                    suffix=destination.suffix,
                    dir=temp_path,
                    mode="wb",
                ) as temp_file:
                    temp_file_path = Path(temp_file.name)

                    async with self._client.stream("GET", url, **kwargs) as response:
                        response.raise_for_status()

                        async for chunk in response.aiter_bytes(1024):
                            if chunk:
                                temp_file.write(chunk)
                                downloaded_bytes += len(chunk)

                if (
                    temp_file_path
                    and temp_file_path.exists()
                    and not destination.exists()
                ):
                    time_taken = time.time() - time_started
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    temp_file_path.replace(destination)

                    return time_taken, downloaded_bytes

            except Exception as e:
                if attempt + 1 == 5:
                    self._logger.error(e)
                    break

                else:
                    self._logger.warning(
                        f"attempt {attempt + 1}/5 for {url}"
                    )
                    await asyncio.sleep(0.5 * attempt + 1)

            finally:
                if temp_file_path:
                    temp_file_path.unlink(missing_ok=True)

        return 0, 0