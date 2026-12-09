import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from PIL import Image, ImageOps
import imagehash

from simpcity.core.metadata import Metadata
from simpcity.core.tasks import Tasks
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

        if video_paths:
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
        pass

    def _get_image_hash(self, image_path: Path) -> tuple[imagehash.ImageHash, Path] | None:
        with Image.open(image_path) as image:
            image = ImageOps.exif_transpose(image)
            image_hash = imagehash.phash(image)

        return image_hash, image_path