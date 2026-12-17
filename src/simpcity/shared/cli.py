import argparse
from pathlib import Path
from urllib.parse import urlparse

import sys

from simpcity.shared.globals import SIMPCITY_DOMAIN_NAME, SIMPCITY_URL
from simpcity.shared.models import Creator


def _get_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="simpcity",
        description="automatically downloads content from simpcity threads",
        epilog="Example: simpcity url url"
    )

    parser.add_argument(
        "--debug",
        action="store_true",
        help="enable debug mode",
    )
    parser.add_argument(
        "urls",
        metavar="url",
        nargs="+",
        help="simpcity thread urls to download",
    )
    parser.add_argument(
        "--download-folder",
        type=Path,
        default=Path.home() / "Downloads" / "SimpCity",
        help="download folder",
    )
    parser.add_argument(
        "--cookies-file",
        type=Path,
        default="cookies.txt",
        help="simpcity cookies file",
    )

    return parser.parse_args()

class Args:
    def __init__(self):
        args = _get_args()

        self.debug: bool = args.debug
        self.download_folder: Path = args.download_folder
        self.cookies_file: Path = args.cookies_file
        self.creators = self._parse_creator_urls(args.urls)

        self.download_folder.mkdir(parents=True, exist_ok=True)

        self._validate()

    def _parse_creator_urls(self, urls: list[str]) -> set[Creator]:
        creators = set()

        for url in urls:
            parsed = urlparse(url)

            if parsed.netloc != SIMPCITY_DOMAIN_NAME:
                continue

            try:
                creator_path = parsed.path.split("/")[2]
                parts = creator_path.split(".")
                creator_name = parts[0].split("-")[0].title()
                creator_id = int(parts[1])

            except (IndexError, ValueError):
                continue

            creators.add(Creator(
                id=creator_id,
                name=creator_name,
                path=self.download_folder / creator_name,
                url=SIMPCITY_URL + f"/threads/{creator_path}"
            ))

        return creators

    def _validate(self) -> None:
        if not self.cookies_file.is_file():
            print(f"{self.cookies_file} does not exist!")
            sys.exit(1)