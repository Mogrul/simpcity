import asyncio
import logging
from datetime import datetime, timezone
from pathlib import Path

import aiosqlite

from simpcity.shared.globals import DATABASE_FILE
from simpcity.shared.models import Creator, Author, Post


class Database:
    def __init__(self):
        self._logger = logging.getLogger("database")
        self._connection = None
        self._lock = asyncio.Lock()

    async def connect(self) -> None:
        if self._connection:
            return

        connection = await aiosqlite.connect(DATABASE_FILE)
        connection.row_factory = aiosqlite.Row
        await connection.execute("PRAGMA foreign_keys=ON")
        await connection.execute("PRAGMA journal_mode=WAL")

        self._connection = connection
        await self._create_tables()

    async def close(self) -> None:
        if not self._connection:
            return

        await self._connection.close()

    async def _create_tables(self) -> None:
        if not self._connection:
            return

        script = """
            CREATE TABLE IF NOT EXISTS creators (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                url TEXT NOT NULL,
                added TEXT NOT NULL
            );
            
            CREATE TABLE IF NOT EXISTS authors (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                added TEXT NOT NULL
            );
            
            CREATE TABLE IF NOT EXISTS posts (
                id INTEGER PRIMARY KEY,
                author_id INTEGER NOT NULL 
                    REFERENCES authors(id) ON DELETE CASCADE,
                creator_id INTEGER NOT NULL
                    REFERENCES creators(id) ON DELETE CASCADE,
                posted TEXT NOT NULL,
                text TEXT NOT NULL,
                added TEXT NOT NULL
            );
            
            CREATE TABLE IF NOT EXISTS downloads (
                id TEXT PRIMARY KEY,
                post_id INTEGER NOT NULL
                    REFERENCES posts(id) ON DELETE CASCADE,
                original_url TEXT NOT NULL,
                download_url TEXT NOT NULL,
                destination TEXT NOT NULL,
                mtime INTEGER NOT NULL,
                time_taken REAL NOT NULL,
                downloaded_bytes INTEGER NOT NULL,
                added TEXT NOT NULL
            );
        """

        await self._connection.executescript(script)

    async def add_creator(self, creator: Creator) -> None:
        if not self._connection:
            return

        query = """
            INSERT INTO creators (
                id, 
                name, 
                url, 
                added
            ) VALUES (?, ?, ?, ?)
            ON CONFLICT (id) DO UPDATE SET
                name = excluded.name,
                url = excluded.url
        """

        async with self._lock:
            await self._connection.execute(query, (
                creator.id,
                creator.name,
                creator.url,
                datetime.now(tz=timezone.utc).isoformat(),
            ))
            await self._connection.commit()

    async def add_author(self, author: Author) -> None:
        if not self._connection:
            return

        query = """
            INSERT INTO authors (
                id,
                name,
                added
            ) VALUES (?, ?, ?)
            ON CONFLICT (id) DO UPDATE SET
                name = excluded.name
        """

        async with self._lock:
            await self._connection.execute(query, (
                author.id,
                author.name,
                datetime.now(tz=timezone.utc).isoformat(),
            ))
            await self._connection.commit()

    async def add_post(self, post: Post, creator_id: int) -> None:
        if not self._connection:
            return

        query = """
            INSERT INTO posts (
                id,
                author_id,
                creator_id,
                posted ,
                text,
                added
            ) VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT DO UPDATE SET
                author_id = excluded.author_id,
                creator_id = excluded.creator_id,
                posted = excluded.posted,
                text = excluded.text
        """

        async with self._lock:
            await self._connection.execute(query, (
                post.id,
                post.author.id,
                creator_id,
                post.posted.isoformat(),
                post.text,
                datetime.now(tz=timezone.utc).isoformat(),
            ))
            await self._connection.commit()

    async def add_download(
            self,
            download_id: str,
            destination: Path,
            original_url: str,
            download_url: str,
            time_taken: float | int,
            downloaded_bytes: int,
            post_id: int,
    ) -> None:
        if not self._connection:
            return

        query = """
            INSERT INTO downloads (
                id,
                post_id,
                original_url,
                download_url,
                destination,
                mtime,
                time_taken,
                downloaded_bytes,
                added
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT DO UPDATE SET
                post_id = excluded.post_id,
                original_url = excluded.original_url,
                download_url = excluded.download_url,
                destination = excluded.destination,
                mtime = excluded.mtime,
                time_taken = excluded.time_taken,
                downloaded_bytes = excluded.downloaded_bytes
        """

        async with self._lock:
            await self._connection.execute(query, (
                download_id,
                post_id,
                original_url,
                download_url,
                destination.resolve().as_posix(),
                destination.stat().st_mtime,
                time_taken,
                downloaded_bytes,
                datetime.now(tz=timezone.utc).isoformat(),
            ))
            await self._connection.commit()