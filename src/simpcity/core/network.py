import logging
from http.cookiejar import MozillaCookieJar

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

        except Exception as e:
            self._logger.exception(e)
            return None

    async def post(self, url: str, **kwargs) -> httpx.Response | None:
        try:
            response = await self._client.post(url, **kwargs)
            self._logger.debug(f"POST ({response.status_code}): {response.request.url}")
            response.raise_for_status()
            return response

        except Exception as e:
            self._logger.exception(e)
            return None