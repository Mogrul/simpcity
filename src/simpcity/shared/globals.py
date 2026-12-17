import os
from pathlib import Path
from urllib.parse import urlparse

APP_DATA_FOLDER = Path(os.environ["LOCALAPPDATA"]) / "Mogrul" / "SimpCity Downloader"
APP_DATA_FOLDER.mkdir(parents=True, exist_ok=True)

SIMPCITY_URL = "https://simpcity.cr"
SIMPCITY_PARSED = urlparse(SIMPCITY_URL)
SIMPCITY_DOMAIN_NAME = urlparse(SIMPCITY_URL).netloc
SIMPCITY_SLEEP_INTERVAL = 5 # seconds

DATABASE_FILE = APP_DATA_FOLDER / "simpcity.db"