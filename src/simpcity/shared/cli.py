import argparse
import sys
from pathlib import Path
from urllib.parse import urlparse

from simpcity.shared.models import Creator


def _get_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--debug",
        action="store_true",
        help="enable debug mode"
    )
    parser.add_argument(
        "urls",
        metavar="URL",
        nargs="+",
        help="thread urls to download"
    )
    parser.add_argument(
        "--download-folder",
        metavar="PATH",
        type=Path,
        default=Path.home() / "Downloads" / "SimpCity",
        help="download folder"
    )
    parser.add_argument(
        "--cookies-file",
        metavar="PATH",
        type=Path,
        default=Path("cookies.txt"),
        help="cookies file"
    )
    parser.add_argument(
        "--ffmpeg-file",
        metavar="PATH",
        type=Path,
        help="ffmpeg executable file"
    )
    parser.add_argument(
        "--ffprobe-file",
        metavar="PATH",
        type=Path,
        help="ffprobe executable file"
    )
    parser.add_argument(
        "--database-file",
        metavar="PATH",
        type=Path,
        default=Path("simpcity.db"),
        help="Path to the database file"
    )

    return parser.parse_args()

class Args:
    def __init__(self):
        args = _get_args()

        self.debug: bool = args.debug
        self.download_folder: Path = args.download_folder
        self.cookies_file: Path = args.cookies_file
        self.ffmpeg_file: Path | None = args.ffmpeg_file
        self.ffprobe_file: Path | None = args.ffprobe_file
        self.database_file: Path = args.database_file
        self.creators = self._parse_thread_urls(args.urls)

        self._verify()

    def _verify(self) -> None:
        """
        Verifies that parsed arguments are valid.

        :return:
        """
        fail = False

        if not self.cookies_file.is_file():
            print(f"--cookies-file {self.cookies_file} does not exist")
            fail = True

        self.download_folder.mkdir(parents=True, exist_ok=True)

        if not self.download_folder.is_dir():
            print(f"--download-folder {self.download_folder} isn't a folder")
            fail = True

        if self.ffmpeg_file and not self.ffmpeg_file.is_file():
            print(f"--ffmpeg-file {self.ffmpeg_file} doesn't exist")
            fail = True

        if self.ffprobe_file and not self.ffprobe_file.is_file():
            print(f"--ffprobe-file {self.ffprobe_file} doesn't exist")
            fail = True

        if fail:
            sys.exit(1)

    def _parse_thread_urls(self, urls: list[str]) -> set[Creator]:
        """
        Extracts creator objects from their thread URLs

        :param urls: Thread urls to extract the objects from.
        :return:
        """
        creators = set()

        for url in urls:
            try:
                parsed = urlparse(url)

                if parsed.netloc != "simpcity.cr":
                    continue

                path = parsed.path.strip("/").split("/")

                if len(path) < 2 or path[0] != "threads":
                    continue

                slug = path[1]
                name, thread_id = slug.rsplit(".", 1)

                creator_name = name.split("-")[0].title()
                creator_id = int(thread_id)

                if not creator_name or creator_id == 0:
                    continue

            except (IndexError, ValueError):
                continue

            creators.add(Creator(
                id=creator_id,
                name=creator_name,
                path=self.download_folder / creator_name,
                url=f"https://simpcity.cr/threads/{slug}"
            ))

        return creators