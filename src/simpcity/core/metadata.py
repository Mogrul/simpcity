import asyncio
import json
import logging
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import aiosqlite

from simpcity.core.events import Events
from simpcity.shared.models import Creator, EventType, Author, Post


class Metadata:
    def __init__(self, creator: Creator):
        self._logger = logging.getLogger(f"metadata.{creator.name}")
        self._creator = creator
        self._events = Events()
        self._lock = asyncio.Lock()
        self._connection = None

        self._json_path = creator.path / "creator.json"
        self._database_path = creator.path / "metadata.db"
        self._session_added_authors = set()
        self._session_added_posts = set()

        self._downloaded_original_urls: dict[str, str] = {}
        self._duplicates: dict[str, set[str]] = defaultdict(set)

        self._add_json()
        self._events.subscribe(EventType.DownloadSuccess, self._on_download)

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
        connection.row_factory = aiosqlite.Row
        await connection.execute("PRAGMA foreign_keys=ON")
        self._logger.debug("connected to database")

        self._connection = connection
        await self._add_tables()
        self._downloaded_original_urls = await self._get_downloaded_original_urls()
        await self._load_duplicates()

    async def close(self) -> None:
        if not self._connection:
            return

        self._logger.debug("closing connection")
        await self._connection.close()

    async def add_duplicate(self, path: Path) -> None:
        file_name = path.with_suffix("").name
        file_id = file_name.split(" ")[-1]
        original_url = self._downloaded_original_urls.get(file_id)

        if not original_url:
            return

        query = """
            INSERT INTO duplicates (
                original_url,
                download_ids,
                added
            ) VALUES (?, ?, ?)
            ON CONFLICT (original_url) DO UPDATE SET
                download_ids = excluded.download_ids
        """

        async with self._lock:
            self._duplicates[original_url].add(file_id)
            file_ids = self._duplicates[original_url]
            now = datetime.now(tz=timezone.utc)

            await self._connection.execute(query, (
                original_url,
                json.dumps(list(file_ids)),
                now.isoformat(),
            ))
            await self._connection.commit()

    async def is_duplicate_url(self, url: str) -> bool:
        async with self._lock:
            return url in self._duplicates

    async def _add_tables(self) -> None:
        if not self._connection:
            return

        script = """
            CREATE TABLE IF NOT EXISTS authors (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                url TEXT NOT NULL,
                added TEXT NOT NULL
            );
            
            CREATE TABLE IF NOT EXISTS posts (
                id INTEGER PRIMARY KEY,
                url TEXT NOT NULL,
                posted TEXT NOT NULL,
                author_id INTEGER NOT NULL
                    REFERENCES authors(id) ON DELETE CASCADE,
                added TEXT NOT NULL
            );
            
            CREATE TABLE IF NOT EXISTS downloads (
                id TEXT PRIMARY KEY,
                post_id INTEGER NOT NULL
                    REFERENCES posts(id) ON DELETE CASCADE,
                downloaded_bytes INTEGER NOT NULL,
                time_taken REAL NOT NULL,
                download_url TEXT NOT NULL,
                original_url TEXT NOT NULL,
                added TEXT NOT NULL
            );
            
            CREATE TABLE IF NOT EXISTS duplicates (
                original_url TEXT PRIMARY KEY,
                download_ids TEXT DEFAULT '[]',
                added TEXT NOT NULL
            );
        """

        async with self._lock:
            await self._connection.executescript(script)
            await self._connection.commit()

    async def _get_downloaded_original_urls(self) -> dict:
        if not self._connection:
            return {}

        downloaded = {}
        query = "SELECT * FROM downloads"
        async with self._lock:
            cursor = await self._connection.execute(query)
            rows = await cursor.fetchall()

            for row in rows:
                downloaded[row["id"]] = row["original_url"]

        self._logger.debug(f"loaded {len(downloaded)} downloaded files to cache")

        return downloaded

    async def _load_duplicates(self) -> None:
        if not self._connection:
            return

        query = "SELECT * FROM duplicates"
        async with self._lock:
            cursor = await self._connection.execute(query)
            rows = await cursor.fetchall()

            for row in rows:
                for download_id in json.loads(row["download_ids"]):
                    self._duplicates[row["original_url"]].add(download_id)

        self._logger.debug(f"loaded {len(self._duplicates)} duplicate urls to cache")

    async def _add_author(self, author: Author, added: datetime) -> None:
        if not self._connection:
            return

        query = """
            INSERT INTO authors (id, name, url, added)
                VALUES (?, ?, ?, ?)
                ON CONFLICT (id) DO UPDATE SET
                    name = excluded.name,
                    url = excluded.url,
                    added = excluded.added
        """

        await self._connection.execute(query, (
            author.id,
            author.name,
            author.url,
            added.isoformat(),
        ))
        await self._connection.commit()

    async def _add_post(self, post: Post, added: datetime) -> None:
        if not self._connection:
            return

        query = """
            INSERT INTO posts (id, url, posted, author_id, added)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT (id) DO UPDATE SET
                    url = excluded.url,
                    posted = excluded.posted,
                    author_id = excluded.author_id,
                    added = excluded.added
        """

        await self._connection.execute(query, (
            post.id,
            post.url,
            post.posted.isoformat(),
            post.author.id,
            added.isoformat(),
        ))
        await self._connection.commit()

    async def _add_download(
            self,
            file_id: str,
            post_id: int,
            downloaded_bytes: int,
            time_taken: float | int,
            download_url: str,
            original_url: str,
            added: datetime,
    ) -> None:
        if not self._connection:
            return

        query = """
            INSERT INTO downloads (
                id, 
                post_id, 
                downloaded_bytes, 
                time_taken, 
                download_url, 
                original_url,
                added
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT (id) DO UPDATE SET
                downloaded_bytes = excluded.downloaded_bytes,
                time_taken = excluded.time_taken,
                download_url = excluded.download_url,
                original_url = excluded.original_url,
                added = excluded.added
        """

        await self._connection.execute(query, (
            file_id,
            post_id,
            downloaded_bytes,
            time_taken,
            download_url,
            original_url,
            added.isoformat(),
        ))
        await self._connection.commit()

    async def _on_download(self, event: EventType.DownloadSuccess) -> None:
        if event.creator != self._creator:
            return

        now = datetime.now(tz=timezone.utc)

        async with self._lock:
            if event.post.author.id not in self._session_added_authors:
                await self._add_author(event.post.author, now)
                self._session_added_authors.add(event.post.author.id)

            if event.post.id not in self._session_added_posts:
                await self._add_post(event.post, now)
                self._session_added_posts.add(event.post.id)

            await self._add_download(
                file_id=event.file_id,
                post_id=event.post.id,
                downloaded_bytes=event.downloaded_bytes,
                time_taken=round(event.time_taken, 3),
                download_url=event.download_url,
                original_url=event.original_url,
                added=now,
            )

            self._downloaded_original_urls[event.file_id] = event.original_url