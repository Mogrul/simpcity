import asyncio

from simpcity.core.database import Database
from simpcity.core.hashing import Hashing
from simpcity.core.network import Network
from simpcity.core.simpcity import SimpCity
from simpcity.core.tasks import Tasks
from simpcity.shared.cli import Args
from simpcity.shared.logger import configure_logger


async def main() -> None:
    args = Args()
    configure_logger(args.debug)

    tasks = Tasks()
    database = Database(args.database_file, args.download_folder)
    network = Network(args.cookies_file)
    simpcity = SimpCity(
        tasks=tasks,
        network=network,
        download_folder=args.download_folder,
        database=database,
        creators=args.creators,
    )
    hashing = Hashing(
        ffmpeg_file=args.ffmpeg_file,
        ffprobe_file=args.ffprobe_file,
    )

    try:
        await database.connect()
        await simpcity.run()
        await tasks.wait()

    finally:
        await network.close()
        await database.close()

    for creator in args.creators:
        hashing.scan_creator(creator)

if __name__ == "__main__":
    try:
        asyncio.run(main())

    except KeyboardInterrupt:
        pass