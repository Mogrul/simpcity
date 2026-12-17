import hashlib
from datetime import datetime
from pathlib import Path


def get_item_id(name: str, index: int) -> str:
    name = f"{name}_{index}" if index > 0 else name

    return hashlib.blake2b(
        name.encode(),
        digest_size=8,
    ).hexdigest()

def get_item_path(
        item_id: str,
        posted: datetime,
        parent: Path,
        suffix: str,
) -> Path:
    return parent / (
        posted.strftime("(%Y-%m-%d) ") +
        item_id +
        suffix
    )

def format_bytes(size: int | float) -> str:
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024:
            return f"{size:.2f} {unit}"

        size /= 1024

    return f"{size:.2f} PB"


def format_duration(seconds: float | int) -> str:
    if seconds < 1:
        return f"{seconds * 1000:.0f} ms"

    if seconds < 60:
        return f"{seconds:.2f}s"

    minutes, seconds = divmod(seconds, 60)

    if minutes < 60:
        return f"{int(minutes)}m {seconds:.0f}s"

    hours, minutes = divmod(minutes, 60)

    return f"{int(hours)}h {int(minutes)}m {seconds:.0f}s"