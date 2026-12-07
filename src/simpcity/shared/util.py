import hashlib
from datetime import datetime
from pathlib import Path


def get_file_id(name: Path, index: int) -> str:
    name_string = name.with_suffix("").name
    name_string = name_string + f"_{index}" if index != 0 else name_string

    return hashlib.blake2b(
        name_string.encode(),
        digest_size=8,
    ).hexdigest()

def get_file_path(
        file_id: str,
        suffix: str,
        posted: datetime,
        root: Path
) -> Path:
    return root / (
        posted.strftime("(%Y-%m-%d) ") +
        file_id +
        suffix
    )

def format_bytes(size: int | float) -> str:
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024:
            return f"{size:<7.2f} {unit}"

        size /= 1024

    return f"{size:.2f} PB"


def format_duration(seconds: float | int) -> str:
    if seconds < 1:
        return f"{seconds * 1000:<4.0f} ms"

    if seconds < 60:
        return f"{seconds:<5.2f}s"

    minutes, seconds = divmod(seconds, 60)

    if minutes < 60:
        return f"{int(minutes)}m {seconds:.0f}s"

    hours, minutes = divmod(minutes, 60)

    return f"{int(hours)}h {int(minutes)}m {seconds:.0f}s"