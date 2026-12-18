import asyncio
import json
import logging
import os
import subprocess
from collections import defaultdict
from json import JSONDecodeError
from pathlib import Path
from tempfile import TemporaryDirectory

import imagehash
from PIL import Image

from simpcity.shared.models import Creator
from simpcity.shared.util import format_bytes

IMAGE_EXTENSIONS = {
    ".jpg",
    ".jpeg",
    ".png",
    ".webp"
}
VIDEO_EXTENSIONS = {
    ".mp4",
    ".mov",
    ".m4v",
    ".webm",
    ".mkv"
}

class Hashing:
    def __init__(self, ffmpeg_file: Path | None, ffprobe_file: Path | None):
        self._logger = logging.getLogger("hashing")
        self._ffmpeg_file = ffmpeg_file
        self._ffprobe_file = ffprobe_file
        self._lock = asyncio.Lock()

        self._video_hashes: dict[int, dict[Path, list[imagehash.ImageHash]]] = defaultdict(dict)
        self._image_hashes: dict[int, dict[Path, imagehash.ImageHash]] = defaultdict(dict)

    async def check_for_duplicates(self, creator: Creator, file: Path) -> None:
        if file.suffix in IMAGE_EXTENSIONS:
            await self._check_image(creator, file)

        if file.suffix in VIDEO_EXTENSIONS:
            if not self._ffmpeg_file or not self._ffprobe_file:
                return

            await self._check_video(creator, file)

    async def _check_image(self, creator: Creator, image: Path) -> None:
        async with self._lock:
            image_hashes = self._image_hashes.get(creator.id, {})
            image_hash = image_hashes.get(image)

            if not image_hash:
                image_hash = await self._hash_image(image)

                if not image_hash:
                    return

                self._image_hashes[creator.id][image] = image_hash

        for image_2_path, image_2_hash in image_hashes.copy().items():
            if image_2_path == image:
                continue

            distance = image_hash - image_2_hash

            if distance <= 5:
                removed = await self._delete_duplicate(image, image_2_path)

                if not removed:
                    continue

                async with self._lock:
                    self._video_hashes[creator.id].pop(removed)


    async def _check_video(self, creator: Creator, video: Path) -> None:
        async with self._lock:
            video_hashes = self._video_hashes[creator.id]
            video_hash_group = video_hashes.get(video)

            if not video_hash_group:
                video_hash_group = await self._hash_video(video)

                if not video_hash_group:
                    return

                self._video_hashes[creator.id][video] = video_hash_group

        for video_2_path, video_2_hashes in video_hashes.copy().items():
            if video_2_path == video:
                continue

            distances = [
                hash_1 - hash_2
                for hash_1, hash_2 in zip(video_hash_group, video_2_hashes)
            ]
            distance = sum(distances) / len(distances)

            if distance <= 5:
                removed = await self._delete_duplicate(video, video_2_path)

                if not removed:
                    continue

                async with self._lock:
                    self._video_hashes[creator.id].pop(removed)

    async def _hash_image(self, image: Path) -> imagehash.ImageHash | None:
        try:
            with Image.open(image) as i:
                return imagehash.phash(i.convert("RGB"))

        except Exception as e:
            self._logger.error(f"Failed to hash image {image}: {e}")
            return None

    async def _hash_video(self, video: Path) -> list[imagehash.ImageHash] | None:
        if not self._ffmpeg_file or not self._ffprobe_file:
            return None

        # Get video duration
        try:
            result = subprocess.run(
                [
                    self._ffprobe_file.as_posix(),
                    "-v", "error",
                    "-show_entries", "format=duration",
                    "-of", "json",
                    video.as_posix(),
                ],
                capture_output=True,
                text=True,
                check=True,
            )

        except subprocess.SubprocessError as e:
            self._logger.error(f"Failed to get video length {video}: {e}")
            return None

        try:
            duration = float(json.loads(result.stdout)["format"]["duration"])

        except (KeyError, ValueError, JSONDecodeError) as e:
            self._logger.error(f"Failed to extract video length from result of {video}: {e}")
            return None

        if duration <= 0:
            return None

        # Get video hashes
        hashes = []

        with TemporaryDirectory() as temp:
            for i in range(3):
                timestamp = duration * (i + 0.5) / 3
                output = os.path.join(temp, f"{i}.jpg")

                try:
                    subprocess.run(
                        [
                            self._ffmpeg_file.as_posix(),
                            "-y",
                            "-ss", str(timestamp),
                            "-i", video.as_posix(),
                            "-frames:v", "1",
                            "-vf", "scale=320:-1",
                            "-q:v", "3",
                            output,
                        ],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        check=True,
                    )

                except subprocess.SubprocessError as e:
                    self._logger.error(f"Failed to extract video frame from {video}: {e}")
                    return None

                if os.path.exists(output):
                    try:
                        with Image.open(output) as image:
                            hashes.append(imagehash.phash(image.convert("RGB")))

                    except Exception as e:
                        self._logger.error(f"Failed to retrieve image hash from image frame in {video}: {e}")
                        return None

        return hashes

    async def _delete_duplicate(self, item_1: Path, item_2: Path) -> Path | None:
        try:
            item_1_size = item_1.stat().st_size
            item_2_size = item_2.stat().st_size

        except FileNotFoundError:
            return None

        if item_1_size > item_2_size:
            keep = item_1
            keep_size = item_1_size
            remove = item_2
            remove_size = item_2_size

        else:
            keep = item_2
            keep_size = item_2_size
            remove = item_1
            remove_size = item_1_size

        self._logger.info(
            f"Deleting duplicate {keep.name} ({format_bytes(keep_size)}) <=> "
            f"{remove.name} ({format_bytes(remove_size)})"
        )

        try:
            remove.unlink()
            return remove

        except FileNotFoundError:
            return None