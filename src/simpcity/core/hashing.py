import asyncio
import logging
from collections import defaultdict
from pathlib import Path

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
    def __init__(self):
        self._logger = logging.getLogger("hashing")
        self._lock = asyncio.Lock()

        self._video_hashes: dict[int, dict[Path, set[imagehash.ImageHash]]] = defaultdict(dict)
        self._image_hashes: dict[int, dict[Path, imagehash.ImageHash]] = defaultdict(dict)

    async def check_for_duplicates(self, creator: Creator, file: Path) -> None:
        if file.suffix in IMAGE_EXTENSIONS:
            await self._check_image(creator, file)

        if file.suffix in VIDEO_EXTENSIONS:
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
                try:
                    image_size = image.stat().st_size
                    image_2_size = image_2_path.stat().st_size

                except FileNotFoundError:
                    continue

                if image_size > image_2_size:
                    keep = image
                    keep_size = image_size
                    remove = image_2_path
                    remove_size = image_2_size

                else:
                    keep = image_2_path
                    keep_size = image_2_size
                    remove = image
                    remove_size = image_size

                self._logger.info(
                    f"Deleting duplicate {keep.name} ({format_bytes(keep_size)}) <=> "
                    f"{remove.name} ({format_bytes(remove_size)})"
                )

                remove.unlink(missing_ok=True)

                async with self._lock:
                    self._image_hashes[creator.id].pop(remove)

    async def _check_video(self, creator: Creator, video: Path) -> None:
        pass

    async def _hash_image(self, image: Path) -> imagehash.ImageHash | None:
        try:
            with Image.open(image) as i:
                return imagehash.phash(i.convert("RGB"))

        except Exception as e:
            self._logger.error(f"Failed to hash image {image}: {e}")
            return None

    async def _hash_video(self, video: Path) -> None:
        pass