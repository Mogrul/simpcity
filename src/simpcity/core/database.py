import asyncio
import logging
from datetime import datetime
from pathlib import Path
from typing import Iterable

import aiosqlite

from simpcity.shared.models import Creator, Author, Post, Download
from simpcity.shared.util import get_time_iso


class Database:
    def __init__(self, database_file: Path, download_folder: Path):
        self._logger = logging.getLogger("database")
        self._connection = None
        self._database_file = database_file
        self._download_folder = download_folder
        self._lock = asyncio.Lock()

        self._creators = {}
        self._authors = {}
        self._posts = {}
        self._downloads = {}
        self._downloaded_urls = set()

    @property
    def connection(self) -> aiosqlite.Connection:
        """
        Retrieves a connection to the database
        :return:
        """
        if self._connection is None:
            raise RuntimeError("Database not connected")

        return self._connection

    async def connect(self) -> None:
        """
        Connects to the database.
        :return:
        """
        if self._connection:
            return

        connection = await aiosqlite.connect(self._database_file)
        connection.row_factory = aiosqlite.Row

        await connection.execute("PRAGMA foreign_keys=ON")

        self._connection = connection

        await self._add_tables()
        await self._load_cache()

    async def close(self) -> None:
        """
        Closes the connection to the database
        :return:
        """
        await self.connection.close()

    async def _add_tables(self) -> None:
        """
        Adds the default tables to the database.
        :return:
        """
        script = """
            CREATE TABLE IF NOT EXISTS creators (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                url TEXT NOT NULL,
                content_url TEXT,
                added TEXT NOT NULL
            );
            
            CREATE TABLE IF NOT EXISTS authors (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                url TEXT NOT NULL,
                added TEXT NOT NULL
            );
            
            CREATE TABLE IF NOT EXISTS posts (
                id INTEGER PRIMARY KEY,
                creator_id INTEGER NOT NULL
                    REFERENCES creators(id) ON DELETE CASCADE,
                author_id INTEGER NOT NULL
                    REFERENCES authors(id) ON DELETE CASCADE,
                posted TEXT NOT NULL,
                url TEXT NOT NULL,
                added TEXT NOT NULL
            );
            
            CREATE TABLE IF NOT EXISTS downloads (
                id TEXT PRIMARY KEY,
                post_id INTEGER NOT NULL
                    REFERENCES posts(id) ON DELETE CASCADE,
                download_url TEXT NOT NULL,
                original_url TEXT,
                downloaded_bytes INTEGER DEFAULT 0,
                time_taken REAL DEFAULT 0,
                added TEXT NOT NULL
            );
        """

        await self.connection.executescript(script)

    async def _load_cache(self) -> None:
        """
        Loads all values from the database into the cache of the database object.
        :return:
        """
        async def get_rows(table: str) -> Iterable[aiosqlite.Row]:
            async with self._lock:
                cursor = await self.connection.execute(f"SELECT * FROM {table}")
                return await cursor.fetchall()

        for row in await get_rows("creators"):
            creator_path = self._download_folder / row["name"]

            self._creators[row["id"]] = Creator(
                id=row["id"],
                name=row["name"],
                path=creator_path,
                url=row["url"],
                content_url=row["content_url"]
            )

        for row in await get_rows("authors"):
            self._authors[row["id"]] = Author(
                id=row["id"],
                name=row["name"],
                url=row["url"]
            )

        for row in await get_rows("posts"):
            self._posts[row["id"]] = Post(
                id=row["id"],
                author=self._authors[row["author_id"]],
                posted=datetime.fromisoformat(row["posted"]),
                url=row["url"],
            )

        for row in await get_rows("downloads"):
            self._downloads[row["id"]] = Download(
                id=row["id"],
                post_id=row["post_id"],
                download_url=row["download_url"],
                original_url=row["original_url"],
                downloaded_bytes=row["downloaded_bytes"],
                time_taken=row["time_taken"],
            )

            if row["download_url"]:
                self._downloaded_urls.add(row["download_url"])

            if row["original_url"]:
                self._downloaded_urls.add(row["original_url"])

        self._logger.debug(
            f"Loaded {len(self._creators)} creators, "
            f"{len(self._authors)} authors, "
            f"{len(self._posts)} posts, "
            f"{len(self._downloads)} downloads to cache."
        )

    async def add_creator(self, creator: Creator) -> None:
        """
        Adds a creator to the database.

        :param creator: The creator to add.
        :return:
        """
        query = """
            INSERT INTO creators (
                id,
                name,
                url,
                content_url,
                added
            ) VALUES (?, ?, ?, ?, ?)
            ON CONFLICT (id) DO UPDATE SET
                name = excluded.name,
                url = excluded.url,
                content_url = excluded.content_url
        """

        async with self._lock:
            await self.connection.execute(query, (
                creator.id,
                creator.name,
                creator.url,
                creator.content_url,
                get_time_iso()
            ))
            await self.connection.commit()

            self._creators[creator.id] = creator

    async def add_author(self, author: Author) -> None:
        """
        Adds an author to the database.

        :param author: The author to add.
        :return:
        """
        query = """
            INSERT INTO authors (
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
            await self.connection.execute(query, (
                author.id,
                author.name,
                author.url,
                get_time_iso()
            ))
            await self.connection.commit()

            self._authors[author.id] = author

    async def add_post(self, post: Post, creator_id: int) -> None:
        """
        Adds a post to the database.

        :param post: The post to add.
        :param creator_id: The creator belonging to the thread where the post is.
        :return:
        """
        query = """
            INSERT INTO posts (
                id,
                creator_id,
                author_id,
                posted,
                url,
                added
            ) VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT (id) DO UPDATE SET
                creator_id = excluded.creator_id,
                author_id = excluded.author_id,
                posted = excluded.posted,
                url = excluded.url
        """

        async with self._lock:
            await self.connection.execute(query, (
                post.id,
                creator_id,
                post.author.id,
                post.posted.isoformat(),
                post.url,
                get_time_iso()
            ))
            await self.connection.commit()

            self._posts[post.id] = post

    async def add_download(self, download: Download) -> None:
        """
        Adds a download to the database.

        :param download: The download to add.
        :return:
        """
        query = """
            INSERT INTO downloads (
                id,
                post_id,
                download_url,
                original_url,
                downloaded_bytes,
                time_taken,
                added
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT (id) DO UPDATE SET
                post_id = excluded.post_id,
                download_url = excluded.download_url,
                original_url = excluded.original_url,
                downloaded_bytes = excluded.downloaded_bytes,
                time_taken = excluded.time_taken
        """

        async with self._lock:
            await self.connection.execute(query, (
                download.id,
                download.post_id,
                download.download_url,
                download.original_url,
                download.downloaded_bytes,
                download.time_taken,
                get_time_iso()
            ))
            await self.connection.commit()

            self._downloads[download.id] = download

            if download.original_url:
                self._downloaded_urls.add(download.original_url)

            if download.download_url:
                self._downloaded_urls.add(download.download_url)

    async def is_downloaded_url(self, url: str) -> bool:
        """
        Checks if a URL is already in the downloads database.

        :param url: The URL to check.
        :return:
        """
        async with self._lock:
            return url in self._downloaded_urls