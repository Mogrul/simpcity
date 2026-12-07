import asyncio
import json
import logging

import aiosqlite

from simpcity.core.events import Events
from simpcity.shared.models import Creator


class Metadata:
    def __init__(self, creator: Creator):
        self._logger = logging.getLogger(f"metadata.{creator.name}")
        self._creator = creator
        self._events = Events()
        self._lock = asyncio.Lock()
        self._connection = None

        self._json_path = creator.path / "creator.json"
        self._database_path = creator.path / "metadata.db"

        self._add_json()

    def _add_json(self) -> None:
        if self._json_path.is_file():
            return

        self._creator.path.mkdir(parents=True, exist_ok=True)
        with open(self._json_path, "w") as f:
            json.dump(
                {
                    "id": self._creator.id,
                    "name": self._creator.name,
                    "url": self._creator.url,
                }, f, indent=4,
            )

        self._logger.debug("generated creator.json")

    async def connect(self) -> None:
        if self._connection:
            return

        connection = await aiosqlite.connect(self._database_path)
        await connection.execute("PRAGMA foreign_keys=ON")
        self._logger.debug("connected to database")

        self._connection = connection
        await self._add_tables()

    async def close(self) -> None:
        if not self._connection:
            return

        self._logger.debug("closing connection")
        await self._connection.close()

    async def _add_tables(self) -> None:
        if not self._connection:
            return