import asyncio
import json
import logging
import os
import subprocess
from concurrent.futures import ThreadPoolExecutor, as_completed, Future
from itertools import combinations
from pathlib import Path
from tempfile import TemporaryDirectory

import imagehash
from PIL import Image

from simpcity.shared.models import Creator
from simpcity.shared.util import format_bytes

VIDEO_EXTENSIONS = {
    ".mp4",
    ".m4v",
    ".mov",
    ".webm",
    ".mkv",
}

IMAGE_EXTENSIONS = {
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
}


def _hash_image(image_path: Path) -> imagehash.ImageHash:
    """
    Hashes an image.

    :param image_path: A path to an image to hash.
    :return:
    """
    with Image.open(image_path) as image:
        return imagehash.phash(image)


def _compare_image_hashes(image_hashes: dict[Path, imagehash.ImageHash]) -> list[tuple[Path, Path, int]]:
    """
    Compares an image hash for every image against each other to find duplicates.

    :param image_hashes: Image hashes to compare.
    :return:
    """
    duplicate_groups = []

    for (path_a, hash_a), (path_b, hash_b) in combinations(
        image_hashes.items(), 2
    ):
        distance = hash_a - hash_b

        if distance <= 5:
            duplicate_groups.append((path_a, path_b, distance))

    return duplicate_groups

def _compare_video_hashes(video_hashes: dict[Path, list[imagehash.ImageHash]]) -> list[tuple[Path, Path, int]]:
    """
    Compares 3 hashes from each video against each other to find duplicates.

    :param video_hashes: Videos hashes with 3 hashes for each.
    :return:
    """
    duplicate_groups = []

    for (path_a, hashes_a), (path_b, hashes_b) in combinations(
        video_hashes.items(), 2
    ):
        if len(hashes_a) != len(hashes_b):
            continue

        distance = sum(
            hash_a - hash_b
            for hash_a, hash_b in zip(hashes_a, hashes_b)
        )

        if distance <= 5:
            duplicate_groups.append((path_a, path_b, distance))

    return duplicate_groups

class Hashing:
    def __init__(
            self,
            ffmpeg_file: Path | None,
            ffprobe_file: Path | None
    ):
        self._logger = logging.getLogger("hashing")
        self._ffmpeg_file = ffmpeg_file
        self._ffprobe_file = ffprobe_file

    def scan_creator(self, creator: Creator) -> None:
        """
        Creates hashes for videos and images in a creators path, deleting the duplicates.

        :param creator: The creator to scan for duplicates.
        :return:
        """
        image_paths = {
            image_path
            for image_path in creator.path.rglob("*.*")
            if image_path.suffix in IMAGE_EXTENSIONS
        }

        video_paths = {
            video_path
            for video_path in creator.path.rglob("*.*")
            if video_path.suffix in VIDEO_EXTENSIONS
        }

        if image_paths:
            image_hashes = self._hash_images(image_paths)
            duplicate_groups = _compare_image_hashes(image_hashes)
            self._delete_duplicate_groups(duplicate_groups)

        if (
            video_paths
            and self._ffmpeg_file
            and self._ffmpeg_file.is_file()
            and self._ffprobe_file
            and self._ffprobe_file.is_file()
        ):
            video_hashes = self._hash_videos(video_paths)
            duplicate_groups = _compare_video_hashes(video_hashes)
            self._delete_duplicate_groups(duplicate_groups)

    def _hash_images(self, image_paths: set[Path]) -> dict[Path, imagehash.ImageHash]:
        """
        Creates a hash for every image.

        :param image_paths: The images to hash.
        :return:
        """
        image_hashes: dict[Path, imagehash.ImageHash] = {}

        with ThreadPoolExecutor(max_workers=10) as executor:
            futures = {
                executor.submit(_hash_image, image_path): image_path
                for image_path in image_paths
            }

            for future in as_completed(futures):
                image_path = futures[future]

                try:
                    image_hash = future.result()

                except Exception as e:
                    self._logger.error(e)
                    continue

                image_hashes[image_path] = image_hash

                if len(image_hashes) % 10 == 0:
                    self._logger.info(f"({len(image_hashes)}/{len(image_paths)}) Hashed images")

        self._logger.info(f"({len(image_hashes)}/{len(image_paths)}) Hashed images")

        return image_hashes

    def _delete_duplicate_groups(self, duplicate_groups: list[tuple[Path, Path, int]]) -> None:
        """
        Scans through a group of duplicates and deletes the smallest file.

        :param duplicate_groups: Duplicate groups from comparing hashes.
        :return:
        """
        total_saved_bytes = 0
        total_deleted = 0

        for path_a, path_b, distance in duplicate_groups:
            try:
                path_a_size = path_a.stat().st_size
                path_b_size = path_b.stat().st_size

            except FileNotFoundError:
                continue

            if path_a_size > path_b_size:
                keep_path = path_a
                keep_path_size = path_a_size
                remove_path = path_b
                remove_path_size = path_b_size

            else:
                keep_path = path_b
                keep_path_size = path_b_size
                remove_path = path_a
                remove_path_size = path_a_size

            try:
                remove_path.unlink()

            except FileNotFoundError:
                continue

            total_saved_bytes += remove_path_size
            total_deleted += 1

            self._logger.info(
                f"Deleted duplicate "
                f"{keep_path.name} ({format_bytes(keep_path_size)}) <-> "
                f"{remove_path.name} ({format_bytes(remove_path_size)}): Saved {format_bytes(remove_path_size)}"
            )

        self._logger.info(
            f"Deleted {total_deleted} duplicates, saved {format_bytes(total_saved_bytes)}"
        )

    def _hash_videos(self, video_paths: set[Path]) -> dict[Path, list[imagehash.ImageHash]]:
        """
        Creates 3 hashes for every video.

        :param video_paths: The videos to hash.
        :return:
        """
        video_hashes: dict[Path, list[imagehash.ImageHash]] = {}

        with ThreadPoolExecutor(max_workers=5) as executor:
            futures = {
                executor.submit(self._hash_video, video_path): video_path
                for video_path in video_paths
            }

            for future in as_completed(futures):
                video_path = futures[future]

                try:
                    video_hash_group = future.result()

                except Exception as e:
                    self._logger.error(e)
                    continue

                video_hashes[video_path] = video_hash_group

                if len(video_hashes) % 10 == 0:
                    self._logger.info(f"({len(video_hashes)}/{len(video_paths)}) Hashed videos")

        self._logger.info(f"({len(video_hashes)}/{len(video_paths)}) Hashed videos")

        return video_hashes

    def _hash_video(self, video_path: Path) -> list[imagehash.ImageHash]:
        """
        Hashes a single video into 3 hashes.

        :param video_path: The video to hash.
        :return:
        """
        video_hashes = []

        if not self._ffprobe_file or not self._ffmpeg_file:
            raise RuntimeError("attempted to hash video, but no ffmpeg or ffprobe found.")

        # Get duration
        result = subprocess.run(
            [
                self._ffprobe_file.as_posix(),
                "-v", "error",
                "-show_entries", "format=duration",
                "-of", "json",
                video_path.as_posix(),
            ],
            capture_output=True,
            text=True,
            check=True,
        )

        duration = float(json.loads(result.stdout)["format"]["duration"])

        with TemporaryDirectory() as temp:
            for i in range(3):
                timestamp = duration * (i + 0.5) / 3
                output = os.path.join(temp, f"{i}.jpg")

                subprocess.run(
                    [
                        self._ffmpeg_file.as_posix(),
                        "-y",
                        "-ss", str(timestamp),
                        "-i", video_path.as_posix(),
                        "-frames:v", "1",
                        "-vf", "scale=320:-1",
                        "-q:v", "3",
                        output,
                    ],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    check=True,
                )

                if os.path.exists(output):
                    with Image.open(output) as image:
                        video_hashes.append(
                            imagehash.phash(image.convert("RGB"))
                        )

        return video_hashes