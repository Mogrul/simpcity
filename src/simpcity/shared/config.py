import sys
from argparse import Namespace, ArgumentParser
from pathlib import Path
from urllib.parse import urlparse

from simpcity.shared.metaclasses import SingletonMeta
from simpcity.shared.models import Creator


def _get_args() -> Namespace:
    parser = ArgumentParser()

    parser.add_argument(
        "--debug",
        action="store_true",
        help="enable debug mode"
    )

    parser.add_argument(
        "--download-dir",
        type=Path,
        default=Path.home() / "Downloads" / "simpcity",
        help="directory where downloads will be saved"
    )

    parser.add_argument(
        "--cookies-file",
        type=Path,
        default=Path("cookies.txt"),
        help="simpcity netscape cookies file"
    )

    parser.add_argument(
        "--creator-metadata",
        action="store_true",
        help="create a metadata.db file in each threads root folder"
    )

    parser.add_argument(
        "urls",
        nargs="+",
        metavar="URL",
        help="simpcity thread urls"
    )

    parser.add_argument(
        "--ffmpeg-file",
        type=Path,
        default=None,
        help="path to ffmpeg executable"
    )

    parser.add_argument(
        "--ffprobe-file",
        type=Path,
        default=None,
        help="path to ffprobe executable"
    )

    return parser.parse_args()

class Config(metaclass=SingletonMeta):
    def __init__(self):
        args = _get_args()

        self.debug: bool = args.debug
        self.download_dir: Path = args.download_dir
        self.cookies_file: Path = args.cookies_file
        self.creator_metadata: bool = args.creator_metadata
        self.ffmpeg_file: Path = args.ffmpeg_file
        self.ffprobe_file: Path = args.ffprobe_file
        self.creators = self._get_creators(args.urls)

        self._verify()

    def _get_creators(self, urls: list[str]) -> list[Creator]:
        creators = []

        for url in urls:
            parsed = urlparse(url)

            if parsed.netloc != "simpcity.cr":
                continue

            creator_slug = parsed.path.split("/")[2]
            parts = creator_slug.split(".")

            try:
                creator_name = parts[0].title()
                creator_id = int(parts[1])

            except (IndexError, ValueError):
                continue

            path = self.download_dir / creator_name
            url = f"https://{parsed.netloc}/threads/{creator_slug}"

            creator = Creator(
                id=creator_id,
                name=creator_name,
                path=path,
                url=url,
            )
            creators.append(creator)

        return creators

    def _verify(self) -> None:
        if not self.cookies_file.is_file():
            print(f"{self.cookies_file} does not exist")
            sys.exit(1)

        self.download_dir.mkdir(parents=True, exist_ok=True)