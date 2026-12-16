import json
import logging
import os.path
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from PIL import Image, ImageOps
import imagehash

from simpcity.core.metadata import Metadata
from simpcity.core.tasks import Tasks
from simpcity.shared.config import Config
from simpcity.shared.metaclasses import SingletonMeta
from simpcity.shared.models import Creator
from simpcity.shared.util import format_bytes


class Duplicates(metaclass=SingletonMeta):
    def __init__(
            self,
            creator: Creator,
            metadata: Metadata | None = None,
    ):
        self._logger = logging.getLogger(f"duplicates.{creator.name}")
        self._creator = creator
        self._metadata = metadata
        self._config = Config()
        self._tasks = Tasks()

        self._image_extensions = {".jpg", ".jpeg", ".png", ".webp"}
        self._video_extensions = {".mp4", ".mov", ".mkv", ".wmv", ".webm", ".avi"}

    async def search(self) -> None:
        image_paths = {
            path
            for path in self._creator.path.rglob("*")
            if path.is_file()
            and path.suffix in self._image_extensions
            and path.parent.name != ".temp"
        }

        video_paths = {
            path
            for path in self._creator.path.rglob("*")
            if path.is_file()
            and path.suffix in self._video_extensions
            and path.parent.name != ".temp"
        }

        if image_paths:
            self._logger.info(f"searching ({len(image_paths)} images) for duplicates")
            await self._search_images(image_paths)

        if (
                video_paths
            and self._config.ffmpeg_file
            and self._config.ffmpeg_file.is_file()
            and self._config.ffprobe_file
            and self._config.ffprobe_file.is_file()
        ):
            self._logger.info(f"searching ({len(video_paths)} videos) for duplicates")
            await self._search_videos(video_paths)

    async def _search_images(self, image_paths: set[Path]) -> None:
        # hash all images
        image_hashes: dict[Path, imagehash.ImageHash] = {}

        with ThreadPoolExecutor() as executor:
            futures = {
                executor.submit(self._get_image_hash, image_path)
                for image_path in image_paths
            }

            for result in as_completed(futures):
                try:
                    group = result.result()
                    if group is None:
                        continue

                    image_hash, image_path = group

                except Exception as e:
                    self._logger.error(e)
                    continue

                image_hashes[image_path] = image_hash

                if len(image_hashes) % 100 == 0:
                    self._logger.info(f"hashed {len(image_hashes)}/{len(image_paths)} images")

        self._logger.info(f"hashed {len(image_hashes)}/{len(image_paths)} images")

        # search for duplicates
        total_hashes = len(image_hashes)
        duplicate_groups = []
        compared = 0

        while image_hashes:
            image_path_1, image_hash_1 = image_hashes.popitem()
            group = {image_path_1}
            matches = [
                image_path_2
                for image_path_2, image_hash_2 in image_hashes.items()
                if image_hash_1 - image_hash_2 <= 3
            ]
            compared += 1

            if compared % 100 == 0:
                self._logger.info(f"compared {compared}/{total_hashes} images")

            for path in matches:
                group.add(path)
                image_hashes.pop(path)

            if len(group) > 1:
                duplicate_groups.append(group)

        self._logger.info(f"compared {compared}/{total_hashes} images")

        # delete duplicates
        total_saved_bytes = 0
        deleted_items = 0
        for group in duplicate_groups:
            keep = max(group, key=lambda p: p.stat().st_size)

            if not keep.exists():
                continue

            keep_size = keep.stat().st_size

            for path in group - {keep}:
                if not path.exists():
                    continue

                saved_bytes = path.stat().st_size
                total_saved_bytes += saved_bytes
                self._logger.info(
                    f"deleted {path.name} ({format_bytes(saved_bytes)}), "
                    f"a duplicate of {keep.name} ({format_bytes(keep_size)})"
                )
                path.unlink()
                deleted_items += 1

                if self._metadata:
                    await self._tasks.run(self._metadata.add_duplicate(path))

        self._logger.info(f"deleted {deleted_items} duplicate images and saved {format_bytes(total_saved_bytes)}")

    async def _search_videos(self, video_paths: set[Path]) -> None:
        # hash all videos
        video_hashes: dict[Path, list[imagehash.ImageHash]] = {}

        with ThreadPoolExecutor() as executor:
            futures = {
                executor.submit(self._get_video_hash, video_path)
                for video_path in video_paths
            }

            for result in as_completed(futures):
                try:
                    group = result.result()
                    if group is None:
                        continue

                    result_hashes, result_path = group

                except Exception as e:
                    self._logger.error(e)
                    continue

                video_hashes[result_path] = result_hashes

                if len(video_hashes) % 10 == 0:
                    self._logger.info(f"hashed {len(video_hashes)}/{len(video_paths)} videos")

        self._logger.info(f"hashed {len(video_hashes)}/{len(video_paths)} videos")

        # search for duplicates
        videos = list(video_hashes.keys())
        duplicate_groups = []

        def compare_videos() -> float | int:
            if not hashes_1 or not hashes_2:
                return 0

            matches = 0
            for h1 in hashes_1:
                best_distance = min(
                    h1 - h2 for h2 in hashes_2
                )

                if best_distance <= 8:
                    matches += 1

            return matches / len(hashes_1)

        saved_bytes = 0
        deleted = 0
        for i in range(len(videos)):
            for j in range(i + 1, len(videos)):
                video_1 = videos[i]
                video_2 = videos[j]

                hashes_1 = video_hashes[video_1]
                hashes_2 = video_hashes[video_2]
                similarity_1 = compare_videos()

                hashes_1 = video_hashes[video_2]
                hashes_2 = video_hashes[video_1]
                similarity_2 = compare_videos()

                similarity = (similarity_1 + similarity_2) / 2

                if similarity >= 0.75:
                    # delete duplicates
                    try:
                        size_1 = video_1.stat().st_size
                        size_2 = video_2.stat().st_size

                    except FileNotFoundError:
                        continue

                    if size_1 >= size_2:
                        keep = video_1
                        keep_size = size_1
                        delete = video_2
                        delete_size = size_2

                    else:
                        keep = video_2
                        keep_size = size_2
                        delete = video_1
                        delete_size = size_1

                    self._logger.info(
                        f"Duplicate found: {video_1.name} <-> {video_2.name} "
                        f"({similarity:.0%})\n"
                        f"    Keep: {keep.name} ({format_bytes(keep_size)})\n"
                        f"    Delete: {delete.name} ({format_bytes(delete_size)})"
                    )

                    delete.unlink(missing_ok=True)
                    saved_bytes += delete_size
                    deleted += 1

                    if self._metadata:
                        await self._metadata.add_duplicate(delete)

        if deleted <= 0:
            self._logger.info(f"Found no duplicate videos")
            return

        self._logger.info(
            f"Deleted {deleted} videos, saved {format_bytes(saved_bytes)})"
        )

    def _get_image_hash(self, image_path: Path) -> tuple[imagehash.ImageHash, Path] | None:
        with Image.open(image_path) as image:
            image = ImageOps.exif_transpose(image)
            image_hash = imagehash.phash(image)

        return image_hash, image_path

    def _get_video_hash(self, video_path: Path) -> tuple[list[imagehash.ImageHash], Path] | None:
        # get duration
        result = subprocess.run(
            [
                self._config.ffprobe_file.as_posix(),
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

        if duration <= 0:
            return None

        # extract 3 frames per video
        hashes = []
        with tempfile.TemporaryDirectory() as temp_dir:
            for i in range(3):
                timestamp = duration * (i + 0.5) / 3
                output = os.path.join(temp_dir, f"{i}.jpg")

                subprocess.run(
                    [
                        self._config.ffmpeg_file.as_posix(),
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
                        hashes.append(imagehash.phash(image.convert("RGB")))

        return hashes, video_path