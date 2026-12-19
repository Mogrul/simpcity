import hashlib
from datetime import datetime, timezone
from pathlib import Path


def get_file_id(original_filename: str, album_index: int) -> str:
    """
    Creates a file id from a filename and album index for unique file names.

    :param original_filename: The original filename.
    :param album_index: The index of the file in the album.
    :return:
    """
    original_filename = f"{original_filename}_{album_index}" if album_index > 0 else original_filename
    return hashlib.blake2b(
        original_filename.encode(),
        digest_size=8,
    ).hexdigest()


def get_file_path(
        file_id: str,
        suffix: str,
        posted: datetime,
        parent_folder: Path,
) -> Path:
    """
    Creates a path for a file using data from the post and the file id.

    :param file_id: The file id.
    :param suffix: The suffix of the original filename.
    :param posted: The date of the post.
    :param parent_folder: The parent folder where the file is located.
    :return:
    """
    return parent_folder / (
        posted.strftime("(%Y-%m-%d) ") +
        file_id +
        suffix
    )


def format_bytes(size: int | float) -> str:
    """
    Formats a size of bytes into a readable string.

    :param size: The size in bytes.
    :return:
    """
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024:
            return f"{size:<7.2f} {unit}"

        size /= 1024

    return f"{size:.2f} PB"


def format_duration(seconds: float | int) -> str:
    """
    Formats a duration in seconds into a readable string.

    :param seconds: The duration in seconds.
    :return:
    """
    if seconds < 1:
        return f"{seconds * 1000:<4.0f} ms"

    if seconds < 60:
        return f"{seconds:<5.2f}s"

    minutes, seconds = divmod(seconds, 60)

    if minutes < 60:
        return f"{int(minutes)}m {seconds:.0f}s"

    hours, minutes = divmod(minutes, 60)

    return f"{int(hours)}h {int(minutes)}m {seconds:.0f}s"

def get_time_iso() -> str:
    """
    Retrieves the current time in ISO format.
    :return:
    """
    return datetime.now(tz=timezone.utc).isoformat()