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

    return parser.parse_args()

class Args:
    def __init__(self):
        args = _get_args()

        self.debug: bool = args.debug
        self.download_folder: Path = args.download_folder
        self.cookies_file: Path = args.cookies_file
        self.creators = self._parse_thread_urls(args.urls)

        self._verify()

    def _verify(self) -> None:
        if not self.cookies_file.is_file():
            print(f"--cookies-file {self.cookies_file} does not exist")
            sys.exit(1)

        self.download_folder.mkdir(parents=True, exist_ok=True)

        if not self.download_folder.is_dir():
            print(f"--download-folder {self.download_folder} isn't a folder")
            sys.exit(1)

    def _parse_thread_urls(self, urls: list[str]) -> set[Creator]:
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